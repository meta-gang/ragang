"""Evaluate captured answers from a persisted run, keeping the source history intact."""

from hashlib import sha256
import re

from ragang.core.utils.cli import file_lock, get_history, history_path
from ragang.observations import ObservationEvaluator
from ragang.toolkits.sample import saved_inputs


def evaluate_run(root, flow_id, history_key, selection):
    if not selection.metrics:
        raise ValueError("Select at least one metric first.")
    path = history_path(flow_id, root)
    with file_lock(path.parent / ".evaluators" / (path.name + ".replay.lock")):
        return _replay(root, flow_id, history_key, selection)


def _has_measurement_error(states):
    for state in states.values():
        for packet in state["snapshots"].get("observed", []):
            for metric in packet.get("performances", []):
                failure = metric.get("_Performance__failure") or {}
                if failure and failure.get("type") != "insufficient_input":
                    return True
    return False


def _replay(root, flow_id, history_key, selection):
    history = get_history(flow_id, project_root=root)
    if history_key not in history:
        # A just-completed native dashboard run can still be addressed by its run ID.
        matches = [key for key, items in history.items() if isinstance(items, dict) and items and
                   next(iter(items.values())).get("run_metadata", {}).get("run_id") == history_key]
        if len(matches) == 1:
            history_key = matches[0]
    states = history.get(history_key)
    if not isinstance(states, dict) or not states:
        raise ValueError("The selected run is not in saved history.")
    first = next(iter(states.values()))
    source_key = first.get("run_metadata", {}).get("evaluation_source") or history_key
    states = history.get(source_key)
    if not states:
        raise ValueError("The source run is no longer available.")
    source = next(iter(states.values())).get("run_metadata", {})
    libraries = [label for lib, label in (("ragas", "Ragas"), ("ragchecker", "RAGChecker"))
                 if any(key.startswith(lib + ".") for key in selection.metrics)]
    release = f"{source.get('release') or flow_id} · {' + '.join(libraries)}"
    worker = ObservationEvaluator(flow_id, [], project_root=root, selection=selection, source_key=source_key)
    config_id = worker.configuration_id(selection)
    existing = {next(iter(items.values())).get("run_metadata", {}).get("run_id"): items
                for items in history.values() if items}
    base_release = release
    attempt = 1
    while (previous := existing.get(worker.run_id(release, config_id))):
        if not _has_measurement_error(previous):
            break
        attempt += 1
        release = f"{base_release} · {attempt}"
    saved = 0
    for qid, state in states.items():
        event = saved_inputs(state)
        status = state.get("execution_summary") or {}
        answer = state.get("gen")
        event.update(query=state.get("query"), answer=answer, release=release, sample_id=state.get("sample_id"),
                     request_id=qid if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", qid)
                     else sha256(qid.encode()).hexdigest())
        if status.get("success") is False or status.get("terminated") is True:
            event["status"] = "failed"
        saved += worker.record(event)
    return dict(run_id=worker.run_id(release, config_id), requests=len(states), saved=saved)
