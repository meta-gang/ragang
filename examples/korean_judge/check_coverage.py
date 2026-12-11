"""Replay deliberately complete and partial requests using two independently sourced Korean support questions."""

import argparse
from collections import Counter
import json
from pathlib import Path

from ragang.calibration import LoopbackJudge
from ragang.metrics.builtin.e2e.coverage import SubquestionCoverageMetric


# The first three pairs were used during implementation. Keep the second panel separate.
PANELS = {
    "development": [("toss-approval", "toss-window"), ("portone-amount", "portone-exception"),
                    ("bootpay-expiry", "bootpay-schedules")],
    "holdout": [("channel-timeout", "channel-page"), ("naver-token", "naver-format"),
                ("roout-return-cost", "roout-exchange-stock")],
}


def evaluate_panel(cases, pairs, judge):
    counts = {target: Counter() for target in ("documents", "answer")}
    records = []
    for first_id, second_id in pairs:
        first, second = cases[first_id], cases[second_id]
        checklist = {first_id: [first["query"], second["query"]]}
        for target, expected, content in (
            ("documents", [True, True], [first["document"], second["document"]]),
            ("documents", [True, False], [first["document"]]),
            ("answer", [True, False], first["correct"]),
            ("answer", [False, True], second["wrong"]),
        ):
            rule = SubquestionCoverageMetric([], checklists=checklist, target=target, llm_adapter=judge)
            result = rule.evaluate(first_id, content)
            actual = [item["covered"] for item in result.evidence] if result.did_eval else None
            count = counts[target]
            count["expected_items"] += len(expected)
            if actual is None:
                count["unmeasured_items"] += len(expected)
            else:
                count["measured_items"] += len(actual)
                for found, label in zip(actual, expected, strict=True):
                    count["matched" if found == label else "false_coverage" if found else "missed_coverage"] += 1
            records.append({"questions": [first_id, second_id], "target": target, "expected": expected,
                            "observed": actual, "failure": (result.failure or {}).get("type")})
    return {"counts": counts, "cases": records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1")
    parser.add_argument("--model", required=True)
    parser.add_argument("--panel", choices=tuple(PANELS) + ("all",), default="all")
    args = parser.parse_args()
    corpus = json.loads(Path(__file__).with_name("company_sources.json").read_text(encoding="utf-8"))
    cases = {case["id"]: case for case in corpus["cases"]}
    with LoopbackJudge(args.endpoint, args.model) as judge:
        results = {name: evaluate_panel(cases, pairs, judge) for name, pairs in PANELS.items()
                   if args.panel in (name, "all")}
    print(json.dumps({"model": args.model, "panels": results}, ensure_ascii=False, indent=2))
