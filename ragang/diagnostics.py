"""Conservative, gold-free diagnostics derived from observed runtime state."""

from __future__ import annotations

from typing import Any

from ragang.evaluator import performance_metadata_error, valid_score_value


def _serialized(state: Any) -> dict:
    return state.serialize() if hasattr(state, "serialize") else state


def _field(performance: dict, public: str, private: str, default=None):
    return performance.get(public, performance.get(private, default))


def _execution_path(trace: list[dict], target_execution_id: str) -> list[str]:
    """Return deterministic causal ancestry labels for a failed execution.

    Merge nodes can have multiple parents, so this is a topologically ordered
    ancestry list rather than a claim that only one linear path existed.
    """
    event_by_id = {event.get("execution_id"): event for event in trace}
    visited: set[str] = set()
    ordered: list[dict] = []

    pending = [(target_execution_id, False)]
    while pending:
        execution_id, parents_visited = pending.pop()
        event = event_by_id.get(execution_id)
        if event is None:
            continue
        if parents_visited:
            ordered.append(event)
        elif execution_id not in visited:
            visited.add(execution_id)
            pending.append((execution_id, True))
            pending.extend((parent, False) for parent in reversed(event.get("parent_execution_ids") or []))

    return [
        f"{event.get('module_id', 'unknown')}#{event.get('execution_index', '?')}"
        for event in ordered
    ]


def _answer_retrieval_frontier(payload: dict) -> tuple[list[list], bool]:
    """Find nearest recorded retrieval output on each final answer ancestry path.

    Earlier failed/empty attempts remain observations, but a successful retry must
    not turn into an unsupported claim that the final answer lacked evidence.
    Raw snapshot content is used only to inspect presence and is not copied.
    """
    trace = payload.get("execution_trace") or []
    completed = [event for event in trace if event.get("status") == "completed"]
    answer_events = [event for event in completed if "gen" in (event.get("output_keys") or [])]
    final = answer_events[-1] if answer_events else completed[-1] if completed else None
    if final is not None:
        by_id = {event.get("execution_id"): event for event in trace}
        frontier, visited = [], set()
        pending = [final]
        while pending:
            event = pending.pop()
            execution_id = event.get("execution_id")
            if execution_id in visited:
                continue
            visited.add(execution_id)
            snapshots = (payload.get("snapshots") or {}).get(event.get("module_id")) or []
            index = event.get("execution_index", 0) - 1
            if 0 <= index < len(snapshots):
                docs = (snapshots[index].get("data") or {}).get("ret_docs")
                if isinstance(docs, list):
                    frontier.append(docs)
                    continue
            pending.extend(by_id[parent] for parent in reversed(event.get("parent_execution_ids") or [])
                           if parent in by_id)
        return frontier, True
    # Legacy payloads have no execution ancestry. Inspect only each module's
    # latest retrieval snapshot and explicitly lower inference confidence.
    frontier = []
    for snapshots in (payload.get("snapshots") or {}).values():
        retrieval_outputs = [(snapshot.get("data") or {}).get("ret_docs") for snapshot in snapshots or []]
        retrieval_outputs = [docs for docs in retrieval_outputs if isinstance(docs, list)]
        if retrieval_outputs:
            frontier.append(retrieval_outputs[-1])
    return frontier, False


_SELECTIVE_NAMES = {"Context Sufficiency": "context_sufficiency", "Answer Abstention": "answer_abstention"}


def _final_selective_votes(payload, votes, e2e):
    """Select verdicts about the final response and its nearest judged context on each branch."""
    sufficiency = set(e2e.get("context_sufficiency", ()))
    abstention = set(e2e.get("answer_abstention", ()))
    snapshots = payload.get("snapshots") or {}
    trace = payload.get("execution_trace") or []
    if not trace:
        # Legacy histories and external observations record snapshots without ancestry.
        for module, history in snapshots.items():
            latest = votes.get((module, len(history or [])), {})
            data = ((history[-1].get("data") or {}) if history else {})
            sufficiency.update(latest.get("context_sufficiency", ()))
            if (isinstance(data.get("ret_docs"), list) and "context_sufficiency" not in latest
                    and not e2e.get("context_sufficiency")):
                sufficiency.add(None)
            if "gen" not in data or data["gen"] == payload.get("gen"):
                abstention.update(latest.get("answer_abstention", ()))
        return sufficiency, abstention

    final = next((event for event in reversed(trace) if event.get("status") == "completed"
                  and "gen" in (event.get("output_keys") or [])), None)
    if final is None:
        return set(), set()
    final_votes = votes.get((final.get("module_id"), final.get("execution_index")), {})
    abstention.update(final_votes.get("answer_abstention", ()))
    by_id = {event.get("execution_id"): event for event in trace}
    pending, visited = [final], set()
    while pending:
        event = pending.pop()
        execution_id = event.get("execution_id")
        if execution_id in visited:
            continue
        visited.add(execution_id)
        module, index = event.get("module_id"), event.get("execution_index")
        judged = votes.get((module, index), {}).get("context_sufficiency", set())
        if judged:
            sufficiency.update(judged)
            continue
        history = snapshots.get(module) or []
        if isinstance(index, int) and 1 <= index <= len(history):
            if isinstance((history[index - 1].get("data") or {}).get("ret_docs"), list):
                # This path supplied fresh documents. An earlier retrieval verdict cannot cover them.
                if not e2e.get("context_sufficiency"):
                    sufficiency.add(None)
                continue
        pending.extend(by_id[parent] for parent in event.get("parent_execution_ids") or [] if parent in by_id)
    return sufficiency, abstention


def diagnose_state(state: Any) -> dict:
    """Derive observations and possible causes from a query's results.

    Args:
        state: A ``State`` or its serialized form.

    Returns:
        The JSON-ready diagnosis.
    """
    payload = _serialized(state)
    observations = []
    inferences = []
    evaluated = 0
    not_evaluated = 0
    missing_evaluation_input = False
    other_evaluation_failure = False
    empty_retrieval_modules = []
    execution_trace = payload.get("execution_trace") or []
    execution_summary = payload.get("execution_summary") or {}
    failed_executions = [
        event for event in execution_trace if event.get("status") == "failed"
    ]
    repeated_modules = execution_summary.get("repeated_modules") or []

    for event in failed_executions:
        failure = event.get("failure") or {}
        observations.append({
            "code": "graph.execution_failed",
            "stage": "execution",
            "module": event.get("module_id"),
            "execution": event.get("execution_index"),
            "failure_type": failure.get("type", "execution_error"),
            "path": _execution_path(execution_trace, event.get("execution_id")),
            "message": failure.get("message", "모듈 실행이 실패했습니다."),
        })

    for repeated in repeated_modules:
        observations.append({
            "code": "graph.module_revisited",
            "stage": "execution",
            "module": repeated.get("module_id"),
            "executions": repeated.get("executions"),
            "revisits": repeated.get("revisits"),
            "message": "순환 또는 재시도 경로에서 모듈이 반복 실행되었습니다.",
        })

    if execution_summary.get("termination_reason") == "max_steps":
        observations.append({
            "code": "graph.max_steps_reached",
            "stage": "execution",
            "message": "설정된 최대 실행 단계에 도달하여 흐름을 중단했습니다.",
        })

    performance_groups = []
    snapshot_votes = {}
    e2e_votes = {}
    for module_name, snapshots in (payload.get("snapshots") or {}).items():
        for execution_index, snapshot in enumerate(snapshots or []):
            data = snapshot.get("data") or {}
            if isinstance(data.get("ret_docs"), list) and not data["ret_docs"]:
                empty_retrieval_modules.append(module_name)
                observations.append({
                    "code": "retrieval.empty",
                    "stage": "retrieval",
                    "module": module_name,
                    "execution": execution_index + 1,
                    "message": "검색 모듈이 문서를 반환하지 않았습니다.",
                })
            votes = snapshot_votes[(module_name, execution_index + 1)] = {}
            performance_groups.append(("module", module_name, snapshot.get("performances") or [], votes))
    performance_groups.append(("e2e", "E2E", payload.get("performances") or [], e2e_votes))

    for stage, module_name, performances, votes in performance_groups:
        for performance in performances:
            raw_score = _field(performance, "score", "_Performance__score")
            failure = _field(performance, "failure", "_Performance__failure", None)
            metadata_error = performance_metadata_error(performance)
            did_eval = (metadata_error is None and not failure
                        and _field(performance, "did_eval", "_Performance__did_eval", False) is True
                        and valid_score_value(raw_score))
            metric = _field(performance, "metric", "_Performance__metric")
            if not isinstance(metric, str) or not metric.strip():
                metric = "Invalid metric identity"
            scope = _field(performance, "scope", "_Performance__scope", {}) or {}
            signal = scope.get("signal") if isinstance(scope, dict) else None
            if not did_eval and signal is None:
                signal = _SELECTIVE_NAMES.get(metric)
            if signal in ("context_sufficiency", "answer_abstention"):
                unit = _field(performance, "unit", "_Performance__unit")
                complete = did_eval and unit == "binary" and raw_score in (0, 1)
                if signal == "context_sufficiency" and isinstance(scope, dict) and scope.get("documents_truncated"):
                    complete = False
                votes.setdefault(signal, set()).add(raw_score if complete else None)
            if did_eval:
                evaluated += 1
                continue
            not_evaluated += 1
            if not isinstance(failure, dict):
                failure = {}
            failure_type = failure.get("type", "not_evaluated")
            failure_message = failure.get("message", "평가 결과가 생성되지 않았습니다.")
            if metadata_error:
                failure_type = "invalid_performance_metadata"
                failure_message = "지표 메타데이터가 선언된 형식과 일치하지 않습니다."
            if failure_type in ("insufficient_input", "invalid_metric_input", "degenerate_samples"):
                missing_evaluation_input = True
            else:
                other_evaluation_failure = True
            observations.append({
                "code": "evaluator.not_evaluated",
                "stage": stage,
                "module": module_name,
                "metric": metric,
                "failure_type": failure_type if isinstance(failure_type, str) else "not_evaluated",
                "message": failure_message if isinstance(failure_message, str) else "평가 결과가 생성되지 않았습니다.",
            })

    answer_retrieval, ancestry_available = _answer_retrieval_frontier(payload)
    if answer_retrieval and all(not documents for documents in answer_retrieval) and payload.get("gen"):
        inferences.append({
            "code": "answer_without_retrieved_evidence",
            "possible_cause": "최종 답변의 기록된 경로에서 최근 검색 결과가 비어 있습니다.",
            "confidence": "medium" if ancestry_available else "low",
            "confidence_basis": "heuristic_rule_not_calibrated_probability",
            "based_on": ["retrieval.latest_answer_ancestry_empty", "state.gen_present"],
            "next_action": "답변가능성/안전 거절 동작과 검색 설정을 확인하세요.",
        })
    sufficiency, abstention = _final_selective_votes(payload, snapshot_votes, e2e_votes)
    answer = payload.get("gen")
    if not isinstance(answer, str) or not answer.strip() or execution_summary.get("success") is False:
        abstention.clear()
    if sufficiency == {0} and abstention == {0}:
        inferences.append({
            "code": "answered_with_insufficient_context",
            "possible_cause": "판정자가 검색 문맥이 불충분하다고 본 질문에 최종 답변이 회피 없이 답했습니다. "
                              "모델 내부 지식에 의존했거나 환각했을 수 있습니다.",
            "confidence": "low",
            "confidence_basis": "llm_judge_signals_not_calibrated_probability",
            "based_on": ["metric.context_sufficiency=0", "metric.answer_abstention=0"],
            "next_action": "검색 범위(top-k, 쿼리 재작성)를 넓히거나, 근거가 부족할 때 답변을 유보하도록 "
                           "생성 프롬프트를 조정한 뒤 faithfulness 지표와 함께 재평가하세요.",
        })
    elif sufficiency == {1} and abstention == {1}:
        inferences.append({
            "code": "abstained_despite_sufficient_context",
            "possible_cause": "판정자가 충분하다고 본 문맥이 있었는데도 최종 답변이 답변을 유보했습니다.",
            "confidence": "low",
            "confidence_basis": "llm_judge_signals_not_calibrated_probability",
            "based_on": ["metric.context_sufficiency=1", "metric.answer_abstention=1"],
            "next_action": "생성 프롬프트의 거절 조건, 문맥 길이 제한(잘림), 문서 순서를 확인하세요.",
        })
    if missing_evaluation_input:
        inferences.append({
            "code": "evaluator_input_risk",
            "possible_cause": "일부 지표에 필요한 입력이 없거나 계산 조건을 충족하지 못했습니다.",
            "confidence": "medium",
            "based_on": ["evaluator.not_evaluated"],
            "next_action": "등록한 입력 참조와 해당 실행의 검색 문서·응답 표본을 확인하세요.",
        })
    if other_evaluation_failure:
        inferences.append({
            "code": "evaluator_health_risk",
            "possible_cause": "평가자 또는 평가 입력/출력 파싱이 불안정할 수 있습니다.",
            "confidence": "medium",
            "based_on": ["evaluator.not_evaluated"],
            "next_action": "실패 유형, judge 모델, metric fingerprint를 기준으로 재실행을 비교하세요.",
        })
    if failed_executions or execution_summary.get("termination_reason") == "max_steps":
        inferences.append({
            "code": "graph_execution_risk",
            "possible_cause": "실행 경로, 분기 조건, 재시도 정책 또는 외부 모듈을 점검해야 합니다.",
            "confidence": "medium",
            "based_on": [
                "graph.execution_failed" if failed_executions else "graph.max_steps_reached"
            ],
            "next_action": "실패 실행의 parent_execution_ids와 경로를 따라 최초 이상 지점을 확인하세요.",
        })

    total = evaluated + not_evaluated
    return {
        "evaluator_health": {
            "evaluated": evaluated,
            "not_evaluated": not_evaluated,
            "coverage": evaluated / total if total else None,
            "coverage_basis": "recorded_metric_attempts",
        },
        "graph_health": {
            "trace_available": bool(execution_trace),
            "total_executions": execution_summary.get("total_executions", len(execution_trace)),
            "failed_executions": execution_summary.get("failed_executions", len(failed_executions)),
            "module_revisits": execution_summary.get("module_revisits", 0),
            "cycle_or_retry_observed": bool(repeated_modules),
            "total_latency_seconds": execution_summary.get("total_latency_seconds"),
            "terminated": bool(execution_summary.get("terminated", False)),
            "termination_reason": execution_summary.get("termination_reason"),
        },
        "observations": observations,
        "inferences": inferences,
    }
