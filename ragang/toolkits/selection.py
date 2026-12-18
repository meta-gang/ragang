"""Validated per-flow selection shared by the dashboard, observer and native engine."""

from dataclasses import dataclass
from functools import cached_property, lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from ragang.calibration import normalize_endpoint, validate_loopback_endpoint
from ragang.core.utils.cli import file_lock, history_path
from ragang.toolkits.catalog import METRICS
from ragang.toolkits.judges import PROVIDERS


@dataclass(frozen=True)
class Selection:
    """Metrics and judge chosen in the dashboard.

    Attributes:
        metrics: Sorted catalog keys.
        model: Judge model name.
        endpoint: Judge address.
        provider: Key of the judge provider.
    """
    metrics: tuple[str, ...] = ()
    model: str = ""
    endpoint: str = "http://127.0.0.1:11434/v1"
    provider: str = "local"

    @classmethod
    def parse(cls, value):
        """Validate untrusted settings.

        Args:
            value: Settings sent by the dashboard or read from disk.

        Returns:
            The validated selection.

        Raises:
            ValueError: If a setting is unknown, malformed or missing.
        """
        if not isinstance(value, dict) or value.keys() - {"metrics", "model", "endpoint", "provider"}:
            raise ValueError("Invalid evaluator settings")
        provider = value.get("provider", "local")
        if provider not in PROVIDERS:
            raise ValueError("Choose a judge provider: " + ", ".join(PROVIDERS))
        metrics = value.get("metrics")
        if (not isinstance(metrics, list) or len(metrics) > len(METRICS)
                or not all(isinstance(key, str) and key in METRICS for key in metrics)
                or len(set(metrics)) != len(metrics)):
            raise ValueError("Select metrics from the RAGANG catalog")
        model = value.get("model", "")
        if not isinstance(model, str) or len(model) > 200 or any(ord(c) < 32 for c in model):
            raise ValueError("Invalid judge model name")
        endpoint = value.get("endpoint", cls.endpoint)
        if not isinstance(endpoint, str) or len(endpoint) > 512:
            raise ValueError("Invalid judge endpoint")
        endpoint = normalize_endpoint(endpoint)
        if PROVIDERS[provider].remote:
            # Cloud judges always use the provider's official address.
            endpoint = PROVIDERS[provider].base_url
        else:
            validate_loopback_endpoint(endpoint)
        if any(METRICS[key].judge for key in metrics) and not model.strip():
            raise ValueError("Enter the judge model name" if PROVIDERS[provider].remote
                             else "Enter the judge model served at the local endpoint")
        return cls(tuple(sorted(metrics)), model.strip(), endpoint.rstrip("/"), provider)

    def serialize(self):
        """Return the JSON-ready settings."""
        # API keys are never part of the saved selection.
        data = dict(metrics=list(self.metrics), model=self.model, endpoint=self.endpoint)
        if self.provider != "local":
            data["provider"] = self.provider
        return data

    @cached_property
    def rules(self):
        """One metric object per selected key."""
        from ragang.toolkits.scoring import ToolkitMetric
        return tuple(ToolkitMetric(key, self) for key in self.metrics)

    @cached_property
    def fingerprint(self):
        """Digest that changes with the metrics, their versions and the judge."""
        from ragang.evaluator import evaluator_provenance
        data = [evaluator_provenance(rule) for rule in self.rules]
        return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


@lru_cache(maxsize=128)
def _parse_saved(data):
    return Selection.parse(json.loads(data))


class SelectionStore:
    """Evaluator settings of one flow, saved next to its history."""
    def __init__(self, root, flow_id):
        history = history_path(flow_id, Path(root))
        self.path = history.parent / ".evaluators" / history.name

    def read(self):
        """Return the saved selection, or an empty one."""
        try:
            data = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return Selection()
        return _parse_saved(data)

    def save(self, selection):
        """Replace the saved selection atomically."""
        with file_lock(self.path.with_suffix(".lock")):
            tmp = None
            try:
                with NamedTemporaryFile("w", encoding="utf-8", dir=self.path.parent, delete=False) as f:
                    tmp = Path(f.name)
                    json.dump(selection.serialize(), f, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, self.path)
            finally:
                if tmp is not None:
                    tmp.unlink(missing_ok=True)
