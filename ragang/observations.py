"""Evaluate completed requests from an existing RAG service, without running its pipeline."""

from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import time

from ragang.conversation import validate_conversation
from ragang.core.bases.abstracts.base_metric import BaseMetric
from ragang.core.bases.datas.packet import Packet
from ragang.core.bases.datas.state import State
from ragang.core.utils.cli import file_lock, get_history, history_path, history_revision, update_history
from ragang.core.utils.observation_store import open_observations
from ragang.toolkits.selection import SelectionStore
from ragang.toolkits.scoring import evaluate_selected
from ragang.diagnostics import diagnose_state
from ragang.judge_availability import OUTAGES, UNREACHABLE, JudgeUnavailable, note_judge_problem, watch_judge
from ragang.evaluator import attach_evaluator_context, evaluator_provenance, unscored_metric


_BINDING = "external-observation-v1"
_INPUTS = {"observed.query", "observed.gen", "observed.ret_docs", "observed.documents",
           "observed.sample_id", "observed.conversation"}
_FIELDS = {"request_id", "release", "query", "answer", "documents", "checks", "sample_id", "observed_at", "status", "conversation",
           "reference", "reference_ids", "standalone_query"}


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
    # Surrounding spaces would make "v1 " a separate release that is listed exactly like "v1".
    row = {"request_id": request_id, "release": _text(event.get("release"), "release").strip(),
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
    for field in ("reference", "standalone_query"):
        if event.get(field) is not None:
            row[field] = _text(event[field], field)
    if event.get("reference_ids") is not None:
        ids = event["reference_ids"]
        if not isinstance(ids, list):
            raise ObservationError("reference_ids must be a list of document IDs")
        row["reference_ids"] = list(dict.fromkeys(_text(identifier, "reference ID") for identifier in ids))
    if "conversation" in event:
        try:
            validate_conversation(event["conversation"])
        except ValueError as exc:
            raise ObservationError("conversation must contain valid earlier user or assistant messages") from exc
        if event["conversation"]:
            row["conversation"] = event["conversation"]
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
        new_file = not path.exists()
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
            output.flush()
            os.fsync(output.fileno())
        if new_file and os.name == "posix":
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)


def _digest(value) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class ObservationEvaluator:
    """Evaluate the requests of an external service and save them as runs.

    A run is identified by the flow, the release and the evaluator configuration, and every
    request is evaluated only once per run.
    """
    def __init__(self, flow_id: str, metrics: list[BaseMetric], *, project_root: Path, storage: str = "auto", selection=None, source_key=None, carried=None):
        """Validate the metrics and locate the history.

        Args:
            flow_id: Flow under which the results are saved.
            metrics: Metrics with ``observed.*`` or ``checks.*`` inputs.
            project_root: Project directory.
            storage: ``sqlite``, ``json``, or ``auto`` to keep the format of an existing history.
            selection: Fixed dashboard selection. ``None`` follows the saved one.
            source_key: History key of the run being re-scored, if any.
            carried: Earlier results to keep, keyed by request ID.

        Raises:
            ValueError: If no metric is configured or a metric input is unsupported.
        """
        self.flow_id = flow_id
        self.project_root = Path(project_root)
        self._history_path = history_path(flow_id, self.project_root)
        if storage not in {"auto", "json", "sqlite"}:
            raise ValueError("storage must be auto, json or sqlite")
        self.storage = storage
        self._database = self._history_path.with_suffix(".sqlite3")
        self.lock = self._history_path.parent / ".observers" / (self._history_path.name + ".lock")
        self._revision = None
        self._recorded = {}
        self._legacy_keys = {}
        self.selection_store = SelectionStore(self.project_root, flow_id)
        self.fixed_selection = selection
        self.source_key = source_key
        # Earlier results of the same saved answers, shown next to a re-scored selection.
        self.carried = carried or {}
        # Results of the request saved last, so a caller can report measurement failures.
        self.last_results = ()
        self.metrics = list(metrics)
        if not self.metrics and not (selection or self.selection_store.read()).metrics:
            raise ValueError("Supply observation metrics or select dashboard metrics for this flow")
        if any(not isinstance(metric, BaseMetric) or not metric.param_refs for metric in self.metrics):
            raise ValueError("Supply metrics with explicit observed.* or checks.* inputs")
        for metric in self.metrics:
            for ref in metric.param_refs:
                if ref not in _INPUTS and not re.fullmatch(r"checks\.[a-z][a-z0-9_]{0,62}", ref):
                    raise ValueError(f"Unsupported observation metric reference: {ref}")
        self.config_id = _digest([evaluator_provenance(m, parameter_binding_version=_BINDING) for m in self.metrics])

    def record(self, event: dict, *, evaluate: bool = True) -> bool:
        """Evaluate and save one request. A request that is already saved is not evaluated again.

        Args:
            event: Observation of the service.
            evaluate: Whether a new request may be evaluated. ``False`` only looks for a saved result.

        Returns:
            True when saved, False when the request was already saved.

        Raises:
            ObservationError: If the event is invalid or differs from the saved request with the same ID.
            JudgeUnavailable: If a metric could not reach its judge, or a new request may not be evaluated.
                Nothing is saved, so the same event can be recorded later.
        """
        row = _normalize(event)
        selection = self.fixed_selection or self.selection_store.read()
        config_id = self.configuration_id(selection)
        run_id = self.run_id(row["release"], config_id)
        request_id = row["request_id"]
        digest = _digest({k: v for k, v in row.items() if k != "observed_at"})
        # Coordinate independent consumers and restarts before invoking a potentially paid judge.
        # Ordinary flow writers retain their separate short-lived atomic history lock.
        with file_lock(self.lock):
            revision = history_revision(self._history_path)
            if revision != self._revision:
                recorded = {}
                legacy_keys = {}
                legacy = get_history(self.flow_id, project_root=self.project_root, include_observations=False)
                for history_key, states in legacy.items():
                    for qid, state in states.items():
                        metadata = state.get("run_metadata") if isinstance(state, dict) else None
                        if isinstance(metadata, dict) and metadata.get("source") == "external_observation":
                            stored_run = metadata.get("run_id")
                            recorded[stored_run, qid] = metadata.get("observation_digest")
                            legacy_keys[stored_run] = history_key
                self._recorded = recorded
                self._legacy_keys = legacy_keys
                self._revision = revision
            key = (run_id, request_id)
            if key in self._recorded:
                return self._replay(self._recorded[key], digest)
            if self.storage == "json" and self._database.exists():
                raise ObservationError("This flow already uses SQLite; select auto or sqlite")
            indexed = self.storage == "sqlite" or (
                self.storage == "auto" and (self._database.exists() or revision is None))
            if indexed:
                with open_observations(self._database) as db:
                    found = db.execute("SELECT digest FROM observations WHERE run_id=? AND request_id=?", key).fetchone()
                    if found:
                        return self._replay(found[0], digest)
                    if not evaluate:
                        raise JudgeUnavailable(UNREACHABLE)
                    ts, state = self._recorded_state(row, run_id, digest, selection, config_id)
                    stored = db.execute("SELECT history_key FROM observations WHERE run_id=? LIMIT 1", (run_id,)).fetchone()
                    stamp = datetime.fromtimestamp(ts).strftime("%y%m%d%H%M%S%f")
                    history_key = stored[0] if stored else self._legacy_keys.get(run_id, f"{stamp}-{run_id}")
                    payload = json.dumps(state.serialize(), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
                    db.execute("INSERT INTO observations (run_id, request_id, digest, history_key, payload) VALUES (?,?,?,?,?)",
                               (run_id, request_id, digest, history_key, payload))
            else:
                if not evaluate:
                    raise JudgeUnavailable(UNREACHABLE)
                ts, state = self._recorded_state(row, run_id, digest, selection, config_id)
                update_history(self.flow_id, ts, [state], project_root=self.project_root)
            return True

    def configuration_id(self, selection):
        """Return the ID of the metrics combined with a dashboard selection."""
        return _digest([self.config_id, selection.fingerprint, self.source_key]) if selection.metrics else self.config_id

    def run_id(self, release, config_id):
        """Return the stable run ID of a release and a configuration."""
        return "observed-" + _digest([self.flow_id, release, config_id])[:32]

    @staticmethod
    def _replay(prior, digest):
        if prior != digest:
            raise ObservationError("Conflicting request ID within this release and evaluator configuration")
        return False

    def _recorded_state(self, row, run_id, digest, selection, config_id):
        state = self._evaluate(row, selection)
        ts = datetime.fromisoformat(row["observed_at"]).timestamp() if "observed_at" in row else time.time()
        state.run_metadata = {"source": "external_observation", "release": row["release"], "run_id": run_id,
                              "config_fingerprint": config_id, "observation_digest": digest,
                              "started_at": datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()}
        if self.source_key:
            state.run_metadata["evaluation_source"] = self.source_key
        if "conversation" in row:
            state.run_metadata["conversation_digest"] = _digest(row["conversation"])
        if "observed_at" in row:
            state.run_metadata["observed_at"] = row["observed_at"]
        return ts, state

    def _evaluate(self, row, selection):
        state = State(row["request_id"], row["query"])
        if "sample_id" in row:
            state.sample_id = row["sample_id"]
        data = {"query": row["query"], "gen": row["answer"]}
        for field in ("conversation", "reference", "reference_ids", "standalone_query"):
            if field in row:
                data[field] = row[field]
        if row["checks"]:
            data["checks"] = row["checks"]
        if "documents" in row:
            data["ret_docs"] = [doc["text"] for doc in row["documents"]]
            data["sources"] = [{k: v for k, v in doc.items() if k != "text"} for doc in row["documents"]]
        inputs = {"observed.query": row["query"], "observed.gen": row["answer"],
                  "observed.ret_docs": data.get("ret_docs"), "observed.documents": row.get("documents"),
                  "observed.sample_id": row.get("sample_id"), "observed.conversation": row.get("conversation", [])}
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
                with watch_judge() as outages:
                    try:
                        result = attach_evaluator_context(metric.evaluate(*deepcopy(args)), metric,
                                                          parameter_binding_version=_BINDING)
                    except Exception as exc:
                        note_judge_problem(exc)
                        result = unscored_metric(metric, error=exc, parameter_binding_version=_BINDING)
                if outages and not result.did_eval:
                    raise JudgeUnavailable(outages[0])
            performances.append(result)
        with watch_judge() as outages:
            selected = evaluate_selected(selection.rules, row)
        if outages and any((result.failure or {}).get("type") in OUTAGES for result in selected):
            raise JudgeUnavailable(outages[0])
        performances.extend(selected)
        fresh = len(performances)
        rescored = {p.metric for p in performances}
        performances.extend(p for p in self.carried.get(row["request_id"], ()) if p.metric not in rescored)
        duration = time.monotonic() - start
        state.save_snapshots(Packet("observed", data, {}, performances, None, terminal=True,
                                    evaluator_time=duration))
        state.evaluator_latency_seconds = duration
        state.total_wall_seconds = None
        status = row["status"]
        state.execution_summary = {"success": status == "completed" if status else None, "terminated": status == "failed",
                                   "termination_reason": {"completed": "answer", "failed": "service_error"}.get(status)}
        # Counts describe this evaluation only; earlier results are reported separately.
        state.evaluation_summary = {"attempted": fresh, "evaluated": sum(p.did_eval for p in performances[:fresh]),
                                    "not_evaluated": sum(not p.did_eval for p in performances[:fresh])}
        if len(performances) > fresh:
            state.evaluation_summary["carried_over"] = len(performances) - fresh
        state.diagnosis = diagnose_state(state)
        self.last_results = tuple(performances[:fresh])
        return state
