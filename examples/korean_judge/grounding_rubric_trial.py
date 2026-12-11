"""Compare grounding instructions on company cases held out from the first panel."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from export_company_cases import CORPUS, iter_rows
from ragang.calibration import LoopbackJudge
from ragang.metrics.builtin.generator.grounding_prompts import DEFAULT_GROUNDING, KOREAN_PILOT
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall


def holdout_rows(corpus):
    initial_cases = {row["case_id"] for row in iter_rows(corpus, first_per_issuer=True)}
    return [row for row in iter_rows(corpus)
            if row["case_id"] not in initial_cases and "answer_correct" in row]


def summarize(trials):
    outcomes = defaultdict(lambda: Counter(accepted=0, rejected=0, unmeasured=0))
    pairs = defaultdict(dict)
    for trial in trials:
        tag = trial["variant"]
        accepted = trial["accepted"]
        if accepted is None:
            outcomes[tag]["unmeasured"] += 1
        elif accepted:
            outcomes[tag]["accepted"] += 1
        else:
            outcomes[tag]["rejected"] += 1
        pairs[trial["case_id"]][tag] = accepted
    pair_counts = Counter()
    for answers in pairs.values():
        correct = answers["supported.correct"]
        wrong = answers["supported.error"]
        if correct is None or wrong is None:
            pair_counts["unmeasured"] += 1
        else:
            correct_status = "accepted" if correct else "rejected"
            wrong_status = "accepted" if wrong else "rejected"
            pair_counts[f"correct_{correct_status}__wrong_{wrong_status}"] += 1
    return {"by_variant": dict(outcomes), "supported_pairs": dict(pair_counts)}


def run(corpus, judge, prompt="ko"):
    korean = prompt == "ko"
    metric = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=judge,
                                              grounding_rubric="ko-pilot-v1" if korean else "default")
    trials = []
    for row in holdout_rows(corpus):
        result = metric.evaluate(row["documents"], row["answer"])
        measured = (result.did_eval and result.score is not None and not result.failure
                    and not result.scope.get("documents_truncated") and not result.scope.get("answer_truncated"))
        failure_type = None
        if not measured:
            failure_type = (result.failure or {}).get("type", "truncated_or_unmeasured")
        trials.append({
            "case_id": row["case_id"], "request_id": row["request_id"],
            "variant": row["request_id"].removeprefix(row["case_id"] + "."),
            "accepted": result.score == 1 if measured else None,
            "score": result.score if measured else None,
            "failure": failure_type,
        })
    selected = KOREAN_PILOT if korean else DEFAULT_GROUNDING
    return {"prompt_id": metric.prompt_version, "prompt_sha256": hashlib.sha256(selected.encode()).hexdigest(),
            "base_metric_version": metric.metric_version, "base_prompt_version": A2RYNFaithfulnessMetricSingleCall.prompt_version,
            "summary": summarize(trials), "trials": trials}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1")
    parser.add_argument("--model", required=True)
    parser.add_argument("--prompt", choices=("ko", "default"), default="ko",
                        help="Use the fixed Korean system prompt or the original metric unchanged.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.corpus.resolve() == args.output.resolve():
        parser.error("--output must differ from --corpus")
    content = args.corpus.read_bytes()
    with LoopbackJudge(args.endpoint, args.model) as judge:
        report = run(json.loads(content), judge, args.prompt)
    report.update(model=args.model, corpus_sha256=hashlib.sha256(content).hexdigest(),
                  decoding={"temperature": 0, "seed": 0, "max_tokens": 384})
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
