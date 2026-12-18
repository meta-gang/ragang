"""Name the reason why a judge gave no usable answer.

Every metric and adapter reports its problem here, so that the same cause has the same failure type
and message everywhere. The kinds form two groups:

* Outages say nothing about the evaluated answer: the server is down or fails, the key is missing, the model
  name is wrong or the server cannot return JSON at all. Recording such a request would fill the history with
  failures and prevent a later evaluation, so ``ragang observe`` and the dashboard leave it out.
* The other kinds depend on the request, such as an answer that was cut off. They stay in the history
  as ``not evaluated`` with their reason.

Text from a judge server is untrusted. Only a short excerpt is kept, without control characters,
credentials, local paths or parts of the request.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import json
import re
import unicodedata

import httpx
import requests

UNREACHABLE = "judge_unreachable"
CREDENTIALS = "judge_credentials_missing"
REJECTED_CREDENTIALS = "judge_credentials_rejected"
TIMEOUT = "judge_timeout"
RATE_LIMITED = "judge_rate_limited"
MODEL_NOT_FOUND = "judge_model_not_found"
ADDRESS_NOT_FOUND = "judge_address_not_found"
INCOMPATIBLE = "judge_incompatible_server"
FORMAT_UNSUPPORTED = "judge_format_unsupported"
CONTEXT_EXCEEDED = "judge_context_exceeded"
REQUEST_REJECTED = "judge_request_rejected"
SERVER_ERROR = "judge_server_error"
TRUNCATED = "judge_output_truncated"
REFUSED = "judge_refused"
INVALID_OUTPUT = "invalid_judge_output"

MESSAGES = {
    UNREACHABLE: "The judge server could not be reached. Check that it is running and that its address is right.",
    CREDENTIALS: "The judge API key is missing.",
    REJECTED_CREDENTIALS: "The judge server rejected the API key or its permissions. Check the key and the account.",
    TIMEOUT: "The judge server did not answer in time. Check its load, or use a smaller model.",
    RATE_LIMITED: "The judge server refused the request because of a usage limit. Wait, or check the account's quota.",
    MODEL_NOT_FOUND: "The judge server does not have this model. Check the model name and that the model is loaded.",
    ADDRESS_NOT_FOUND: "The judge server answered, but found nothing at this address. Check the address, which usually "
                       "ends in /v1, and the model name.",
    INCOMPATIBLE: "The address answered, but not like an OpenAI-compatible server. Check the port and the address, "
                  "which usually ends in /v1.",
    FORMAT_UNSUPPORTED: "The judge server does not support structured output (response_format), which this metric needs. "
                        "Update the server or use another one.",
    CONTEXT_EXCEEDED: "The request is longer than the context of the judge model. Start the server with a larger "
                      "context, or use a model with a longer one.",
    REQUEST_REJECTED: "The judge server rejected the request.",
    SERVER_ERROR: "The judge server failed while it processed the request. Check the server's log.",
    TRUNCATED: "The judge's answer was cut off at the length limit. Use a larger context, or a model that answers "
               "without long reasoning.",
    REFUSED: "The judge model declined to answer this request.",
    INVALID_OUTPUT: "The judge answered, but not in the required format. A larger model follows the format more reliably.",
}

# A server error is counted as an outage: llama.cpp servers answer every request with HTTP 500 when they run out
# of memory, and a recorded failure would keep the request from being evaluated once the server works again.
OUTAGES = frozenset({UNREACHABLE, CREDENTIALS, REJECTED_CREDENTIALS, TIMEOUT, RATE_LIMITED, MODEL_NOT_FOUND,
                     ADDRESS_NOT_FOUND, INCOMPATIBLE, FORMAT_UNSUPPORTED, SERVER_ERROR})

# Outages that may concern one request only. A batch keeps asking the judge after them, and a live feed stops
# waiting for a request after ``MAX_CONSECUTIVE_OUTAGES`` of them in a row.
TRANSIENT = frozenset({TIMEOUT, SERVER_ERROR})

# Requests in a row that may fail before a batch stops asking the judge.
MAX_CONSECUTIVE_OUTAGES = 3

_STATUS = {401: REJECTED_CREDENTIALS, 403: REJECTED_CREDENTIALS, 404: ADDRESS_NOT_FOUND, 405: ADDRESS_NOT_FOUND,
           408: TIMEOUT, 429: RATE_LIMITED, 502: UNREACHABLE, 503: UNREACHABLE, 504: TIMEOUT}
# Adapters report transport errors by class name, and incomplete answers by reason, in ``{"error": ...}``.
_NAMES = {**dict.fromkeys(("ConnectionError", "ConnectError", "ConnectTimeout", "SSLError", "ProxyError",
                           "RemoteProtocolError", "ReadError", "WriteError", "APIConnectionError"), UNREACHABLE),
          **dict.fromkeys(("Timeout", "TimeoutError", "ReadTimeout", "WriteTimeout", "PoolTimeout",
                           "APITimeoutError"), TIMEOUT),
          "incomplete_completion": TRUNCATED, "refusal": REFUSED, "invalid_structured_output": INVALID_OUTPUT}

_CONTEXT = re.compile(r"context_length_exceeded|exceed_context|(maximum|exceeds?\b.*) context|context (length|size|window)")
_MODEL = re.compile(r"model_not_found|model\b.{0,300}?(not found|does not exist|not loaded|unknown)|no models? (is |are )?loaded",
                    re.S)
_FORMAT = re.compile(r"response_format|json_schema|json_object|structured.?outputs?|grammar")
_SECRET = re.compile(r"(?i)(bearer\s+|\b(?:sk|pk|key|AIza)[-_]?)[A-Za-z0-9._*~+/=-]{6,}")
_PATH = re.compile(r"(?<![:\w/])/(?:[^/\s'\"]+/)+[^,\s;:'\"]*|\b[A-Za-z]:\\[^,\s;:'\"]*")
_DETAIL_LENGTH = 200
# Shared characters that count as a quotation of the request. Scripts such as Hangul say more per character.
_OVERLAP, _OVERLAP_NON_ASCII = 12, 5


@dataclass(frozen=True)
class JudgeProblem:
    """Why a judge gave no usable answer.

    Attributes:
        kind: Failure type, a key of ``MESSAGES``.
        status: HTTP status of the server, if it answered.
        detail: Short excerpt of the server's error text. Untrusted, so show it as plain text only.
    """
    kind: str
    status: int | None = None
    detail: str | None = None

    @property
    def outage(self) -> bool:
        """Whether the judge could not be used at all, independently of the evaluated answer."""
        return self.kind in OUTAGES

    @property
    def message(self) -> str:
        """Cause and next step, in English."""
        return MESSAGES[self.kind]

    def context(self) -> dict:
        """Return the recorded reply of the server, without empty fields."""
        return {key: value for key, value in (("http_status", self.status), ("server_message", self.detail)) if value}

    def failure(self) -> dict:
        """Return the failure to store with a result."""
        return {"type": self.kind, "message": self.message, **self.context()}

    def __str__(self):
        reply = ": ".join(filter(None, (f"HTTP {self.status}" if self.status else "", self.detail)))
        return self.message + (f" Server reply: {reply}" if reply else "")


class JudgeUnavailable(RuntimeError):
    """The judge could not be used, so a request was left out of the history.

    Attributes:
        problem: Cause of the outage.
        kind: Failure type of the cause.
    """

    def __init__(self, problem: JudgeProblem | str):
        self.problem = JudgeProblem(problem) if isinstance(problem, str) else problem
        self.kind = self.problem.kind
        super().__init__(str(self.problem))


class JudgeRequestError(RuntimeError):
    """A judge did not complete a request.

    Attributes:
        problem: Classified cause.
    """

    def __init__(self, problem: JudgeProblem):
        super().__init__(str(problem))
        self.problem = problem


def chat_answer(response, sent=()):
    """Read the answer of an OpenAI-compatible reply.

    Args:
        response: HTTP reply.
        sent: Prompt and query of the request.

    Returns:
        ``{"text": ...}``, or ``{"error": ...}`` when the answer is incomplete.

    Raises:
        JudgeRequestError: If the reply holds no answer.
    """
    if response.status_code != 200:
        raise JudgeRequestError(response_problem(response, sent))
    try:
        choice = response.json()["choices"][0]
        content = choice["message"].get("content")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise JudgeRequestError(response_problem(response, sent)) from None
    reason = choice.get("finish_reason")
    if reason not in ("stop", None):
        return {"error": "refusal" if reason == "content_filter" else "incomplete_completion"}
    return {"text": content}


def _error_text(response) -> tuple[str, str]:
    """Return the searchable error body and the part that describes the error."""
    try:
        raw = response.text[:20_000]
    except Exception:
        return "", ""
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        # HTML pages of proxies and other web servers carry nothing useful.
        return raw, "" if "<" in raw else raw
    error = body.get("error", body) if isinstance(body, dict) else body
    if isinstance(error, dict):
        error = error.get("message") or error.get("detail") or ""
    if isinstance(error, list):
        # FastAPI repeats the rejected input in each item. Only the location and the rule are kept.
        error = "; ".join(f"{'.'.join(map(str, item.get('loc') or ()))}: {item.get('msg')}"
                          for item in error[:3] if isinstance(item, dict))
    return raw, error if isinstance(error, str) else ""


def _squash(text: str) -> str:
    return re.sub(r"[\W_]+", "", text).casefold()


def _safe_detail(text: str, sent) -> str | None:
    """Shorten server text, or drop it when it repeats a part of the request."""
    # llama-cpp-python appends a traceback location after a blank line.
    text = re.split(r"\n\s*\n", text.strip())[0]
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda match: chr(int(match[1], 16)), text)[:4000]
    text = "".join(" " if unicodedata.category(char)[0] in "CZ" else char for char in text)
    text = " ".join(text.split())
    squashed = _squash(text)
    pieces = [squashed[i:i + _OVERLAP] for i in range(len(squashed) - _OVERLAP + 1)]
    pieces += re.findall(rf"(?=([^\x00-\x7f]{{{_OVERLAP_NON_ASCII}}}))", squashed)
    for part in map(_squash, filter(None, sent)):
        if (len(part) >= 4 and part in squashed) or any(piece in part for piece in pieces):
            return None
    text = _PATH.sub("[PATH]", _SECRET.sub("[REDACTED]", text))
    return (text[:_DETAIL_LENGTH - 1] + "…" if len(text) > _DETAIL_LENGTH else text) or None


def response_problem(response, sent=()) -> JudgeProblem:
    """Classify an HTTP reply that holds no answer.

    Args:
        response: Reply of ``httpx`` or ``requests``.
        sent: Prompt and query of the request. Server text that repeats them is dropped.

    Returns:
        The cause.
    """
    status = response.status_code
    if 200 <= status < 400:
        raw, text = _error_text(response) if '"error"' in (response.text or "")[:2000] else ("", "")
        if not raw:
            return JudgeProblem(INCOMPATIBLE, status)
    else:
        raw, text = _error_text(response)
    if status in (401, 403):
        # Providers quote a part of the key in this error.
        return JudgeProblem(REJECTED_CREDENTIALS, status)
    lowered = raw.lower()
    if status in _STATUS and status not in (404, 405):
        kind = _STATUS[status]
    elif _CONTEXT.search(lowered) or status == 413:
        kind = CONTEXT_EXCEEDED
    elif _MODEL.search(lowered):
        kind = MODEL_NOT_FOUND
    elif status in _STATUS:
        kind = _STATUS[status]
    elif _FORMAT.search(lowered):
        kind = FORMAT_UNSUPPORTED
    else:
        kind = SERVER_ERROR if status >= 500 else REQUEST_REJECTED
    return JudgeProblem(kind, status, _safe_detail(text, sent))


def classify_problem(problem, sent=()) -> JudgeProblem | None:
    """Classify an exception or the error dictionary of an adapter.

    Args:
        problem: Raised exception, or the value that an adapter returned.
        sent: Prompt and query of the request, which must not appear in the result.

    Returns:
        The cause, or ``None`` when it is unknown or there is no problem.
    """
    if isinstance(problem, JudgeProblem):
        return problem
    if isinstance(problem, dict):
        if "error" not in problem:
            return None
        status = problem.get("status_code")
        status = status if type(status) is int else None
        kind = problem.get("kind")
        if not (isinstance(kind, str) and kind in MESSAGES):
            error = problem["error"]
            kind = _STATUS.get(status) or (_NAMES.get(error) if isinstance(error, str) else None)
            if kind is None and status is not None and status >= 400:
                kind = SERVER_ERROR if status >= 500 else REQUEST_REJECTED
        return JudgeProblem(kind, status) if kind else None
    seen = set()
    while isinstance(problem, BaseException) and id(problem) not in seen:
        seen.add(id(problem))
        if isinstance(found := getattr(problem, "problem", None), JudgeProblem):
            return found
        response = getattr(problem, "response", None)
        if isinstance(getattr(response, "status_code", None), int):
            return response_problem(response, sent)
        if isinstance(problem, (httpx.ConnectTimeout, requests.exceptions.ConnectTimeout)):
            return JudgeProblem(UNREACHABLE)
        if isinstance(problem, (httpx.TimeoutException, requests.exceptions.Timeout, TimeoutError)):
            return JudgeProblem(TIMEOUT)
        if isinstance(problem, (httpx.TransportError, requests.exceptions.ConnectionError, ConnectionError)):
            return JudgeProblem(UNREACHABLE)
        if type(problem).__name__ in ("APIConnectionError", "APITimeoutError"):
            return JudgeProblem(_NAMES[type(problem).__name__])
        problem = problem.__cause__ or (None if problem.__suppress_context__ else problem.__context__)
    return None


_outages: ContextVar[list | None] = ContextVar("ragang_judge_outages", default=None)
_last: ContextVar[JudgeProblem | None] = ContextVar("ragang_judge_problem", default=None)


def note_judge_problem(problem, sent=()) -> JudgeProblem | None:
    """Classify a problem and report it to the surrounding ``watch_judge`` if it is an outage.

    Args:
        problem: Raised exception, or the value that an adapter returned.
        sent: Prompt and query of the request.

    Returns:
        The cause, or ``None`` when it is unknown.
    """
    found = classify_problem(problem, sent)
    _last.set(found)
    outages = _outages.get()
    if found and found.outage and outages is not None:
        outages.append(found)
    return found


def forget_judge_problem() -> None:
    """Start a new judge request without the problem of an earlier one."""
    _last.set(None)


def last_judge_problem() -> JudgeProblem | None:
    """Return the problem of the latest judge request in this context."""
    return _last.get()


@contextmanager
def watch_judge():
    """Collect the outages that metrics meet inside the block, also when they handle the error themselves.

    Yields:
        The outages in order. The list is empty while the judge works.
    """
    outages: list[JudgeProblem] = []
    token = _outages.set(outages)
    try:
        yield outages
    finally:
        _outages.reset(token)
