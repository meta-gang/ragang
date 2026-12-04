"""Evaluate completed requests from an existing RAG service, without running its pipeline."""

from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import time

from ragang.core.bases.abstracts.base_metric import BaseMetric
from ragang.core.bases.datas.packet import Packet
from ragang.core.bases.datas.state import State
from ragang.core.utils.cli import file_lock, get_history, history_path, history_revision, update_history
from ragang.diagnostics import diagnose_state
from ragang.evaluator import attach_evaluator_context, evaluator_provenance, unscored_metric


_BINDING = "external-observation-v1"
_INPUTS = {"observed.query", "observed.gen", "observed.ret_docs", "observed.documents"}
_FIELDS = {"request_id", "release", "query", "answer", "documents", "checks", "sample_id", "observed_at", "status"}


class ObservationError(ValueError):
    """A producer record is invalid or conflicts with an already saved request."""


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ObservationError(f"{field} must contain non-empty text")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ObservationError(f"{field} must contain valid Unicode text") from None
    return value


def _normalize(event):
    if not isinstance(event, dict) or event.keys() - _FIELDS:
        raise ObservationError("Expected an observation object with supported fields")
    request_id = event.get("request_id")
    if not isinstance(request_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", request_id):
        raise ObservationError("request_id must be a 1–128 character identifier using letters, digits, _, - or .")
    row = {"request_id": request_id, "release": _text(event.get("release"), "release"),
           "query": _text(event.get("query"), "query")}
    answer = event.get("answer")
    if answer is not None and not isinstance(answer, str):
        raise ObservationError("answer must be text or null")
    row["answer"] = _text(answer, "answer") if answer and answer.strip() else None
    if event.get("status") not in (None, "completed", "failed"):
        raise ObservationError("status must be completed, failed or null")
    if event.get("status") == "completed" and not row["answer"]:
        raise ObservationError("A completed request requires its final answer")
    row["status"] = event.get("status") or ("completed" if row["answer"] else None)
    if event.get("sample_id") is not None:
        row["sample_id"] = _text(event["sample_id"], "sample_id")
    if event.get("observed_at") is not None:
        try:
            observed = datetime.fromisoformat(_text(event["observed_at"], "observed_at"))
            if observed.utcoffset() is None:
                raise ValueError
            row["observed_at"] = observed.astimezone(timezone.utc).isoformat()
        except (ValueError, OverflowError):
            raise ObservationError("observed_at must be an ISO 8601 timestamp with a time zone") from None
    if event.get("documents") is not None:
        if not isinstance(event["documents"], list):
            raise ObservationError("documents must be an ordered list or null")
        docs = []
        for doc in event["documents"]:
            if isinstance(doc, str):
                doc = {"text": doc}
            if not isinstance(doc, dict) or doc.keys() - {"text", "source_id", "version"}:
                raise ObservationError("Each document accepts text, source_id and version")
            entry = {"text": _text(doc.get("text"), "document text")}
            for key in ("source_id", "version"):
                if doc.get(key) is not None:
                    entry[key] = _text(doc[key], key)
            docs.append(entry)
        row["documents"] = docs
    checks = event.get("checks", {})
    if not isinstance(checks, dict) or any(
        not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", key)
        or (type(value) is not bool and value is not None and value != {"status": "error"})
        for key, value in checks.items()
    ):
        raise ObservationError("checks must map criterion IDs to true, false, null or an error status")
    row["checks"] = checks
    return row


def append_observation(path: str | Path, *, request_id: str, release: str, query: str, **fields) -> None:
    """Append one UTF-8 JSONL event. This does local file I/O and never calls an evaluator."""
    event = _normalize(dict(fields, request_id=request_id, release=release, query=query))
    event.setdefault("observed_at", datetime.now(timezone.utc).isoformat())
    line = (json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    path = Path(path)
    with file_lock(path.with_name(path.name + ".lock")):
        flags = os.O_CREAT | os.O_APPEND
        try:
            fd = os.open(path, os.O_RDWR | flags, 0o600)
            mode = "a+b"
        except PermissionError:
            # An append-only producer can still write a regular newline-terminated feed.
            fd = os.open(path, os.O_WRONLY | flags, 0o600)
            mode = "ab"
        with os.fdopen(fd, mode) as output:
            if output.readable() and output.tell():
                output.seek(-1, os.SEEK_END)
                if output.read(1) != b"\n":
                    line = b"\n" + line
            output.write(line)


def _digest(value) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class ObservationEvaluator:
    def __init__(self, flow_id: str, metrics: list[BaseMetric], *, project_root: Path):
        self.flow_id = flow_id
        self.project_root = Path(project_root)
        self._history_path = history_path(flow_id, self.project_root)
        self.lock = self._history_path.parent / ".observers" / (self._history_path.name + ".lock")
        self._revision = None
        self._recorded = {}
        self.metrics = list(metrics)
        if not self.metrics or any(not isinstance(metric, BaseMetric) or not metric.param_refs for metric in self.metrics):
            raise ValueError("Supply metrics with explicit observed.* or checks.* inputs")
        for metric in self.metrics:
            for ref in metric.param_refs:
                if ref not in _INPUTS and not re.fullmatch(r"checks\.[a-z][a-z0-9_]{0,62}", ref):
                    raise ValueError(f"Unsupported observation metric reference: {ref}")
        self.config_id = _digest([evaluator_provenance(m, parameter_binding_version=_BINDING) for m in self.metrics])

    def record(self, event: dict) -> bool:
        """Return True when saved, False for a replay. A conflicting ID preserves the first result."""
        row = _normalize(event)
        run_id = "observed-" + _digest([self.flow_id, row["release"], self.config_id])[:32]
        request_id = row["request_id"]
        digest = _digest({k: v for k, v in row.items() if k != "observed_at"})
        # Coordinate independent consumers and restarts before invoking a potentially paid judge.
        # Ordinary flow writers retain their separate short-lived atomic history lock.
        with file_lock(self.lock):
            revision = history_revision(self._history_path)
            if revision != self._revision:
                recorded = {}
                for states in get_history(self.flow_id, project_root=self.project_root).values():
                    for qid, state in states.items():
                        metadata = state.get("run_metadata") if isinstance(state, dict) else None
                        if isinstance(metadata, dict) and metadata.get("source") == "external_observation":
                            recorded[metadata.get("run_id"), qid] = metadata.get("observation_digest")
                self._recorded = recorded
                self._revision = revision
            key = (run_id, request_id)
            if key in self._recorded:
                if self._recorded[key] != digest:
                    raise ObservationError("Conflicting request ID within this release and evaluator configuration")
                return False
            state = self._evaluate(row)
            ts = datetime.fromisoformat(row["observed_at"]).timestamp() if "observed_at" in row else time.time()
            state.run_metadata = {"source": "external_observation", "release": row["release"], "run_id": run_id,
                                  "config_fingerprint": self.config_id, "observation_digest": digest}
            if "observed_at" in row:
                state.run_metadata["observed_at"] = row["observed_at"]
            update_history(self.flow_id, ts, [state], project_root=self.project_root)
        return True

    def _evaluate(self, row):
        state = State(row["request_id"], row["query"])
        if "sample_id" in row:
            state.sample_id = row["sample_id"]
        data = {"query": row["query"], "gen": row["answer"]}
        if row["checks"]:
            data["checks"] = row["checks"]
        if "documents" in row:
            data["ret_docs"] = [doc["text"] for doc in row["documents"]]
            data["sources"] = [{k: v for k, v in doc.items() if k != "text"} for doc in row["documents"]]
        inputs = {"observed.query": row["query"], "observed.gen": row["answer"],
                  "observed.ret_docs": data.get("ret_docs"), "observed.documents": row.get("documents")}
        inputs.update({f"checks.{k}": v for k, v in row["checks"].items()})
        performances = []
        start = time.monotonic()
        for metric in self.metrics:
            args = [inputs.get(ref) for ref in metric.param_refs]
            if any(value == {"status": "error"} for value in args):
                result = unscored_metric(metric, parameter_binding_version=_BINDING, failure={
                    "type": "external_check_error", "message": "The service reported a failed check."})
            elif any(value is None for value in args):
                result = unscored_metric(metric, parameter_binding_version=_BINDING, failure={
                    "type": "insufficient_input", "message": "The request did not include a required metric input."})
            else:
                try:
                    result = attach_evaluator_context(metric.evaluate(*deepcopy(args)), metric,
                                                      parameter_binding_version=_BINDING)
                except Exception as exc:
                    result = unscored_metric(metric, error=exc, parameter_binding_version=_BINDING)
            performances.append(result)
        duration = time.monotonic() - start
        state.save_snapshots(Packet("observed", data, {}, performances, None, terminal=True,
                                    evaluator_time=duration))
        state.evaluator_latency_seconds = duration
        state.total_wall_seconds = None
        status = row["status"]
        state.execution_summary = {"success": status == "completed" if status else None, "terminated": status == "failed",
                                   "termination_reason": {"completed": "answer", "failed": "service_error"}.get(status)}
        state.evaluation_summary = {"attempted": len(performances), "evaluated": sum(p.did_eval for p in performances),
                                    "not_evaluated": sum(not p.did_eval for p in performances)}
        state.diagnosis = diagnose_state(state)
        return state
