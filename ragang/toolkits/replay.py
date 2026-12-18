"""Evaluate captured answers from a persisted run, keeping the source history intact."""

from hashlib import sha256
import re

from ragang.core.utils.cli import file_lock, get_history, history_path
from ragang.core.bases.datas.performance import Performance
from ragang.judge_availability import MAX_CONSECUTIVE_OUTAGES, JudgeUnavailable
from ragang.observations import ObservationEvaluator
from ragang.toolkits.catalog import METRICS, dependencies_installed
from ragang.toolkits.judges import check_judge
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
        The new run ID, the number of requests and the number of newly saved results. When the judge
        failed on the way, also the number of requests left out and the reason. The next call with the
        same selection continues with those.

    Raises:
        ValueError: If no metric is selected, a selected metric's library is not installed, or the run is
            not in the history.
        JudgeUnavailable: If the judge cannot be used. No run is created.
    """
    if not selection.metrics:
        raise ValueError("Select at least one metric first.")
    missing = sorted({METRICS[key].library for key in selection.metrics if not dependencies_installed(METRICS[key].library)})
    if missing:
        # Every request would only record the missing package, so no run is created.
        commands = ", ".join(f'pip install "ragang[{extra}]"' for extra in missing)
        raise ValueError(f"Install {' and '.join(missing)} for the selected metrics ({commands}), "
                         "then restart the dashboard. No run was created.")
    if any(METRICS[key].judge for key in selection.metrics):
        check_judge(selection)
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
    saved = skipped = consecutive = 0
    outage = None
    for qid, state in states.items():
        event = saved_inputs(state)
        status = state.get("execution_summary") or {}
        answer = state.get("gen")
        event.update(query=state.get("query"), answer=answer, release=release, sample_id=state.get("sample_id"),
                     request_id=request_ids[qid])
        if status.get("success") is False or status.get("terminated") is True:
            event["status"] = "failed"
        try:
            # After repeated failures the rest is only looked up, so a hanging server is not asked each time.
            saved += worker.record(event, evaluate=consecutive < MAX_CONSECUTIVE_OUTAGES)
            consecutive = 0
        except JudgeUnavailable as exc:
            outage = outage or exc
            consecutive += 1
            skipped += 1
    if outage and skipped == len(states):
        raise outage
    result = dict(run_id=worker.run_id(release, config_id), requests=len(states), saved=saved)
    if outage:
        result.update(skipped=skipped, code=outage.kind, **outage.problem.context())
    return result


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
