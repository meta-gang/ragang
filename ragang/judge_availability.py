"""Tell an unavailable judge apart from a judge that answered badly.

A judge server that is down, or an API key that is missing, says nothing about the evaluated answer.
Recording such a request would fill the history with failures and prevent a later evaluation. Metrics
and adapters report the problem here, and ``ragang observe`` and the dashboard leave the request out.

A malformed answer, a content-dependent server error or a missing input is not an outage. Those stay
in the history as ``not evaluated`` with their reason.
"""

from contextlib import contextmanager
from contextvars import ContextVar

import httpx
import requests

UNREACHABLE = "judge_unreachable"
CREDENTIALS = "judge_credentials_missing"
TIMEOUT = "judge_timeout"

MESSAGES = {
    UNREACHABLE: "The judge server could not be reached. Check that it is running, its address and the model name.",
    CREDENTIALS: "The judge API key is missing or was rejected.",
    TIMEOUT: "The judge server did not answer in time.",
}

# Requests in a row that may fail before a batch stops asking the judge.
MAX_CONSECUTIVE_OUTAGES = 3

# 404 means that the address or the model does not exist, so nothing was judged.
_STATUS = {401: CREDENTIALS, 403: CREDENTIALS, 404: UNREACHABLE, 408: TIMEOUT, 429: UNREACHABLE,
           502: UNREACHABLE, 503: UNREACHABLE, 504: TIMEOUT}
# Adapters report transport errors by class name in ``{"error": ...}``.
_NAMES = {**dict.fromkeys(("ConnectionError", "ConnectError", "ConnectTimeout", "SSLError", "ProxyError",
                           "RemoteProtocolError", "ReadError", "WriteError", "APIConnectionError"), UNREACHABLE),
          **dict.fromkeys(("Timeout", "TimeoutError", "ReadTimeout", "WriteTimeout", "PoolTimeout",
                           "APITimeoutError"), TIMEOUT)}

_outage: ContextVar[list | None] = ContextVar("ragang_judge_outage", default=None)


class JudgeUnavailable(RuntimeError):
    """The judge could not be used, so a request was left out of the history.

    Attributes:
        kind: ``judge_unreachable``, ``judge_credentials_missing`` or ``judge_timeout``.
    """

    def __init__(self, kind: str):
        super().__init__(MESSAGES[kind])
        self.kind = kind


def outage_kind(problem) -> str | None:
    """Classify an exception or the error dictionary of an adapter.

    Args:
        problem: Raised exception, or the value that an adapter returned.

    Returns:
        The kind of outage, or ``None`` when the judge was available.
    """
    if isinstance(problem, dict):
        if "error" not in problem:
            return None
        if (status := problem.get("status_code")) is not None:
            return _STATUS.get(status)
        error = problem["error"]
        return _NAMES.get(error) if isinstance(error, str) else None
    seen = set()
    while isinstance(problem, BaseException) and id(problem) not in seen:
        seen.add(id(problem))
        if isinstance(problem, JudgeUnavailable):
            return problem.kind
        if isinstance(kind := getattr(problem, "outage_kind", None), str) and kind in MESSAGES:
            return kind
        status = getattr(problem, "status_code", None) or getattr(getattr(problem, "response", None), "status_code", None)
        if isinstance(status, int):
            return _STATUS.get(status)
        if isinstance(problem, (httpx.ConnectTimeout, requests.exceptions.ConnectTimeout)):
            return UNREACHABLE
        if isinstance(problem, (httpx.TimeoutException, requests.exceptions.Timeout, TimeoutError)):
            return TIMEOUT
        if isinstance(problem, (httpx.TransportError, requests.exceptions.ConnectionError, ConnectionError)):
            return UNREACHABLE
        problem = problem.__cause__ or (None if problem.__suppress_context__ else problem.__context__)
    return None


def note_judge_problem(problem) -> str | None:
    """Report a problem to the surrounding ``watch_judge``, if it is an outage.

    Args:
        problem: Raised exception, or the value that an adapter returned.

    Returns:
        The kind of outage, or ``None``.
    """
    kind = outage_kind(problem)
    outages = _outage.get()
    if kind and outages is not None:
        outages.append(kind)
    return kind


@contextmanager
def watch_judge():
    """Collect the outages that metrics meet inside the block, also when they handle the error themselves.

    Yields:
        The kinds of outage in order. The list is empty while the judge works.
    """
    outages: list[str] = []
    token = _outage.set(outages)
    try:
        yield outages
    finally:
        _outage.reset(token)
