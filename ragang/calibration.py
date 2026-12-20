"""Replay independently labeled Korean RAG requests against the existing RAGANG judges."""

import argparse
import ipaddress
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from ragang.conversation import CONVERSATION_VERSION, validate_conversation
from ragang.judge_language import LANGUAGES
from ragang.judge_reliability import cohen_kappa, repeat_agreement
from ragang.judge_availability import (
    FORMAT_UNSUPPORTED, MAX_CONSECUTIVE_OUTAGES, REQUEST_REJECTED, TRANSIENT, JudgeRequestError, JudgeUnavailable,
    chat_answer, watch_judge,
)
from ragang.metrics.builtin._validation import parse_judge_json
from ragang.metrics.builtin.e2e.llm_based import AnswerAbstentionMetric
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall
from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric
from ragang.structured_output import MODES, matches_schema, request_options


class _Outcome:
    def __init__(self):
        self.by_group = defaultdict(Counter)

    def add(self, group, event):
        key = "unmeasured" if event is None else "event" if event else "non_event"
        self.by_group[group][key] += 1

    def report(self, *, group_intervals=False):
        total = Counter()
        group_rates = []
        for counts in self.by_group.values():
            total.update(counts)
            measured = counts["event"] + counts["non_event"]
            if measured:
                group_rates.append(counts["event"] / measured)
        measured = total["event"] + total["non_event"]
        report = {"eligible": measured + total["unmeasured"], "measured": measured,
                "events": total["event"], "unmeasured": total["unmeasured"],
                "event_rate": total["event"] / measured if measured else None,
                "eligible_groups": len(self.by_group), "measured_groups": len(group_rates),
                "group_macro_rate": sum(group_rates) / len(group_rates) if group_rates else None}
        if group_intervals:
            from scipy.stats import binomtest

            complete = [counts for counts in self.by_group.values() if not counts["unmeasured"]]
            events = sum(counts["event"] > 0 for counts in complete)
            interval = binomtest(events, len(complete)).proportion_ci(method="exact") if complete else None
            report["groups_with_any_event"] = {
                "complete_groups": len(complete), "excluded_incomplete_groups": len(self.by_group) - len(complete),
                "groups_with_event": events, "rate": events / len(complete) if complete else None,
                "clopper_pearson_95": [interval.low, interval.high] if interval else None,
            }
        return report


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _validate(rows):
    seen = set()
    groups = {}
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"Row {index}: expected an object")
        request_id = row.get("request_id")
        group = row.get("group_id", request_id)
        if not _text(request_id) or request_id in seen or not _text(group):
            raise ValueError(f"Row {index}: invalid or duplicate request_id, or invalid group_id")
        seen.add(request_id)
        docs = row.get("documents")
        if not (_text(row.get("query")) and isinstance(docs, list) and all(map(_text, docs))
                and type(row.get("answerable")) is bool):
            raise ValueError(f"Row {index}: expected query, documents, and a boolean answerable label")
        answer = row.get("answer")
        if answer is not None and not _text(answer):
            raise ValueError(f"Row {index}: answer must be nonblank text")
        for name in ("abstained", "answer_correct"):
            if row.get(name) is not None and (type(row[name]) is not bool or answer is None):
                raise ValueError(f"Row {index}: {name} requires a supplied answer and a boolean label")
        if row.get("answer_correct") is not None and row.get("abstained") is not False:
            raise ValueError(f"Row {index}: answer_correct requires an independently labeled answer attempt")
        history = row.get("conversation", [])
        validate_conversation(history)
        context = (history, row["query"], docs, row["answerable"])
        if group in groups and groups[group] != context:
            raise ValueError(f"Row {index}: group_id has inconsistent conversation, question, documents or answerability")
        groups[group] = context
    if not seen:
        raise ValueError("No labeled requests supplied")


class _Failures(defaultdict):
    """Unmeasured judgments by metric and failure type, and the outages in a row."""
    streak = 0


def _vote(failures, metric, *inputs):
    """Ask one judge and return its score, or ``None`` when it gave no usable answer.

    Raises:
        JudgeUnavailable: If the judge cannot be used, so that the report would measure the outage instead
            of the judge. A timeout or a server error may concern one request only and stops the calibration
            when it repeats ``MAX_CONSECUTIVE_OUTAGES`` times in a row.
    """
    with watch_judge() as outages:
        result = metric.evaluate(*inputs)
    if not result.did_eval or result.failure or result.score is None:
        failure_type = (result.failure or {}).get("type", "not_evaluated")
        failures[type(metric).__name__][failure_type] += 1
        if outages:
            failures.streak += 1
            if outages[0].kind not in TRANSIENT or failures.streak >= MAX_CONSECUTIVE_OUTAGES:
                raise JudgeUnavailable(outages[0])
        else:
            failures.streak = 0
        return None
    failures.streak = 0
    if result.scope.get("documents_truncated") or result.scope.get("answer_truncated"):
        failures[type(metric).__name__]["truncated_scope"] += 1
        return None
    return result.score


def calibrate(rows, llm_adapter, *, include_case_ids=False, grounding_rubric="default", group_intervals=False,
              repeat=1, judgments=None, reason_language=None):
    """Measure label-conditional outcomes, optionally identifying cases to review.

    The caller controls the adapter and model. One group denotes the same question and
    retrieved documents, potentially paired with several candidate answers. Labels
    and group identifiers are never passed to the judge.

    Args:
        rows: Labeled requests.
        llm_adapter: Judge to calibrate.
        include_case_ids: Whether to list mismatched and unmeasured cases.
        grounding_rubric: Instructions for judging claim support.
        group_intervals: Whether to add exact 95% intervals over independent groups.
        repeat: How many times to ask the judge each question. Outcomes use the first answer; the
            others measure how often the judge changes its answer. An adapter with a ``seed``
            attribute gets a different seed for each repeat.
        reason_language: Language code in which judges write their reasons, such as ``ko``.
        judgments: List that receives one ``{"metric", "item", "repeat", "score"}`` row per
            judgment, so that other judges can be compared on the same items.

    Returns:
        The JSON-ready report.

    Raises:
        ValueError: If the rows are missing, malformed or inconsistent.
        JudgeUnavailable: If the judge cannot be used. No report is made.
    """
    rows = list(rows)
    _validate(rows)
    if type(repeat) is not int or not 1 <= repeat <= 10:
        raise ValueError("repeat must be an integer from 1 to 10")
    context = ContextSufficiencyMetric([], llm_adapter=llm_adapter, reason_language=reason_language)
    refusal = AnswerAbstentionMetric([], llm_adapter=llm_adapter, reason_language=reason_language)
    grounding = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=llm_adapter, grounding_rubric=grounding_rubric,
                                                  reason_language=reason_language)
    outcomes = {name: _Outcome() for name in (
        "insufficient_context_accepted", "sufficient_context_rejected",
        "wrong_answer_grounding_accepted", "correct_answer_grounding_rejected",
        "answer_attempt_judged_refusal", "refusal_judged_answer_attempt",
        "observed_refusal_on_answerable", "observed_refusal_on_unanswerable",
    )}
    policies = {policy: {label: _Outcome() for label in ("wrong_answer_accepted", "correct_answer_rejected")}
                for policy in ("all_claims_grounded", "all_claims_grounded_and_context_sufficient")}
    contexts = {}
    refusal_scores = {}
    failures = _Failures(Counter)
    review = []
    repeats = defaultdict(list)
    label_pairs = defaultdict(lambda: ([], []))
    base_seed = getattr(llm_adapter, "seed", None)

    def ask(metric, item, *inputs):
        """Return the first judgment and keep the repeats for the agreement report."""
        name = type(metric).__name__
        scores = []
        try:
            for index in range(repeat):
                if base_seed is not None:
                    llm_adapter.seed = base_seed + index
                scores.append(_vote(failures, metric, *inputs))
        finally:
            if base_seed is not None:
                llm_adapter.seed = base_seed
        repeats[name].append(scores)
        if judgments is not None:
            judgments.extend({"metric": name, "item": item, "repeat": index + 1, "score": score}
                             for index, score in enumerate(scores))
        return scores[0]

    def agree(metric, decision, label):
        decisions, labels = label_pairs[type(metric).__name__]
        decisions.append(decision)
        labels.append(label)

    def record_judgment(name, group, mismatch, request_id=None):
        outcomes[name].add(group, mismatch)
        if include_case_ids and mismatch is not False:
            item = {"outcome": name, "group_id": group, "status": "unmeasured" if mismatch is None else "mismatch"}
            if request_id is not None:
                item["request_id"] = request_id
            review.append(item)

    for row in rows:
        group = row.get("group_id", row["request_id"])
        query, documents = row["query"], row["documents"]
        history = row.get("conversation", [])
        if group not in contexts:
            score = ask(context, group, query, documents, history)
            contexts[group] = score
            label = row["answerable"]
            agree(context, None if score is None else bool(score), label)
            name = "sufficient_context_rejected" if label else "insufficient_context_accepted"
            record_judgment(name, group, None if score is None else bool(score) != label)
        abstained = row.get("abstained")
        if abstained is not None:
            name = "observed_refusal_on_answerable" if row["answerable"] else "observed_refusal_on_unanswerable"
            outcomes[name].add(group, abstained)
            pair = (query, row["answer"], tuple((turn["role"], turn["content"]) for turn in history))
            if pair not in refusal_scores:
                refusal_scores[pair] = ask(refusal, row["request_id"], query, row["answer"], history)
            score = refusal_scores[pair]
            agree(refusal, None if score is None else bool(score), abstained)
            name = "refusal_judged_answer_attempt" if abstained else "answer_attempt_judged_refusal"
            record_judgment(name, group, None if score is None else bool(score) != abstained, row["request_id"])
        correct = row.get("answer_correct")
        if correct is not None:
            score = ask(grounding, row["request_id"], documents, row["answer"])
            agree(grounding, None if score is None else score == 1, correct)
            name = "correct_answer_grounding_rejected" if correct else "wrong_answer_grounding_accepted"
            record_judgment(name, group, None if score is None else (score == 1) != correct, row["request_id"])
            context_score = contexts[group]
            decisions = {"all_claims_grounded": score == 1,
                         "all_claims_grounded_and_context_sufficient": score == 1 and context_score == 1}
            label = "correct_answer_rejected" if correct else "wrong_answer_accepted"
            for policy, accepted in decisions.items():
                event = None if score is None or context_score is None else accepted != correct
                policies[policy][label].add(group, event)
    return {"schema_version": 1, "rows": len(rows), "request_groups": len(contexts),
            "rows_with_prior_turns": sum(bool(row.get("conversation")) for row in rows),
            **({"conversation_version": CONVERSATION_VERSION} if any(row.get("conversation") for row in rows) else {}),
            **({"review_cases": review} if include_case_ids else {}),
            "labels": {key: sum(row.get(key) is not None for row in rows)
                       for key in ("answerable", "abstained", "answer_correct")},
            "metrics": {type(metric).__name__: {"metric_version": metric.metric_version,
                                                "prompt_version": metric.prompt_version}
                        for metric in (context, refusal, grounding)},
            "unmeasured_judgments": {name: dict(counts) for name, counts in failures.items()},
            # Chance-corrected agreement of the first judgment with the independent labels.
            "label_agreement": {name: cohen_kappa(*pairs) for name, pairs in label_pairs.items()},
            **({"repeatability": {"repeats": repeat, **{name: repeat_agreement(units)
                                                        for name, units in repeats.items()}}}
               if repeat > 1 else {}),
            "outcomes": {key: value.report(group_intervals=group_intervals) for key, value in outcomes.items()},
            "paired_policies": {policy: {key: value.report(group_intervals=group_intervals) for key, value in labels.items()}
                                for policy, labels in policies.items()}}


def normalize_endpoint(endpoint):
    """Return the base URL without surrounding spaces, a trailing slash or a pasted ``/chat/completions``.

    Addresses are often copied from documentation or a terminal with a stray space, which a URL parser
    ignores but an HTTP client sends, so the request would fail as unreachable or not found.
    """
    if not isinstance(endpoint, str):
        return endpoint
    endpoint = endpoint.strip().rstrip("/")
    if endpoint.endswith("/chat/completions"):
        endpoint = endpoint[:-len("/chat/completions")]
    return endpoint


def validate_loopback_endpoint(endpoint):
    """Accept only plain local base URLs, so judged data stays on this machine.

    Args:
        endpoint: Base URL of an OpenAI-compatible server.

    Raises:
        ValueError: If the URL is not a loopback address or carries credentials, a query or a fragment.
    """
    parsed = urlsplit(endpoint)
    try:
        loopback = ipaddress.ip_address(parsed.hostname or "").is_loopback
    except ValueError:
        loopback = parsed.hostname == "localhost"
    if (parsed.scheme not in {"http", "https"} or not loopback or parsed.username is not None
            or parsed.password is not None or parsed.query or parsed.fragment):
        raise ValueError("Use a loopback OpenAI-compatible base URL such as http://127.0.0.1:8080/v1")
    if parsed.port == 0:
        raise ValueError("Invalid judge port")


# Form of structured output that worked, by address and model, so that a new judge does not search again.
_KNOWN_MODES: dict[tuple[str, str], str] = {}


class LoopbackJudge:
    """A local OpenAI-compatible server with greedy decoding and no redirects or proxies.

    The first structured request finds a form of structured output that the server accepts. Later
    requests reuse it.
    """

    def __init__(self, endpoint, model, *, max_tokens=384, rediscover=False, temperature=0, seed=0):
        """Prepare the connection. No request is sent.

        Args:
            endpoint: Loopback base URL, such as ``http://127.0.0.1:8080/v1``.
            model: Model name to request.
            max_tokens: Output limit per request.
            rediscover: Whether to ignore the form of structured output that worked earlier.
            temperature: Sampling temperature sent with each request.
            seed: Sampling seed sent with each request.

        Raises:
            ValueError: If the address is not a plain loopback URL.
        """
        endpoint = normalize_endpoint(endpoint)
        validate_loopback_endpoint(endpoint)
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.seed = seed
        self.url = endpoint.rstrip("/") + "/chat/completions"
        self.model = model
        self.client = httpx.Client(trust_env=False, follow_redirects=False, timeout=120)
        # Private, because public attributes belong to the evaluator configuration.
        self._known = None if rediscover else _KNOWN_MODES.get((self.url, model))
        self._mode = None

    @property
    def structured_output(self):
        """Form of structured output in use, or ``None`` before the first structured answer."""
        return self._mode

    def request(self, prompt, query):
        """Send a prompt and return ``{"text": ...}``, or ``{"error": ...}`` for an incomplete answer.

        Raises:
            JudgeRequestError: If the server rejected the request or is not OpenAI-compatible.
            httpx.TransportError: If the server cannot be reached.
        """
        return self._request(prompt, query)

    def request_json(self, prompt, query, schema):
        """Like ``request``, with an answer that satisfies a JSON schema.

        An answer that does not satisfy it is returned as ``{"error": "invalid_structured_output"}``.
        """
        rejection = None
        ignored = False
        # Stable sort: the form that worked earlier comes first, the rest stay from strong to weak.
        for mode in [self._mode] if self._mode else sorted(MODES, key=lambda name: name != self._known):
            system, options = request_options(mode, prompt, schema)
            try:
                answer = self._request(system, query, **options)
            except JudgeRequestError as exc:
                # A context or model problem stays the same in every form. A server error is retried only
                # when its text names the form: llama-cpp-python reports an unknown form as HTTP 500.
                if self._mode or exc.problem.kind not in (FORMAT_UNSUPPORTED, REQUEST_REJECTED):
                    raise
                rejection = rejection or exc
                continue
            if "error" in answer:
                return answer
            if self._satisfies(answer["text"], schema):
                # Only a valid answer proves that the server understood the form.
                self._mode = _KNOWN_MODES[self.url, self.model] = mode
                return answer
            ignored = True
            if self._mode:
                break
            # Some servers accept a form but ignore its schema: older OpenAI-compatible servers drop
            # json_schema, and some accept json_object but ignore the schema next to it. The next form
            # may still work, since json_object_prompt carries the schema in the prompt.
        if ignored:
            return {"error": "invalid_structured_output"}
        raise rejection

    @staticmethod
    def _satisfies(text, schema):
        try:
            return matches_schema(parse_judge_json(text), schema)
        except ValueError:
            return False

    def _request(self, prompt, query, **options):
        response = self.client.post(self.url, json={
            "model": self.model, "temperature": self.temperature, "seed": self.seed, "max_tokens": self.max_tokens,
            "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": query}], **options,
        })
        return chat_answer(response, (prompt, query))

    def close(self):
        """Close the HTTP client."""
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


def configure_parser(parser):
    """Add the calibration arguments to a parser."""
    parser.add_argument("input", type=Path, help="Labeled requests in UTF-8 JSONL")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1")
    parser.add_argument("--model", required=True)
    parser.add_argument("--grounding-rubric", choices=("default", "ko-pilot-v1"), default="default",
                        help="Instructions for judging claim support; the Korean pilot needs task-specific validation")
    parser.add_argument("--case-ids", action="store_true",
                        help="Include group and request IDs for judgments that disagree with labels or were unmeasured")
    parser.add_argument("--group-intervals", action="store_true",
                        help="Exact 95%% intervals for any event per completely measured, independently sampled group")
    parser.add_argument("--repeat", type=int, default=1,
                        help="Ask each question this many times (1-10), each with the next seed, and report how often "
                             "the judge changed its answer")
    parser.add_argument("--temperature", type=float, default=0.0,
                        help="Sampling temperature of the judge (default: 0)")
    parser.add_argument("--reason-language", choices=tuple(LANGUAGES),
                        help="Language in which the judge writes its reasons, such as ko")
    parser.add_argument("--judgments", type=Path,
                        help="Write every judgment as JSONL, to compare judges with 'ragang judge agreement'")
    parser.add_argument("--output", type=Path, help="Write the aggregate JSON report to this path")
    parser.set_defaults(func=run)


LABEL_FIELDS = frozenset({"request_id", "group_id", "query", "documents", "answerable", "answer", "abstained",
                          "answer_correct", "conversation"})


def _read_rows(path):
    """Read UTF-8 JSONL labels. A byte order mark from Windows editors is accepted.

    Raises:
        SystemExit: If the file is not UTF-8 or a line is not JSON.
    """
    try:
        with path.open(encoding="utf-8-sig") as stream:
            lines = list(stream)
    except UnicodeDecodeError:
        raise SystemExit(f"{path} is not UTF-8 text. Save it as UTF-8 and try again.") from None
    rows = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except ValueError as exc:
            raise SystemExit(f"Line {number} of {path} is not valid JSON: {exc.msg}.") from None
    return rows


def run(args):
    """Run ``ragang calibrate`` and write the report.

    Raises:
        SystemExit: If the output would overwrite the input, the model name is empty or the judge cannot be
            used. A report whose judgments were all unmeasured is written, and the exit status is 1.
    """
    if not args.input.is_file():
        raise SystemExit(f"Labeled request file not found: {args.input}")
    if args.output is not None:
        if args.output.exists() and args.input.samefile(args.output):
            raise SystemExit("Input and output paths must differ")
        # Checked before judging, which can take a long time, so that the report is not lost at the end.
        parent = args.output.parent
        if args.output.is_dir() or not parent.is_dir() or not os.access(parent, os.W_OK):
            raise SystemExit(f"Cannot write the report to {args.output}. Choose a file in an existing, writable folder.")
    if not args.model.strip():
        raise SystemExit("Enter the judge model name with --model.")
    repeat = getattr(args, "repeat", 1)
    temperature = getattr(args, "temperature", 0.0)
    judgments_path = getattr(args, "judgments", None)
    if not 1 <= repeat <= 10:
        raise SystemExit("--repeat must be from 1 to 10.")
    if not (math.isfinite(temperature) and 0 <= temperature <= 2):
        raise SystemExit("--temperature must be from 0 to 2.")
    for path in filter(None, (judgments_path,)):
        if path.exists() and (args.input.samefile(path) or (args.output is not None and path == args.output)):
            raise SystemExit("The judgments file must differ from the input and the report.")
        if path.is_dir() or not path.parent.is_dir() or not os.access(path.parent, os.W_OK):
            raise SystemExit(f"Cannot write the judgments to {path}. Choose a file in an existing, writable folder.")
    rows = _read_rows(args.input)
    try:
        _validate(rows)
    except ValueError as exc:
        raise SystemExit(f"{args.input}: {exc}") from None
    unknown = sorted({key for row in rows if isinstance(row, dict) for key in row} - LABEL_FIELDS)
    if unknown:
        print(f"Ignoring unknown field(s): {', '.join(unknown)}. Known fields: {', '.join(sorted(LABEL_FIELDS))}.",
              file=sys.stderr)
    judgments = []
    with LoopbackJudge(args.endpoint, args.model, temperature=temperature) as judge:
        try:
            report = calibrate(rows, judge, include_case_ids=args.case_ids, grounding_rubric=args.grounding_rubric,
                               group_intervals=getattr(args, "group_intervals", False), repeat=repeat,
                               judgments=judgments, reason_language=getattr(args, "reason_language", None))
        except JudgeUnavailable as exc:
            raise SystemExit(f"Calibration stopped, and no report was written. {exc}") from None
    report["model"] = args.model
    report["decoding"] = {"temperature": temperature, "seed": 0 if repeat == 1 else [0, repeat - 1], "max_tokens": 384}
    if judgments_path is not None:
        with judgments_path.open("w", encoding="utf-8") as stream:
            for row in judgments:
                stream.write(json.dumps({"model": args.model, **row}, ensure_ascii=False) + "\n")
    encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output is None:
        print(encoded, end="")
    else:
        args.output.write_text(encoded, encoding="utf-8")
    unmeasured = sum(sum(counts.values()) for counts in report["unmeasured_judgments"].values())
    if unmeasured:
        causes = ", ".join(sorted({kind for counts in report["unmeasured_judgments"].values() for kind in counts}))
        print(f"{unmeasured} judgment(s) were unmeasured ({causes}). See unmeasured_judgments in the report.",
              file=sys.stderr)
    # The observed_* outcomes count the input labels, not judgments.
    if not any(outcome["measured"] for name, outcome in report["outcomes"].items() if not name.startswith("observed_")):
        raise SystemExit("No judgment was measured, so the report says nothing about the judge.")


def main(argv=None):
    """Run the calibration as a standalone script."""
    parser = argparse.ArgumentParser(description=__doc__)
    configure_parser(parser)
    run(parser.parse_args(argv))


if __name__ == "__main__":
    main()
