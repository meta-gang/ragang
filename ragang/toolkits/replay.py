"""Evaluate captured answers from a persisted run, keeping the source history intact."""

from hashlib import sha256
import re

from ragang.core.utils.cli import file_lock, get_history, history_path
from ragang.core.bases.datas.performance import Performance
from ragang.observations import ObservationEvaluator
from ragang.toolkits.sample import saved_inputs


def evaluate_run(root, flow_id, history_key, selection):
    """Score the saved answers of a run with the current selection.

    The source run is left unchanged and the results become a new run.

    Args:
        root: Project directory.
        flow_id: Flow of the run.
        history_key: History key or run ID of the source run.
        selection: Metrics and judge to use.

    Returns:
        The new run ID, the number of requests and the number of newly saved results.

    Raises:
        ValueError: If no metric is selected or the run is not in the history.
    """
    if not selection.metrics:
        raise ValueError("Select at least one metric first.")
    path = history_path(flow_id, root)
    with file_lock(path.parent / ".evaluators" / (path.name + ".replay.lock")):
        return _replay(root, flow_id, history_key, selection)


def _has_measurement_error(states):
    for state in states.values():
        for packet in state["snapshots"].get("observed", []):
            for metric in packet.get("performances", []):
                if "carried_from_run" in (metric.get("_Performance__scope") or {}):
                    continue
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
    request_ids = {qid: qid if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", qid) else sha256(qid.encode()).hexdigest()
                   for qid in states}
    source_run = source.get("run_id") or source_key
    carried = {request_ids[qid]: earlier_results(state, source_run) for qid, state in states.items()}
    worker = ObservationEvaluator(flow_id, [], project_root=root, selection=selection, source_key=source_key,
                                  carried=carried)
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
                     request_id=request_ids[qid])
        if status.get("success") is False or status.get("terminated") is True:
            event["status"] = "failed"
        saved += worker.record(event)
    return dict(run_id=worker.run_id(release, config_id), requests=len(states), saved=saved)


def _get(item, name, default=None):
    return item.get(name, item.get(f"_Performance__{name}", default))


def earlier_results(state, source_run):
    """Every saved result of the source run, unchanged and marked as carried over.

    A re-scored run used to contain only the newly selected metrics, so opening it showed
    a single metric. The earlier results keep their own evaluator provenance.
    """
    results = []
    snapshots = state.get("snapshots") or {}
    groups = [(node, packet) for node, packets in snapshots.items() if isinstance(packets, list)
              for packet in packets if isinstance(packet, dict)]
    groups.append((None, {"performances": state.get("performances") or []}))
    for node, packet in groups:
        for item in packet.get("performances") or []:
            if not isinstance(item, dict) or not isinstance(_get(item, "metric"), str):
                continue
            scope = dict(_get(item, "scope") or {})
            scope["carried_from_run"] = source_run
            if node is not None and node != "observed":
                scope["carried_from_node"] = node
            results.append(Performance(_get(item, "score"), _get(item, "unit", "ratio"), _get(item, "metric"),
                                       _get(item, "did_eval", False) is True, _get(item, "evaluator"),
                                       _get(item, "failure"), _get(item, "evidence"), scope,
                                       _get(item, "direction"), _get(item, "metric_version")))
    return results
