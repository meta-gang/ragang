"""Offline example limited to one product, policy and explicit Korean refund statements."""

from pathlib import Path
import re

from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.metrics.profiles import ProfileCheck

RULE = {"rubric_version": "refund-demo-v2", "project_root": Path(__file__).resolve().parent}


class CurrentPolicy(ProfileCheck):
    def evaluate(self, documents):
        if any(doc.get("source_id") == "refund-kr" and doc.get("version") == "v3" for doc in documents):
            return super().evaluate(True)
        complete = all(doc.get("source_id") and doc.get("version") for doc in documents)
        return super().evaluate(False if complete else None)


class RefundWindow(ProfileCheck):
    def evaluate(self, answer):
        match = re.fullmatch(r"(?:구매 후|구매일로부터) ([0-9]{1,3})일 이내(?:에|에는) 환불할 수 (있습니다|없습니다)\.?", answer.strip())
        if not match:
            return super().evaluate(None)
        return super().evaluate(int(match[1]) == 30 and match[2] == "있습니다")


def metrics():
    return [
        JaccardSimilarityMetric(["observed.query", "observed.ret_docs"]),
        CurrentPolicy(["observed.documents"], "refund_support", "current_policy", **RULE),
        RefundWindow(["observed.gen"], "refund_support", "refund_window", **RULE),
        ProfileCheck(["checks.resolution_allowed"], "refund_support", "resolution_allowed", **RULE),
    ]
