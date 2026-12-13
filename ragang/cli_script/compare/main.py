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
    return timestamps[-2], timestamps[-1]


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
        print(f"    제외한 질문 {paired['excluded']}개"
              f" (미평가: 기준 실행 {missing['baseline']}개, 비교 실행 {missing['candidate']}개)")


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
        _print_report(report, baseline_label=_run_time_label(baseline_run, history[baseline_run]),
                      candidate_label=_run_time_label(candidate_run, history[candidate_run]))
    return report
