"""Retriever 성능 평가를 위한 메트릭 클래스를 정의하는 모듈입니다.

이 모듈의 메트릭들은 텍스트 기반, 임베딩 기반, 정답 데이터셋(Ground Truth) 기반 등
다양한 방식으로 Retriever의 성능을 측정합니다.

모듈 설계 노트
==============

.. note:: **Input 데이터 형식**

    모든 메트릭은 텍스트 데이터가 사전에 전처리되었다고 가정합니다.
    (특수문자 제거, 불용어 제거, 토큰화 등)

    - **query**: 단일 텍스트 문자열
    - **ret_docs**: 문서 텍스트들의 리스트
      (예: ``["문서1 텍스트", "문서2 텍스트", ...]``)

.. note:: **Output 데이터 형식**

    모든 메트릭은 ``Performance`` 데이터 클래스 객체를 반환합니다.
    (예: ``Performance(score=0.78, unit='%', metric='Precision')``)


**주요 설계 고려사항**
--------------------

1.  **전처리 범위**:
    이 모듈은 텍스트 전처리 기능을 직접 구현하지 않습니다.
    평가를 수행하기 전에 사용자가 자신의 요구사항에 맞게
    데이터 전처리를 완료해야 합니다.

2.  **입력 데이터 타입**:
    메트릭의 특성에 따라 텍스트(``str``) 또는 임베딩(``np.ndarray``)을
    입력으로 받습니다. 각 클래스의 ``evaluate`` 메소드 Docstring에
    필요한 입력 타입이 명시되어 있습니다.

"""

from ragang.metrics.builtin._validation import (
    embedding_failure, embedding_groups, text_input_failure, unit_embedding_rows, valid_text, valid_texts,
)
from ragang.metrics.builtin.retriever._geometry import cosine_at_least, mean_cosine_distance
import numpy as np
from ragang.core.bases.datas.performance import Performance
from ragang.core.bases.abstracts.base_metric import BaseMetric

from typing import List
from scipy.stats import kendalltau

# --- 공통 기반 클래스 및 어댑터 import ---
from ragang.adapters.embedding_adapter import BaseEmbeddingAdapter
from ragang.adapters.llm_adapter import BaseLLMAdapter
from ragang.metrics.builtin.text_analysis import TextAnalyzer


def _mean_embedding_distance(query, docs, metric, *, manhattan=False):
    with np.errstate(over="ignore"):
        differences = docs - query
    scale = np.max(np.abs(differences))
    if scale == 0:
        return Performance(score=0.0, unit='distance', metric=metric)
    if np.isfinite(scale):
        differences /= scale
    else:
        scale = max(np.max(np.abs(query)), np.max(np.abs(docs)))
        differences = (docs / scale) - (query / scale)
    if manhattan:
        distances = np.abs(differences).sum(axis=1)
    else:
        distances = np.hypot.reduce(differences, axis=1)
    with np.errstate(over="ignore"):
        score = distances.mean() * scale
    if not np.isfinite(score):
        return Performance(unit='distance', metric=metric, _eval=False,
                           failure={"type": "nonfinite_distance", "message": "Mean distance exceeds the numeric range."})
    return Performance(score=float(score), unit='distance', metric=metric)


class BaseBuiltinMetric(BaseMetric):
    def __init__(self, param_src: list[str], llm_adapter: BaseLLMAdapter = None, embedding_adapter: BaseEmbeddingAdapter = None):
        super().__init__(param_src)
        self.llm_adapter = llm_adapter
        self.embedding_adapter = embedding_adapter


class _LexicalMetric(BaseBuiltinMetric):
    """Shared analyzer setup for token-based retrieval metrics.

    ``tokenizer`` selects the :class:`TextAnalyzer` backend. The resolved
    backend and stopword policy are stored in ``self.lexical_analyzer`` so they become
    part of the evaluator provenance and fingerprint.
    """

    metric_version = "2"

    def __init__(self, param_src: list[str], llm_adapter: BaseLLMAdapter = None,
                 embedding_adapter: BaseEmbeddingAdapter = None, tokenizer: str = "auto",
                 stopwords=True, extra_stopwords=()):
        super().__init__(param_src, llm_adapter, embedding_adapter)
        self._analyzer = TextAnalyzer(tokenizer, stopwords=stopwords, extra_stopwords=extra_stopwords)
        self.lexical_analyzer = self._analyzer.describe()
        if self._analyzer.resolved_backend == "whitespace":
            # Legacy whitespace mode keeps the version-1 calculation.
            self.metric_version = "1"

    def _result(self, score=None, *, scope=None, failure=None):
        return Performance(score=score, unit=self.result_unit, metric=self.result_name, scope=scope,
                           _eval=failure is None, failure=failure, direction=self.result_direction,
                           metric_version=self.result_metric_version)

    @property
    def result_metric_version(self):
        return None if self.metric_version == "1" else self.metric_version

    @property
    def result_direction(self):
        return "higher" if self.result_metric_version else None

    def _no_terms(self, scope):
        return self._result(scope=scope, failure={
            "type": "insufficient_input",
            "message": "No content terms remained after tokenization and stopword removal."})


class KeywordMatchingMetric(_LexicalMetric):
    """쿼리와 문서 간의 키워드 매칭 비율을 평가합니다.

    각 문서의 내용어(content term) 중 쿼리 내용어와 일치하는 비율을 문서별로 계산하고
    그 평균을 백분율로 반환합니다. 버전 2부터는 ``TextAnalyzer``로 조사·어미를 분리하고
    불용어를 제거한 뒤 비교합니다. ``tokenizer="whitespace"``는 버전 1 계산을 유지합니다.
    """

    result_name = "Keyword Matching Metric"
    result_unit = "%"

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """
        Keyword Matching 점수를 계산합니다.

        :param query: 사용자 원본 쿼리 텍스트
        :type query: str
        :param ret_docs: 검색된 문서 텍스트 리스트
        :type ret_docs: List[str]
        :return: Keyword Matching 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return self._result(failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        query_terms = self._analyzer.terms(query)
        scope = {"lexical_analyzer": self.lexical_analyzer, "query_terms": len(query_terms),
                 "documents_total": len(ret_docs)}
        if not query_terms:
            return self._no_terms(scope)
        scores = []
        for doc in ret_docs:
            doc_tokens = self._analyzer.tokens(doc)
            if not doc_tokens:
                continue
            matched_tokens = sum(1 for token in doc_tokens if token in query_terms)
            scores.append(matched_tokens / len(doc_tokens))
        scope["documents_evaluated"] = len(scores)
        if not scores:
            return self._no_terms(scope)
        return self._result(float(np.mean(scores) * 100), scope=scope)


class JaccardSimilarityMetric(_LexicalMetric):
    """쿼리와 문서 간의 Jaccard 유사도를 평가합니다.

    쿼리와 문서 텍스트를 내용어 집합으로 보고 ``|Q∩D| / |Q∪D|``를 계산합니다.
    검색된 모든 문서에 대한 평균 Jaccard 유사도를 백분율로 반환합니다.
    """

    result_name = "Jaccard Similarity Metric"
    result_unit = "%"

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """
        Jaccard 유사도 점수를 계산합니다.

        :param query: 사용자 원본 쿼리 텍스트
        :type query: str
        :param ret_docs: 검색된 문서 텍스트 리스트
        :type ret_docs: List[str]
        :return: Jaccard 유사도 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return self._result(failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        query_terms = self._analyzer.terms(query)
        scope = {"lexical_analyzer": self.lexical_analyzer, "query_terms": len(query_terms),
                 "documents_total": len(ret_docs)}
        if not query_terms:
            return self._no_terms(scope)
        scores = []
        for doc in ret_docs:
            doc_terms = self._analyzer.terms(doc)
            if not doc_terms:
                continue
            scores.append(len(query_terms & doc_terms) / len(query_terms | doc_terms))
        scope["documents_evaluated"] = len(scores)
        if not scores:
            return self._no_terms(scope)
        return self._result(float(np.mean(scores) * 100), scope=scope)


class QueryTermCoverageMetric(_LexicalMetric):
    """검색 결과 전체가 쿼리의 내용어를 얼마나 포함하는지(어휘 재현율) 평가합니다.

    ``|Q ∩ (D_1 ∪ ... ∪ D_k)| / |Q|``를 백분율로 반환합니다. 고유명사·숫자·제품명처럼
    임베딩 검색이 놓치기 쉬운 쿼리 조건이 검색 결과 어딘가에 나타나는지 확인하는
    gold-free 진단 신호입니다. Keyword Matching(문서 안에서 쿼리 용어의 밀도)과 달리
    쿼리 쪽 재현율을 측정합니다. 어휘 포함은 의미적 관련성이나 답변 가능성을 보장하지 않습니다.
    ``scope``에는 쿼리 용어 수, 포함된 용어 수, 단일 문서 최대 커버리지가 기록되며
    쿼리 용어 자체는 기록하지 않습니다.
    """

    result_name = "Query Term Coverage"
    result_unit = "%"

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        if not (valid_text(query) and valid_texts(ret_docs)):
            return self._result(failure=text_input_failure(texts=(query,), groups=(ret_docs,)))
        query_terms = self._analyzer.terms(query)
        scope = {"lexical_analyzer": self.lexical_analyzer, "query_terms": len(query_terms),
                 "documents_total": len(ret_docs)}
        if not query_terms:
            return self._no_terms(scope)
        doc_terms = [self._analyzer.terms(doc) & query_terms for doc in ret_docs]
        covered = set().union(*doc_terms)
        scope.update({
            "covered_terms": len(covered),
            "best_single_document_coverage": 100 * max(len(terms) for terms in doc_terms) / len(query_terms),
        })
        return self._result(100 * len(covered) / len(query_terms), scope=scope)


class CosineSimilarityMetric(BaseBuiltinMetric):
    """쿼리와 문서 임베딩 간의 평균 코사인 유사도를 평가합니다.

    코사인 유사도는 두 벡터가 가리키는 방향의 유사성을 측정하며,
    -1에서 1 사이의 값을 가집니다. 1에 가까울수록 유사합니다.

    .. note:: 입력되는 벡터들의 크기는 서로 동일해야 합니다.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """
        평균 코사인 유사도 점수를 계산합니다.

        :param query: 사용자 원본 쿼리 텍스트
        :type query: str
        :param ret_docs: 검색된 문서 텍스트 리스트
        :type ret_docs: List[str]
        :return: Jaccard 유사도 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return Performance(unit='-1 to 1', metric='Cosine Similarity Metric', _eval=False,
                               failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        query_vecs, doc_vecs = embedding_groups(
            self.embedding_adapter, [query], ret_docs, cosine=True
        )
        if query_vecs.size == 0 or doc_vecs.size == 0:  # embedding api failed
            return embedding_failure('Cosine Similarity Metric', '-1 to 1')
        query_vec = query_vecs[0]

        similarity_scores = np.clip(doc_vecs @ query_vec, -1.0, 1.0)

        avg_score = np.mean(similarity_scores) if similarity_scores.size else 0.0

        return Performance(score=avg_score, unit="-1 to 1", metric="Cosine Similarity Metric")


class EuclideanDistanceMetric(BaseBuiltinMetric):
    """쿼리와 문서 임베딩 간의 평균 유클리드 거리를 평가합니다.

    유클리드 거리는 벡터 공간에서 두 점 사이의 직선 거리를 나타냅니다.
    값이 작을수록 두 벡터가 가깝다는 것을 의미합니다.

    .. note:: 입력되는 벡터들의 크기는 서로 동일해야 합니다.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """
        평균 유클리드 거리를 계산합니다.

        :param query: 사용자 원본 쿼리 텍스트
        :type query: str
        :param ret_docs: 검색된 문서 텍스트 리스트
        :type ret_docs: List[str]
        :return: Jaccard 유사도 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return Performance(unit='distance', metric='Euclidean Distance Metric', _eval=False,
                               failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        query_vecs, doc_vecs = embedding_groups(
            self.embedding_adapter, [query], ret_docs
        )
        if query_vecs.size == 0 or doc_vecs.size == 0:  # embedding api failed
            return embedding_failure('Euclidean Distance Metric', 'distance')
        return _mean_embedding_distance(query_vecs[0], doc_vecs, 'Euclidean Distance Metric')


class ManhattanDistanceMetric(BaseBuiltinMetric):
    """쿼리와 문서 임베딩 간의 평균 맨해튼 거리를 평가합니다.

    맨해튼 거리는 각 차원의 차이의 절댓값 합으로, 고차원 데이터에서 유용할 수 있습니다.
    값이 작을수록 두 벡터가 가깝다는 것을 의미합니다.

    .. note:: 입력되는 벡터들의 크기는 서로 동일해야 합니다.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """
        평균 맨해튼 거리를 계산합니다.

        :param query: 사용자 원본 쿼리 텍스트
        :type query: str
        :param ret_docs: 검색된 문서 텍스트 리스트
        :type ret_docs: List[str]
        :return: Jaccard 유사도 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return Performance(unit='distance', metric='Manhattan Distance Metric', _eval=False,
                               failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        query_vecs, doc_vecs = embedding_groups(
            self.embedding_adapter, [query], ret_docs
        )
        if query_vecs.size == 0 or doc_vecs.size == 0:  # embedding api failed
            return embedding_failure('Manhattan Distance Metric', 'distance')
        return _mean_embedding_distance(query_vecs[0], doc_vecs, 'Manhattan Distance Metric', manhattan=True)


class NegativeRejectionRateMetric(BaseBuiltinMetric):
    """쿼리와 관련 없는(코사인 유사도 <= 0) 문서의 비율을 평가합니다.

    이 비율(NRR)이 낮을수록 검색 결과에 관련 없는 문서가 적게 포함되었다는 것을 의미합니다.

    .. note:: 입력되는 벡터들의 크기는 서로 동일해야 합니다.
    """

    metric_version = "2"

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """
        NRR(Negative Rejection Rate) 점수를 백분율로 계산합니다.

        :param query: 사용자 원본 쿼리 텍스트
        :type query: str
        :param ret_docs: 검색된 문서 텍스트 리스트
        :type ret_docs: List[str]
        :return: Jaccard 유사도 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return Performance(unit='%', metric='Negative Rejection Rate Metric', _eval=False,
                               metric_version=self.metric_version, direction="lower",
                               failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        query_vecs, doc_vecs = embedding_groups(self.embedding_adapter, [query], ret_docs)
        query_directions, doc_directions = unit_embedding_rows(query_vecs), unit_embedding_rows(doc_vecs)
        if not query_directions.size or not doc_directions.size:
            return embedding_failure('Negative Rejection Rate Metric', '%', metric_version=self.metric_version)
        # cos(q, d) <= 0 iff cos(-q, d) >= 0, including exact orthogonality.
        rejected = cosine_at_least(-query_vecs[0], doc_vecs, -query_directions[0], doc_directions, 0)
        return Performance(score=100 * rejected.mean(), unit='%', metric='Negative Rejection Rate Metric',
                           metric_version=self.metric_version, direction="lower")


class PrecisionMetric(BaseBuiltinMetric):
    """정밀도(Precision)를 평가합니다.

    검색된 문서 중 실제 정답 문서의 비율을 측정합니다.
    'token' 모드(Jaccard 유사도)와 'embedding' 모드(코사인 유사도)를 지원하며,
    유사도가 지정된 임계값(threshold) 이상일 경우 정답으로 간주합니다.

    :ivar mode: 평가 모드 ('token' 또는 'embedding')
    :vartype mode: str
    :ivar threshold: 관련성을 판단하는 유사도 임계값
    :vartype threshold: float
    :ivar embedding_adapter: 'embedding' 모드에서 사용될 임베딩 어댑터
    :vartype embedding_adapter: BaseEmbeddingAdapter, optional
    """

    result_name = "Precision"
    result_unit = "0 to 1"
    result_direction = None
    result_metric_version = None

    def __init__(self, param_src: list[str], mode: str = 'token', threshold: float = 0.5,
                 llm_adapter: BaseLLMAdapter = None,
                 embedding_adapter: BaseEmbeddingAdapter = None, tokenizer: str = 'auto',
                 stopwords=True, extra_stopwords=()):
        """
        :param param_src: 평가 파라미터의 출처. 'module_id.key' 형식의 리스트.
        :type param_src: list[str]
        :param mode: 'token' 또는 'embedding' 중 평가 모드를 선택합니다. 기본값은 'token'입니다.
        :type mode: str
        :param threshold: 유사도가 이 값 이상일 때 정답으로 간주합니다. 기본값은 0.5입니다.
        :type threshold: float
        :param embedding_adapter: 'embedding' 모드에서 사용할 텍스트 임베딩 어댑터.
        :type embedding_adapter: BaseEmbeddingAdapter, optional
        :param tokenizer: 'token' 모드의 TextAnalyzer backend. 'whitespace'는 버전 1 계산입니다.
        :type tokenizer: str
        :raises ValueError: 'embedding' 모드인데 embedding_adapter가 제공되지 않은 경우
        """
        super().__init__(param_src, llm_adapter, embedding_adapter)
        if mode not in ['token', 'embedding']:
            raise ValueError("mode는 'token' 또는 'embedding'만 지원합니다.")
        if mode == 'embedding' and not embedding_adapter:
            raise ValueError("'embedding' 모드에서는 embedding_adapter가 반드시 필요합니다.")

        self.mode = mode
        if (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
                or not -1 <= threshold <= 1):
            raise ValueError("threshold must be a finite number between -1 and 1.")
        self.threshold = threshold
        if mode == 'token':
            self._analyzer = TextAnalyzer(tokenizer, stopwords=stopwords, extra_stopwords=extra_stopwords)
            self.lexical_analyzer = self._analyzer.describe()
            self.metric_version = "1" if self._analyzer.resolved_backend == "whitespace" else "2"
            if self.metric_version == "2":
                self.result_metric_version = self.metric_version
                self.result_direction = "higher"
        else:
            self.metric_version = "2"
            self.result_metric_version = self.metric_version
            self.result_direction = "higher"

    def _result(self, score=None, failure=None, scope=None):
        scope = dict(scope or {})
        if self.mode == "token":
            scope["lexical_analyzer"] = self.lexical_analyzer
        return Performance(score=score, unit=self.result_unit, metric=self.result_name, _eval=failure is None,
                           failure=failure, metric_version=self.result_metric_version, direction=self.result_direction,
                           scope=scope)

    def evaluate(self, retrieved: List[str], ground_truth: List[str]) -> Performance:
        """
        설정된 모드에 따라 정밀도 점수를 계산합니다.

        :param retrieved: 검색된 문서 텍스트 리스트
        :type retrieved: List[str]
        :param ground_truth: 정답 문서 텍스트 리스트
        :type ground_truth: List[str]
        :return: 계산된 정밀도 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not (valid_texts(retrieved) and valid_texts(ground_truth)):
            return self._result(failure=text_input_failure(groups=(retrieved, ground_truth)))

        relevant_count = 0
        if self.mode == 'token':
            retrieved_terms = [self._analyzer.terms(doc) for doc in retrieved]
            reference_terms = [terms for doc in ground_truth if (terms := self._analyzer.terms(doc))]
            if not reference_terms or not any(retrieved_terms):
                return self._result(failure={"type": "insufficient_input",
                                             "message": "Token precision needs content terms on both sides."})
            for terms in retrieved_terms:
                if terms and any(len(terms & ref) / len(terms | ref) >= self.threshold for ref in reference_terms):
                    relevant_count += 1

        elif self.mode == 'embedding':
            retrieved_embs, reference_embs = embedding_groups(self.embedding_adapter, retrieved, ground_truth)
            retrieved_dirs = unit_embedding_rows(retrieved_embs)
            reference_dirs = unit_embedding_rows(reference_embs)
            if not retrieved_dirs.size or not reference_dirs.size:
                return embedding_failure('Precision', '0 to 1', metric_version=self.metric_version)
            for vector, direction in zip(retrieved_embs, retrieved_dirs):
                matches = cosine_at_least(vector, reference_embs, direction, reference_dirs, self.threshold)
                relevant_count += int(matches.any())

        precision = relevant_count / len(retrieved)
        return self._result(score=precision, scope={
            "documents_total": len(retrieved), "documents_evaluated": len(retrieved),
            "matched_documents": relevant_count, "unique_retrieved_texts": len(set(retrieved)),
        })


class RankingConsistencyKendallTau(BaseBuiltinMetric):
    """두 랭킹 리스트 간의 순위 일관성을 켄달 타우(Kendall's Tau) 계수로 계산합니다.

    두 리스트의 모든 순서쌍을 비교하여 순서가 일치하는 쌍과 불일치하는 쌍의 비율을 계산합니다.
    결과는 -1에서 1 사이의 값을 가지며, 1에 가까울수록 두 랭킹이 일치함을 의미합니다.
    """

    metric_version = "2"

    def evaluate(self, ranking1: List[int], ranking2: List[int]) -> Performance:
        """
        켄달 타우 점수를 계산합니다.

        :param ranking1: 첫 번째 랭킹 리스트 (예: [1, 2, 3, 4])
        :type ranking1: List[int]
        :param ranking2: 두 번째 랭킹 리스트 (예: [1, 3, 2, 4])
        :type ranking2: List[int]
        :return: 계산된 켄달 타우 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not all(
            isinstance(ranking, (list, tuple, np.ndarray))
            and (not isinstance(ranking, np.ndarray) or ranking.ndim == 1)
            and all(isinstance(rank, (int, np.integer)) and not isinstance(rank, bool) for rank in ranking)
            for ranking in (ranking1, ranking2)
        ) or len(ranking1) != len(ranking2):
            return Performance(unit='-1 to 1', metric="Kendall's Tau", _eval=False, metric_version=self.metric_version, failure={
                "type": "invalid_metric_input", "message": "Rankings must be equal-length sequences of integers."})
        if len(ranking1) < 2:
            return Performance(unit='-1 to 1', metric="Kendall's Tau", _eval=False, metric_version=self.metric_version, failure={
                "type": "insufficient_input", "message": "At least two paired ranks are required."})
        # Dense codes retain equality and order before NumPy inference can round
        # large mixed signed/unsigned integers or produce unsupported object arrays.
        def dense_ranks(ranking):
            integers = list(map(int, ranking))
            levels = {rank: i for i, rank in enumerate(sorted(set(integers)))}
            return [levels[rank] for rank in integers]

        tau, _ = kendalltau(dense_ranks(ranking1), dense_ranks(ranking2), variant="b")
        if not np.isfinite(tau):
            return Performance(unit='-1 to 1', metric="Kendall's Tau", _eval=False, metric_version=self.metric_version, failure={
                "type": "degenerate_samples", "message": "Both rankings require variation."})
        return Performance(score=tau, unit='-1 to 1', metric="Kendall's Tau", metric_version=self.metric_version,
                           direction="higher", scope={"paired_items": len(ranking1), "variant": "tau-b"})


class DiversityMetric(BaseBuiltinMetric):
    """검색된 문서들의 텍스트를 기반으로 다양성을 평가합니다.

    모든 문서 임베딩 쌍의 평균 코사인 유사도를 계산한 뒤, `1 - 평균 유사도`로 다양성 점수를 산출합니다.
    값이 1에 가까울수록 문서들이 서로 의미적으로 다르다는 것(다양성이 높음)을 의미합니다.
    """

    metric_version = "2"

    def evaluate(self, query: str = None, ret_docs: List[str] = None) -> Performance:
        """
        다양성 점수를 계산합니다.

        :param ret_docs: 검색된 문서 텍스트 리스트
        :type ret_docs: List[str]
        :return: 계산된 다양성 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not valid_texts(ret_docs, minimum=2):
            return Performance(unit='0 to 2', metric='Diversity', _eval=False,
                               metric_version=self.metric_version,
                               failure=text_input_failure(groups=(ret_docs,)))

        (doc_embeddings,) = embedding_groups(self.embedding_adapter, ret_docs, cosine=True)

        if len(doc_embeddings) < 2:
            return embedding_failure('Diversity', '0 to 2', metric_version=self.metric_version)

        return Performance(score=mean_cosine_distance(doc_embeddings), unit='0 to 2', metric='Diversity',
                           metric_version=self.metric_version)


class GeneralizedEmbeddingCoverageError(BaseBuiltinMetric):
    """GECE: 쿼리와 검색 결과의 임베딩 공간상 근접성을 평가합니다.

    쿼리 임베딩과 검색된 문서 임베딩들 간의 평균 유클리드 거리를 계산합니다.
    값이 작을수록 검색 결과가 쿼리와 가깝다는 의미(커버리지가 좋음)입니다.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """
        평균 유클리드 거리 (GECE 점수)를 계산합니다.

        :param query: 사용자 원본 쿼리 텍스트
        :type query: str
        :param ret_docs: 검색된 각 문서의 텍스트 리스트
        :type ret_docs: List[str]
        :return: 계산된 평균 거리(coverage_error)를 담은 Performance 객체
        :rtype: Performance
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return Performance(unit='distance', metric='GECE', _eval=False,
                               failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        query_embeddings, doc_embeddings = embedding_groups(
            self.embedding_adapter, [query], ret_docs
        )

        if query_embeddings.size == 0 or doc_embeddings.size == 0:  # guard before indexing
            return embedding_failure('GECE', 'distance')
        return _mean_embedding_distance(query_embeddings[0], doc_embeddings, 'GECE')


class EmbeddingCosineSimilarityEvaluation(BaseBuiltinMetric):
    """쿼리와 문서 텍스트 간의 코사인 유사도를 기반으로 일관성과 커버리지를 평가합니다.

    가장 높은 유사도(local)와 전체 평균 유사도(global)를 구해, 두 값을 평균내어 반환합니다.
    값이 1에 가까울수록 쿼리와 검색 결과가 임베딩 공간에서 잘 맞닿아 있음을 의미합니다.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """
        임베딩 기반 일관성 점수를 계산합니다.

        :param query: 쿼리의 텍스트
        :type query: str
        :param ret_docs: 검색된 각 문서의 텍스트 리스트
        :type ret_docs: List[str]
        :return: 계산된 일관성 점수를 담은 Performance 객체
        :rtype: Performance
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return Performance(unit='-1 to 1', metric='Embedding Cosine Similarity', _eval=False,
                               failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        query_embeddings, doc_embeddings = embedding_groups(
            self.embedding_adapter, [query], ret_docs, cosine=True
        )

        if query_embeddings.size == 0 or doc_embeddings.size == 0:  # guard before indexing
            return embedding_failure('Embedding Cosine Similarity', '-1 to 1')
        query_embedding = query_embeddings[0]

        sims = np.clip(doc_embeddings @ query_embedding, -1.0, 1.0)
        local_score = np.max(sims)
        global_score = np.mean(sims)
        final_score = (local_score + global_score) / 2
        return Performance(score=final_score, unit='-1 to 1', metric='Embedding Cosine Similarity')


class PairwiseCosineSimilarityVariance(BaseBuiltinMetric):
    """
    Evaluate the semantic diversity of retrieval chunks by measuring the variance of pairwise cosine similarities

    :param embedding_adapter: The embedding model to use
    :type embedding_adapter: BaseEmbeddingAdapter
    :ivar embedding_adapter: Stores the embedding model
    :vartype embedding_adapter: BaseEmbeddingAdapter
    """

    metric_version = "2"

    def evaluate(self, query: str = None, ret_docs: list[str] = None) -> Performance:
        """
        Compute the semantic diversity among retrieval chunks by computing the variance of pairwise cosine similarities between their embeddings.

        :param context: Retrieved chunks
        :type context: list[str]
        :returns: Variance score of pairwise cosine similarities indicating semantic spread
        :rtype: Performance
        """
        if not (valid_texts(ret_docs, minimum=2)):
            return Performance(unit='variance', metric='PCSV', _eval=False,
                               metric_version=self.metric_version,
                               failure=text_input_failure(groups=(ret_docs,)))
        (embeddings,) = embedding_groups(self.embedding_adapter, ret_docs, cosine=True)
        if len(embeddings) < 2:
            return embedding_failure('PCSV', 'variance', metric_version=self.metric_version)
        # Var(cosine) = Var(1 - cosine). Half squared chord lengths preserve
        # small differences that would round to zero in 1 - (u @ v).
        count = len(embeddings)
        variance = 0.0
        if count > 2:
            mean = mean_cosine_distance(embeddings)
            offsets = embeddings - embeddings[0]
            squared_norms = np.einsum("ij,ij->i", offsets, offsets)
            squared_deviation = 0.0
            for i, offset in enumerate(offsets[:-1]):
                # Expand ||x-y||² using centered vectors and one dot per pair.
                distances = 0.5 * (squared_norms[i] + squared_norms[i + 1:]) - offsets[i + 1:] @ offset
                squared_deviation += np.sum((distances - mean) ** 2)
            variance = 2 * squared_deviation / (count * (count - 1))
        return Performance(score=variance, unit="variance", metric="PCSV", metric_version=self.metric_version)
