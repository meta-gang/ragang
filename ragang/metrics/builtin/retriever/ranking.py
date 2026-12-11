"""Reference-based retrieval evaluation using stable document IDs and ir_measures."""

from copy import deepcopy
from hashlib import sha256
from importlib.metadata import version
import json

from ragang.core.bases.abstracts.base_metric import BaseMetric
from ragang.core.bases.datas.performance import Performance
from ragang.metrics.builtin._validation import valid_text


class RankedRetrievalMetric(BaseMetric):
    """Score the first k returned source IDs against judgments for one sample.

    Grades of 1 or more are relevant. nDCG uses the trec_eval linear gain.
    Unjudged IDs receive zero gain and are counted separately in the evidence.
    Use unique chunk IDs when retrieval and judgments are both at chunk level.
    """

    metric_version = "1"
    result_metric_version = metric_version
    result_unit = "ratio"
    result_direction = "higher"

    def __init__(self, param_src, *, qrels, measure="nDCG", k=10):
        super().__init__(param_src)
        if measure not in ("nDCG", "Recall", "RR") or type(k) is not int or not 1 <= k <= 2**31 - 1:
            raise ValueError("Choose nDCG, Recall or RR and a positive 32-bit cutoff")
        if not isinstance(qrels, dict) or not all(
            valid_text(key) and isinstance(grades, dict) and all(
                valid_text(doc) and type(grade) is int and 0 <= grade <= 2**31 - 1
                for doc, grade in grades.items()) for key, grades in qrels.items()
        ):
            raise ValueError("qrels must map sample IDs to document IDs and nonnegative 32-bit integer grades")
        try:
            import ir_measures
        except ImportError as exc:
            raise ImportError("Install ragang[ir] to use RankedRetrievalMetric") from exc
        self._ir = ir_measures
        self._measure = {"nDCG": ir_measures.nDCG, "Recall": ir_measures.R, "RR": ir_measures.RR}[measure] @ k
        self._qrels = deepcopy(qrels)
        content = json.dumps(self._qrels, sort_keys=True, separators=(",", ":")).encode()
        self.reference_digest = sha256(content).hexdigest()
        self.library_version = version("ir-measures")
        self.provider_version = version("pytrec-eval-terrier")
        self.k = k
        self.measure = measure
        self.result_name = f"Retrieval {measure}@{k}"

    def evaluate(self, sample_id, documents):
        identity = dict(metric=self.result_name, unit=self.result_unit, direction=self.result_direction,
                        metric_version=self.metric_version)
        grades = self._qrels.get(sample_id) if valid_text(sample_id) else None
        if not grades or not any(grades.values()):
            return Performance(**identity, _eval=False, failure={
                "type": "insufficient_input", "message": "이 질문에 관련 문서로 표시한 ID가 없습니다."})
        if not isinstance(documents, (list, tuple)):
            return Performance(**identity, _eval=False, failure={
                "type": "insufficient_input", "message": "검색 결과 목록이 기록되지 않았습니다."})
        ids = []
        for document in documents[:self.k]:
            if not isinstance(document, dict) or not valid_text(document.get("source_id")):
                return Performance(**identity, _eval=False, failure={
                    "type": "insufficient_input", "message": "상위 검색 결과에 문서 ID가 빠져 있습니다."})
            ids.append(document["source_id"])
        if len(set(ids)) != len(ids):
            return Performance(**identity, _eval=False, failure={
                "type": "invalid_metric_input", "message": "상위 결과에 같은 문서 ID가 두 번 있습니다. 평가 단위에 맞는 고유 ID가 필요합니다."})
        # trec_eval treats embedded NUL as a terminator. Keep service IDs opaque at the native boundary.
        provider_ids = {doc_id: str(index) for index, doc_id in enumerate(dict.fromkeys([*grades, *ids]))}
        judgments = {provider_ids[doc_id]: grade for doc_id, grade in grades.items()}
        run = {provider_ids[doc_id]: len(ids) - index for index, doc_id in enumerate(ids)}
        score = self._ir.calc_aggregate([self._measure], {"q": judgments}, {"q": run})[self._measure]
        relevant = sum(value > 0 for value in grades.values())
        hits = sum(grades.get(doc_id, 0) > 0 for doc_id in ids)
        unjudged = sum(doc_id not in grades for doc_id in ids)
        scope = {"cutoff": self.k, "documents_total": len(documents), "ranks_evaluated": len(ids),
                 "relevant_total": relevant, "relevant_retrieved": hits, "unjudged_retrieved": unjudged}
        reason = f"상위 {self.k}개에서 기준 문서 {relevant}개 중 {hits}개를 찾았습니다."
        if unjudged:
            reason += f" 관련성을 표시하지 않은 검색 결과 {unjudged}개는 점수 계산에서 관련도 0으로 처리했습니다."
        return Performance(**identity, score=score, scope=scope, evidence=[{"reason": reason}])
