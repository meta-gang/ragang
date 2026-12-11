"""Compare groundedness alone with a source-specific duration check on the same eight answers."""

import argparse
import json
from pathlib import Path

from ragang.calibration import LoopbackJudge
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall
from ragang.metrics.quantities import ExactQuantityCheck


ROOT = Path(__file__).resolve().parent
# Alternate representations and wrong values for two independent policy fields.
CASES = [
    ("bootpay-expiry", "API 토큰의 유효기간은", "30분",
     [("30분", True), ("1,800초", True), ("90분", False), ("30초", False)]),
    ("channel-timeout", "Polling 앱의 기본 제한 시간은", "30초",
     [("30초", True), ("0.5분", True), ("30분", False), ("90초", False)]),
]


def compare(adapter):
    corpus = json.loads((ROOT / "company_sources.json").read_text(encoding="utf-8"))
    passages = {case["id"]: case["document"] for case in corpus["cases"]}
    grounding = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=adapter)
    rows = []
    for case_id, field, expected, quantities in CASES:
        rule = ExactQuantityCheck(["observed.gen"], "api_support", "duration", expected=expected,
                                  rubric_version=case_id, project_root=ROOT)
        for value, correct in quantities:
            # The typed service field is the sole source of the displayed answer.
            answer = f"{field} {value}입니다."
            judgment = grounding.evaluate([passages[case_id]], answer)
            baseline = judgment.score == 1 if judgment.did_eval else None
            checked = rule.evaluate(value)
            assert checked.did_eval
            unit_pass = checked.score == 1
            rows.append({"case_id": case_id, "value": value, "correct": correct,
                         "grounding_pass": baseline, "quantity_pass": unit_pass,
                         "both_pass": False if not unit_pass else baseline})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1")
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    with LoopbackJudge(args.endpoint, args.model) as judge:
        print(json.dumps({"model": args.model, "rows": compare(judge)}, ensure_ascii=False, indent=2))
