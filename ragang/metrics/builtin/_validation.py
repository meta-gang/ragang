"""Input and adapter output checks shared by built-in metrics."""

import json
import re
import numpy as np
from ragang.judge_availability import forget_judge_problem, last_judge_problem, note_judge_problem
from ragang.core.bases.datas.performance import Performance


def valid_text(value) -> bool:
    """Return whether a value is a non-blank string."""
    return isinstance(value, str) and bool(value.strip())


def valid_texts(value, minimum: int = 1) -> bool:
    """Return whether a value is a list of at least ``minimum`` non-blank strings."""
    return (isinstance(value, (list, tuple)) and len(value) >= minimum
            and all(valid_text(item) for item in value))


def text_input_failure(*, texts=(), groups=()):
    """After text validation fails, distinguish too few samples from malformed values."""
    if all(valid_text(value) for value in texts) and all(valid_texts(group, minimum=0) for group in groups):
        return {"type": "insufficient_input", "message": "Too few text samples were provided for this metric."}
    return {"type": "invalid_metric_input", "message": "Metric requires non-empty text inputs of the declared types."}


def embedding_failure(metric, unit, *, metric_version=None):
    """Return an unscored result for unusable embedding vectors."""
    return Performance(metric=metric, unit=unit, metric_version=metric_version, _eval=False, failure={
        "type": "invalid_embedding_result", "message": "The embedding adapter returned unusable vectors."})


def judge_failure(metric, unit, *, malformed=False, direction=None, metric_version=None, scope=None):
    """Return an unscored result for a judge that gave no usable verdict.

    Args:
        metric: Display name of the metric.
        unit: Unit of the metric.
        malformed: Whether the judge answered in the wrong format instead of not answering.
        direction: Whether a higher or a lower score is better.
        metric_version: Version of the calculation.
        scope: What was evaluated.

    Returns:
        The unscored result.
    """
    if malformed:
        failure = {"type": "invalid_judge_output", "message": "The judge response did not match the metric's required format."}
    elif problem := last_judge_problem():
        failure = problem.failure()
    else:
        failure = {"type": "judge_adapter_error", "message": "The judge adapter did not return usable text."}
    return Performance(metric=metric, unit=unit, _eval=False, failure=failure,
                       direction=direction, metric_version=metric_version, scope=scope)


def embedding_groups(adapter, *texts, cosine=False):
    """Request one batch and split rows back into the caller's input groups."""
    inputs = [text for group in texts for text in group]
    empty = (np.empty((0, 0)),) * len(texts)
    try:
        raw = np.asarray(adapter.create_embeddings(inputs))
        if raw.ndim != 2 or raw.shape[0] != len(inputs) or not raw.shape[1]:
            return empty
        if raw.dtype.kind not in "iuf":
            return empty
        rows = raw.astype(np.float64, copy=False)
    except (TypeError, ValueError, OverflowError):
        return empty
    if not np.isfinite(rows).all():
        return empty
    if cosine:
        rows = unit_embedding_rows(rows)
        if not rows.size:
            return empty
    boundaries = np.cumsum([len(group) for group in texts[:-1]])
    return tuple(np.split(rows, boundaries)) if len(texts) > 1 else (rows,)


def unit_embedding_rows(rows):
    """Normalize finite rows after rescaling to protect large and subnormal vectors."""
    if not rows.size:
        return np.empty((0, 0))
    scales = np.max(np.abs(rows), axis=1, keepdims=True)
    if np.any(scales == 0):
        return np.empty((0, 0))
    scaled = rows / scales
    return scaled / np.linalg.norm(scaled, axis=1, keepdims=True)


def pairwise_cosine_mean(unit_vectors):
    """Mean distinct pair similarity without materializing the pair matrix."""
    count = len(unit_vectors)
    summed = unit_vectors.sum(axis=0)
    total = summed @ summed - np.einsum("ij,ij->", unit_vectors, unit_vectors)
    return float(np.clip(total / (count * (count - 1)), -1.0, 1.0))


def judge_text(adapter, prompt, query, *, schema=None):
    """Return usable text from the legacy judge contract without logging its payload."""
    forget_judge_problem()
    if adapter is None:
        return None
    try:
        structured_request = getattr(adapter, "request_json", None) if schema is not None else None
        response = structured_request(prompt, query, schema) if callable(structured_request) else adapter.request(prompt, query)
    except Exception as error:
        note_judge_problem(error, (prompt, query))
        return None
    if isinstance(response, dict) and "error" not in response and valid_text(response.get("text")):
        return response["text"]
    note_judge_problem(response)
    return None


def parse_judge_json(text):
    """Read one optionally fenced JSON value that can be stored in a UTF-8 history."""
    if not valid_text(text):
        raise ValueError("Empty judge response")
    payload = text.strip()
    if payload.startswith("```"):
        match = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", payload)
        if not match:
            raise ValueError("Incomplete judge response fence")
        payload = match.group(1)

    def unique_keys(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate judge response field")
        return result

    try:
        value = json.loads(payload, object_pairs_hook=unique_keys)
        # Python accepts escaped lone surrogates, non-standard NaN and overflowing
        # exponents on input. None of these can round-trip through a stored history.
        json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except RecursionError as exc:
        raise ValueError("Excessively nested judge response") from exc
    return value


def judge_json_object(text, required_bool: str):
    """Return a boolean verdict and optional reason, or None for malformed responses."""
    try:
        value = parse_judge_json(text)
    except ValueError:
        return None
    if not isinstance(value, dict) or type(value.get(required_bool)) is not bool:
        return None
    reason = value.get("reason")
    if reason is not None and not valid_text(reason):
        return None
    return value[required_bool], (reason.strip()[:500] if reason else None)
