"""Input and adapter output checks shared by built-in metrics."""

import numpy as np
from ragang.core.bases.datas.performance import Performance


def valid_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def valid_texts(value, minimum: int = 1) -> bool:
    return (isinstance(value, (list, tuple)) and len(value) >= minimum
            and all(valid_text(item) for item in value))


def text_input_failure(*, texts=(), groups=()):
    """After text validation fails, distinguish too few samples from malformed values."""
    if all(valid_text(value) for value in texts) and all(valid_texts(group, minimum=0) for group in groups):
        return {"type": "insufficient_input", "message": "Too few text samples were provided for this metric."}
    return {"type": "invalid_metric_input", "message": "Metric requires non-empty text inputs of the declared types."}


def embedding_failure(metric, unit):
    return Performance(metric=metric, unit=unit, _eval=False, failure={
        "type": "invalid_embedding_result", "message": "The embedding adapter returned unusable vectors."})


def judge_failure(metric, unit, *, malformed=False, direction=None, metric_version=None, scope=None):
    failure = ({"type": "invalid_judge_output", "message": "The judge response did not match the metric's required format."}
               if malformed else {"type": "judge_adapter_error", "message": "The judge adapter did not return usable text."})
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
        # Rescale first so large and subnormal finite values normalize safely.
        scales = np.max(np.abs(rows), axis=1, keepdims=True)
        if np.any(scales == 0):
            return empty
        rows = rows / scales
        rows /= np.linalg.norm(rows, axis=1, keepdims=True)
    boundaries = np.cumsum([len(group) for group in texts[:-1]])
    return tuple(np.split(rows, boundaries)) if len(texts) > 1 else (rows,)


def pairwise_cosine_mean(unit_vectors):
    """Mean distinct pair similarity without materializing the pair matrix."""
    count = len(unit_vectors)
    summed = unit_vectors.sum(axis=0)
    total = summed @ summed - np.einsum("ij,ij->", unit_vectors, unit_vectors)
    return float(np.clip(total / (count * (count - 1)), -1.0, 1.0))


def judge_text(adapter, prompt, query):
    """Return usable text from the legacy judge contract without logging its payload."""
    if adapter is None:
        return None
    try:
        response = adapter.request(prompt, query)
    except Exception:
        return None
    if isinstance(response, dict) and "error" not in response and valid_text(response.get("text")):
        return response["text"]
    return None


def judge_json_object(text, required_bool: str):
    """Parse one complete JSON object (optionally fenced) with a boolean field.

    Returns ``(verdict, reason)`` or ``None`` when the response is malformed.
    Partial extraction from surrounding prose is intentionally not attempted.
    """
    import json
    import re

    if not valid_text(text):
        return None
    payload = text.strip()
    if payload.startswith("```"):
        match = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", payload)
        if not match:
            return None
        payload = match.group(1)
    def unique_keys(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate judge response field")
        return result

    def invalid_constant(value):
        raise ValueError("Non-finite JSON constant")

    try:
        value = json.loads(payload, object_pairs_hook=unique_keys, parse_constant=invalid_constant)
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(value, dict) or type(value.get(required_bool)) is not bool:
        return None
    reason = value.get("reason")
    if reason is not None and not valid_text(reason):
        return None
    if reason:
        try:
            reason.encode("utf-8")
        except UnicodeEncodeError:
            return None
    return value[required_bool], (reason.strip()[:500] if reason else None)
