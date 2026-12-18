from __future__ import annotations

import json
from datetime import datetime
from argparse import Namespace

from ragang.comparison import compare_runs
from ragang.core.utils.cli import get_history, run_started_at


def _select_runs(history: dict, baseline: str | None, candidate: str | None) -> tuple[str, str]:
    if baseline is not None or candidate is not None:
        if not baseline or not candidate:
            raise ValueError("Provide both --baseline and --candidate, or omit both to compare the latest two runs.")
        missing = [run_id for run_id in (baseline, candidate) if run_id not in history]
        if missing:
            raise ValueError(f"History run not found: {', '.join(missing)}")
        return baseline, candidate

    def chronology(key):
        states = history[key]
        started = run_started_at(states)
        if started:
            try:
                return datetime.fromisoformat(started).timestamp(), key
            except (TypeError, ValueError):
                pass
        try:
            return datetime.strptime(key[:12], '%y%m%d%H%M%S').timestamp(), key
        except ValueError:
            raise ValueError('History run has no valid started_at or legacy timestamp') from None
    timestamps = sorted(history, key=chronology)
    if len(timestamps) < 2:
        raise ValueError("At least two history runs are required for comparison.")
    candidate = timestamps[-1]
    # A dashboard re-score copies the answers of its source run. Comparing the two would only compare
    # evaluators on identical answers, so the latest run with other answers is the default baseline.
    for earlier in reversed(timestamps[:-1]):
        if _answer_source(history, earlier) != _answer_source(history, candidate):
            return earlier, candidate
    return timestamps[-2], candidate


def _answer_source(history: dict, key: str) -> str:
    """Return the run whose answers a run holds: its re-score source, or the run itself."""
    for state in (history.get(key) or {}).values():
        source = (state.get('run_metadata') or {}).get('evaluation_source') if isinstance(state, dict) else None
        if isinstance(source, str) and source:
            return source
    return key


def _run_time_label(run_key: str, states: dict) -> str:
    for state in states.values():
        metadata = state.get('run_metadata') or {}
        started = metadata.get('started_at')
        if isinstance(started, str):
            try:
                label = datetime.fromisoformat(started).astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
                release = metadata.get('release')
                if metadata.get('source') == 'external_observation' and isinstance(release, str) and release.isprintable():
                    return f"{release} · {label}"
                return label
            except ValueError:
                pass
    try:
        return datetime.strptime(run_key[:12], '%y%m%d%H%M%S').strftime('%Y-%m-%d %H:%M:%S')
    except ValueError:
        return '시각 정보 없음'


def _print_excluded(paired: dict) -> None:
    if paired["excluded"]:
        missing = paired["not_evaluated"]
        absent = paired.get("not_recorded") or {"baseline": 0, "candidate": 0}
        parts = []
        if missing["baseline"] or missing["candidate"]:
            parts.append(f"미평가: 기준 실행 {missing['baseline']}개, 비교 실행 {missing['candidate']}개")
        if absent["baseline"] or absent["candidate"]:
            parts.append(f"이 지표 기록 없음: 기준 실행 {absent['baseline']}개, 비교 실행 {absent['candidate']}개")
        print(f"    제외한 질문 {paired['excluded']}개" + (f" ({'; '.join(parts)})" if parts else ""))


def _print_report(report: dict, *, baseline_label: str, candidate_label: str):
    print(f"기준 실행: {baseline_label}")
    print(f"비교 실행: {candidate_label}")
    config_label = "평가 설정" if report['configuration'].get('scope') == 'observation_evaluators' else "실행 설정"
    print(f"{config_label}: {'동일' if report['configuration']['match'] else '다름'}")
    baseline_health = report["evaluator_health"]["baseline"]
    candidate_health = report["evaluator_health"]["candidate"]
    print(
        "평가 완료 / 기록된 평가: "
        f"{baseline_health['evaluated']}/{baseline_health['evaluated'] + baseline_health['not_evaluated']}"
        " -> "
        f"{candidate_health['evaluated']}/{candidate_health['evaluated'] + candidate_health['not_evaluated']}"
    )
    durations = [report['latency_seconds'][key] for key in ('baseline_mean', 'candidate_mean')]
    print("질문별 모듈 실행 시간 합의 평균: " + " -> ".join(
        f"{value}s" if value is not None else "미기록" for value in durations
    ))
    for metric in report["metrics"]:
        if metric["delta"] is None:
            print(f"[{metric['module']}] {metric['metric']}: 비교할 공통 유효 평가가 없거나 평가 조건이 다릅니다.")
            _print_excluded(metric['paired'])
            continue
        paired = metric['paired']
        print(
            f"[{metric['module']}] {metric['metric']}: "
            f"{paired['baseline_mean']} -> {paired['candidate_mean']} "
            f"(차이 {metric['delta']:+g} {metric['unit']}; "
            f"공통 유효 표본 {paired['evaluated']}개)"
        )
        _print_excluded(paired)
        counts = paired.get('difference_counts')
        if counts:
            print(f"    질문별: 비교 실행이 높음 {counts['candidate_higher']} · 낮음 {counts['candidate_lower']}"
                  f" · 같음 {counts['equal']}")
        bootstrap = paired.get('bootstrap') or {}
        interval = bootstrap.get('interval')
        if interval:
            if interval[0] == interval[1] == 0:
                verdict = "모든 질문에서 차이 없음"
            else:
                verdict = "0을 포함하지 않음" if bootstrap.get('excludes_zero') else "0을 포함함(차이 불확실)"
            print(f"    차이의 95% paired bootstrap 구간: [{interval[0]:+g}, {interval[1]:+g}] {verdict}")
        elif bootstrap.get('note') == 'numeric_range_exceeded':
            print("    질문별 점수 차이가 수치 표현 범위를 넘어 bootstrap 구간을 계산할 수 없습니다.")
        elif bootstrap.get('note'):
            print("    표본이 적어 bootstrap 구간을 계산하지 않았습니다.")
    for warning in report["warnings"]:
        print(f"확인: {warning.replace('configuration fingerprint', '설정 정보')}")
    print('원본 실행 ID와 설정 정보는 --json에서 확인할 수 있습니다.')


def run(args: Namespace):
    """Run ``ragang compare``: compare two saved runs.

    Returns:
        The comparison report that was printed.

    Raises:
        ValueError: If the runs cannot be found or only one was named.
    """
    history = get_history(args.flow_id)
    baseline_run, candidate_run = _select_runs(history, args.baseline, args.candidate)
    report = compare_runs(history[baseline_run], history[candidate_run])
    report["baseline_run"] = baseline_run
    report["candidate_run"] = candidate_run
    if args.json_output:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        same_answers = _answer_source(history, baseline_run) == _answer_source(history, candidate_run)
        if same_answers and baseline_run != candidate_run:
            print("참고: 두 실행은 같은 답변을 평가한 것입니다(대시보드 재평가). 차이는 평가 설정에서만 생깁니다.")
        elif args.baseline is None and _answer_source(history, candidate_run) != candidate_run:
            print("참고: 최근 실행은 다른 실행의 답변을 다시 평가한 것이라, 답변이 다른 그 이전 실행을 기준으로 골랐습니다. "
                  "--baseline과 --candidate로 직접 고를 수 있습니다.")
        _print_report(report, baseline_label=_run_time_label(baseline_run, history[baseline_run]),
                      candidate_label=_run_time_label(candidate_run, history[candidate_run]))
    return report
