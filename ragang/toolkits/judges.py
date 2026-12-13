"""Judge models for the Ragas and RAGChecker metrics.

``local`` keeps the original on-premise path: an OpenAI-compatible server on a loopback
address. ``openai``, ``anthropic`` and ``gemini`` call the provider's official endpoint
with the user's own credentials, so the user decides whether to spend API tokens.

Credentials are read from the provider's usual environment variables, or set for the
running process only with :func:`set_session_key`. They are never saved to the
selection file, history, or measurement provenance.
"""

from copy import deepcopy
from dataclasses import dataclass
import os
import threading

import httpx

from ragang.calibration import LoopbackJudge
from ragang.judge_availability import CREDENTIALS, UNREACHABLE, JudgeUnavailable, outage_kind


JUDGE_NOTICE = {
    "ko": "모델이 판정한 결과라 정확하지 않을 수 있어요. 한 번 확인해 주세요.",
    "en": "These results were judged by a model and may be inaccurate. Please review them.",
}


@dataclass(frozen=True)
class Provider:
    """Connection settings of a judge provider.

    Attributes:
        key: Identifier used in the saved selection.
        label: Display name.
        base_url: Official endpoint, or ``None`` for a local server.
        key_env: Environment variables that may hold the API key.
        suggested_model: Model proposed in the dashboard.
        temperature: Temperature to send, or ``None`` to leave it out.
        seed: Seed to send, or ``None`` to leave it out.
        max_tokens: Output limit per request.
    """
    key: str
    label: str
    base_url: str | None = None
    key_env: tuple[str, ...] = ()
    suggested_model: str = ""
    # Sampling controls the provider still accepts for the suggested models.
    temperature: int | None = 0
    seed: int | None = 0
    max_tokens: int = 2048

    @property
    def remote(self):
        """Whether requests leave this machine."""
        return self.key != "local"


PROVIDERS = {p.key: p for p in (
    Provider("local", "Local model (OpenAI-compatible server)"),
    # Current OpenAI reasoning models reject a non-default temperature, so only the seed is sent.
    Provider("openai", "OpenAI API", "https://api.openai.com/v1", ("OPENAI_API_KEY",),
             temperature=None, max_tokens=16000),
    # Claude models choose their own sampling; temperature and seed are not accepted.
    Provider("anthropic", "Anthropic API (Claude)", "https://api.anthropic.com",
             ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"), "claude-opus-5-5",
             temperature=None, seed=None, max_tokens=16000),
    Provider("gemini", "Google Gemini API", "https://generativelanguage.googleapis.com/v1beta/openai",
             ("GEMINI_API_KEY", "GOOGLE_API_KEY"), seed=None, max_tokens=16000),
)}

_session_keys = {}
_lock = threading.Lock()


class JudgeCredentialsMissing(RuntimeError):
    """Raised when a cloud judge has no credential or rejects it."""

    outage_kind = CREDENTIALS


class JudgeRequestError(RuntimeError):
    """The provider did not complete a request; the metric stays not evaluated.

    Attributes:
        outage_kind: Reason from ``ragang.judge_availability`` when the provider was unavailable.
    """

    def __init__(self, message="", outage_kind=None):
        super().__init__(message)
        self.outage_kind = outage_kind


def set_session_key(provider, api_key):
    """Keep a user-entered key in this process's memory only. An empty key removes it."""
    if provider not in PROVIDERS or not PROVIDERS[provider].remote:
        raise ValueError("Choose a cloud judge provider")
    if not isinstance(api_key, str) or len(api_key) > 1024 or any(ord(c) < 33 for c in api_key):
        raise ValueError("Invalid API key")
    with _lock:
        if api_key:
            _session_keys[provider] = api_key
        else:
            _session_keys.pop(provider, None)


def _credential(provider):
    with _lock:
        key = _session_keys.get(provider.key)
    if key:
        return key
    for name in provider.key_env:
        if os.environ.get(name):
            return os.environ[name]
    return None


def credential_status():
    """Which providers can be used now, without revealing any credential."""
    status = {}
    for provider in PROVIDERS.values():
        if not provider.remote:
            continue
        with _lock:
            session = provider.key in _session_keys
        status[provider.key] = {"configured": session or any(os.environ.get(n) for n in provider.key_env),
                                "source": "session" if session else "environment", "env": list(provider.key_env)}
    return status


def providers():
    """Return the JSON-ready provider list for the dashboard."""
    return [dict(key=p.key, label=p.label, remote=p.remote, suggested_model=p.suggested_model,
                 key_env=list(p.key_env)) for p in PROVIDERS.values()]


def closed_schema(schema):
    """Strict structured output needs every object closed and every property required."""
    schema = deepcopy(schema)

    def visit(node):
        if isinstance(node, dict):
            node.pop("default", None)
            if node.get("type") == "object" or "properties" in node:
                properties = node.setdefault("properties", {})
                node["additionalProperties"] = False
                node["required"] = list(properties)
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(schema)
    return schema


class OpenAICompatibleJudge:
    """OpenAI's and Gemini's chat completions endpoints with strict JSON output."""

    def __init__(self, provider, model, api_key):
        self.provider = provider
        self.model = model
        self.client = httpx.Client(base_url=provider.base_url, timeout=300, follow_redirects=False,
                                   headers={"Authorization": f"Bearer {api_key}"})

    def request(self, prompt, query):
        """Send a prompt and return ``{"text": ...}``, or ``{"error": ...}`` for an incomplete answer."""
        return self._request(prompt, query)

    def request_json(self, prompt, query, schema):
        """Like ``request``, with the answer constrained to a JSON schema."""
        return self._request(prompt, query, response_format={
            "type": "json_schema",
            "json_schema": {"name": "ragang_result", "strict": True, "schema": closed_schema(schema)}})

    def _request(self, prompt, query, **options):
        body = {"model": self.model, "max_completion_tokens": self.provider.max_tokens,
                "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": query}], **options}
        if self.provider.temperature is not None:
            body["temperature"] = self.provider.temperature
        if self.provider.seed is not None:
            body["seed"] = self.provider.seed
        response = self.client.post("chat/completions", json=body)
        if response.status_code in (401, 403):
            raise JudgeCredentialsMissing(self.provider.key)
        response.raise_for_status()
        choice = response.json()["choices"][0]
        if choice.get("finish_reason") not in ("stop", None):
            return {"error": "incomplete_completion"}
        return {"text": choice["message"].get("content")}

    def close(self):
        """Close the HTTP client."""
        self.client.close()


class AnthropicJudge:
    """Claude through the official Anthropic SDK with JSON-schema structured output."""

    def __init__(self, provider, model, api_key):
        import anthropic  # The SDK is an optional dependency; ImportError reports the missing extra.

        self._anthropic = anthropic
        self.provider = provider
        self.model = model
        # Without a key the SDK resolves ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile itself.
        options = {"max_retries": 2, **({"api_key": api_key} if api_key else {})}
        try:
            self.client = anthropic.Anthropic(**options)
        except TypeError as exc:
            if "proxies" not in str(exc):
                raise
            # Older SDK releases (pinned by RAGChecker's refchecker) predate httpx 0.28 and need a client.
            self.client = anthropic.Anthropic(http_client=httpx.Client(timeout=600), **options)

    def request(self, prompt, query):
        """Send a prompt and return ``{"text": ...}``, or ``{"error": ...}`` for an incomplete answer."""
        return self._request(prompt, query, {})

    def request_json(self, prompt, query, schema):
        """Like ``request``, with the answer constrained to a JSON schema."""
        # `output_config` is sent as an extra field so that older SDK releases, which other
        # evaluator packages may pin, still pass it through unchanged.
        return self._request(prompt, query, {"output_config": {
            "format": {"type": "json_schema", "schema": closed_schema(schema)}}})

    def _request(self, prompt, query, extra_body):
        try:
            message = self.client.messages.create(
                model=self.model, max_tokens=self.provider.max_tokens, system=prompt,
                messages=[{"role": "user", "content": query}], extra_body=extra_body or None)
        except self._anthropic.AuthenticationError:
            raise JudgeCredentialsMissing(self.provider.key) from None
        except (self._anthropic.APIStatusError, self._anthropic.APIConnectionError) as exc:
            raise JudgeRequestError(type(exc).__name__, outage_kind(exc) or outage_kind({"error": type(exc).__name__})) from None
        except TypeError as exc:
            # The SDK raises TypeError when no credential can be resolved.
            if "authentication" in str(exc).lower() or "api_key" in str(exc).lower():
                raise JudgeCredentialsMissing(self.provider.key) from None
            raise
        if message.stop_reason not in ("end_turn", "stop_sequence"):
            return {"error": "refusal" if message.stop_reason == "refusal" else "incomplete_completion"}
        text = "".join(block.text for block in message.content if getattr(block, "type", None) == "text")
        return {"text": text}

    def close(self):
        """Close the SDK client."""
        self.client.close()


class _Closing:
    def __init__(self, judge):
        self.judge = judge

    def __enter__(self):
        return self.judge

    def __exit__(self, *exc):
        self.judge.close()


def open_judge(selection, max_tokens):
    """A context manager that yields a judge with ``request_json(prompt, query, schema)``."""
    provider = PROVIDERS[selection.provider]
    if not provider.remote:
        return LoopbackJudge(selection.endpoint, selection.model, max_tokens=max_tokens)
    api_key = _credential(provider)
    if provider.key == "anthropic":
        return _Closing(AnthropicJudge(provider, selection.model, api_key))
    if not api_key:
        raise JudgeCredentialsMissing(provider.key)
    return _Closing(OpenAICompatibleJudge(provider, selection.model, api_key))


def check_judge(selection, *, timeout=5):
    """Check that a judge can be asked at all, before any answer is evaluated.

    A cloud provider is not contacted. Only a missing key is reported, and the first request decides
    the rest. The Anthropic SDK may find a login that is not an environment variable, so it decides too.

    Args:
        selection: Judge settings.
        timeout: Seconds to wait for a local server.

    Raises:
        JudgeUnavailable: If the local server does not answer or the API key is missing.
    """
    provider = PROVIDERS[selection.provider]
    if provider.remote:
        if provider.key != "anthropic" and not _credential(provider):
            raise JudgeUnavailable(CREDENTIALS)
        return
    try:
        # Any HTTP answer proves that a server is running. Not every server lists its models.
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=timeout) as client:
            client.get(selection.endpoint.rstrip("/") + "/models")
    except httpx.HTTPError:
        raise JudgeUnavailable(UNREACHABLE) from None
