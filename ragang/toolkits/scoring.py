"""Run only the selected upstream metrics and preserve each measurement's status."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
from math import isfinite
from numbers import Real

from ragang.core.bases.abstracts.base_metric import BaseMetric
from ragang.core.bases.datas.performance import Performance
from ragang.evaluator import attach_evaluator_context, unscored_metric
from ragang.judge_availability import (
    INVALID_OUTPUT, MESSAGES, TRANSIENT, JudgeRequestError, JudgeUnavailable, classify_problem, note_judge_problem,
)
from ragang.toolkits.catalog import METRICS, package_version
from ragang.toolkits.judges import PROVIDERS, JudgeCredentialsMissing, open_judge


BINDING = "toolkit-sample-v1"


class MeasurementError(ValueError):
    """A metric cannot be measured for this sample.

    Attributes:
        kind: Failure type stored with the result.
        reason_code: Machine-readable detail, if any.
    """
    def __init__(self, kind, message, reason_code=None):
        super().__init__(message)
        self.kind = kind
        self.reason_code = reason_code


def missing(message, reason_code=None):
    """Return the error for an input that the sample lacks."""
    return MeasurementError("insufficient_input", message, reason_code)


def invalid_output():
    """Return the error for an unusable judge answer."""
    return MeasurementError(INVALID_OUTPUT, MESSAGES[INVALID_OUTPUT])


def answer_text(response):
    """Return the text of a judge answer.

    Raises:
        JudgeRequestError: If the answer was cut off, refused or in the wrong format.
        MeasurementError: If the judge returned no text.
    """
    if problem := classify_problem(response):
        raise JudgeRequestError(problem)
    if not text_present(response.get("text")):
        raise invalid_output()
    return response["text"]


def text_present(value):
    """Return whether a value is a non-blank string."""
    return isinstance(value, str) and bool(value.strip())


class ToolkitMetric(BaseMetric):
    result_unit = "ratio"
    result_metric_version = metric_version = "1"

    def __init__(self, key, selection):
        self._selection = selection
        self._spec = spec = METRICS[key]
        self.key = key
        self.result_name = spec.name
        self.result_direction = spec.direction
        self.tool_version = package_version(spec.library) or "uninstalled"
        self.configuration_version = f"{key}/{self.metric_version}/{self.tool_version}"
        if spec.library == "ragchecker":
            self.configuration_version += "/" + (package_version("refchecker") or "uninstalled")
        if spec.judge:
            provider = PROVIDERS[selection.provider]
            self.model = selection.model
            if provider.remote:
                # Local judges keep their earlier provenance so saved configurations still match.
                self.judge_provider = provider.key
            self.temperature = provider.temperature
            self.seed = provider.seed
            self.max_tokens = provider.max_tokens
            self.connection_fingerprint = sha256(selection.endpoint.encode()).hexdigest()
        super().__init__(["sample." + field for field in spec.inputs])

    def evaluate(self, sample):
        return evaluate_selected([self], sample)[0]


def _inputs(spec, row):
    docs = row.get("documents")
    for field in spec.inputs:
        if field == "document_ids":
            if not isinstance(docs, list) or any(not isinstance(d, dict) or not text_present(d.get("source_id")) for d in docs):
                raise missing("Supply a source ID for every retrieved document.", "document_ids")
            if not docs and spec.key == "ragas.id_precision":
                raise missing("Precision needs at least one retrieved document.", "empty_retrieval")
        elif field == "documents":
            if not isinstance(docs, list) or not docs or any(
                not isinstance(d, dict) or not text_present(d.get("text")) for d in docs
            ):
                raise missing("This metric needs the text of the retrieved documents.", "documents")
        elif field == "reference_ids":
            ids = row.get(field)
            if not isinstance(ids, list) or not ids or not all(map(text_present, ids)):
                raise missing("Supply the expected document IDs for this question.", "reference_ids")
        elif not text_present(row.get(field)):
            raise missing(f"This metric needs the {field} for this question.", field)
    if spec.judge and row.get("conversation") and not text_present(row.get("standalone_query")):
        raise missing("Supply a standalone question that resolves the earlier conversation.", "standalone_query")


def run_async(factory):
    """Run a coroutine to completion, also from a thread whose event loop is running.

    Args:
        factory: Function that creates the coroutine.

    Returns:
        The result of the coroutine.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(factory())
    with ThreadPoolExecutor(max_workers=1) as worker:
        return worker.submit(lambda: asyncio.run(factory())).result()


def evaluate_selected(rules, row):
    """Evaluate the selected metrics on one sample.

    The metrics share one judge connection and one RAGChecker session. A metric that fails is
    returned unscored and does not stop the others.

    Args:
        rules: Metrics to evaluate.
        row: Sample with the query, answer, documents and references.

    Returns:
        One result per metric, in order.
    """
    results = []
    checker = judge = down = None
    with ExitStack() as stack:
        for rule in rules:
            spec = rule._spec
            key = spec.key.split(".")[1]
            try:
                _inputs(spec, row)
                if spec.judge and down:
                    raise JudgeUnavailable(down)
                if package_version(spec.library) is None:
                    raise ImportError(spec.library)
                if spec.judge and judge is None:
                    selection = rule._selection
                    judge = stack.enter_context(open_judge(selection, rule.max_tokens))
                if spec.library == "ragas":
                    from ragang.toolkits.ragas_metrics import score
                    value, evidence = run_async(lambda: score(key, row, judge))
                else:
                    from ragang.toolkits.checker_metrics import CheckerSession
                    if checker is None:
                        checker = CheckerSession(row, judge)
                    value, evidence = checker.score(key)
                if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value) or not 0 <= value <= 1:
                    raise invalid_output()
                result = Performance(value, rule.result_unit, spec.name, evidence=evidence,
                                     direction=spec.direction, metric_version=rule.metric_version,
                                     scope={"structured_output": getattr(judge, "structured_output", None)} if spec.judge else None)
                result = attach_evaluator_context(result, rule, parameter_binding_version=BINDING)
            except Exception as exc:
                reply = {}
                if isinstance(exc, MeasurementError):
                    kind, message = exc.kind, str(exc)
                elif isinstance(exc, (ImportError, ModuleNotFoundError)):
                    extra = "api" if getattr(exc, "name", None) == "anthropic" else spec.library
                    kind, message = "evaluator_dependency_missing", f"Install the RAGANG {extra} extra in the evaluator environment."
                elif problem := note_judge_problem(exc):
                    kind, message, reply = problem.kind, problem.message, problem.context()
                    if isinstance(exc, JudgeCredentialsMissing):
                        env = " or ".join(PROVIDERS[str(exc)].key_env)
                        message = f"Enter your API key for the judge, or set {env}."
                    # A timeout or a server error may concern this metric only. The other outages stop the rest
                    # of the sample.
                    if problem.outage and kind not in TRANSIENT:
                        down = problem
                else:
                    kind, message = "evaluator_error", f"{spec.name} could not complete the calculation ({type(exc).__name__})."
                failure = {"type": kind, "message": message, **reply}
                if isinstance(exc, MeasurementError) and exc.reason_code:
                    failure["reason_code"] = exc.reason_code
                result = unscored_metric(rule, parameter_binding_version=BINDING, failure=failure)
            scope = result.scope
            scope.update(evaluation_stage=spec.stage, toolkit_metric=spec.key)
            if ("documents" in spec.inputs or "document_ids" in spec.inputs) and isinstance(row.get("documents"), list):
                scope["documents_total"] = len(row["documents"])
                if result.did_eval:
                    scope["documents_evaluated"] = scope["documents_total"]
            if "answer" in spec.inputs and isinstance(row.get("answer"), str):
                scope["answer_chars_total"] = len(row["answer"])
                if result.did_eval:
                    scope["answer_chars_evaluated"] = scope["answer_chars_total"]
            if result.did_eval and result.evidence and all("claim" in item for item in result.evidence):
                scope["claims_evaluated"] = len(result.evidence)
            results.append(result)
    return results
