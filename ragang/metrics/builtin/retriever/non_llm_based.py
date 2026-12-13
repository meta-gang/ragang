"""Retriever metrics that need no LLM judge.

The metrics compare the query with the retrieved documents through lexical terms, embeddings
or a gold set. Every metric takes plain text and returns a ``Performance``; metrics that need
vectors request them from their embedding adapter. Token-based metrics normalize text with
``TextAnalyzer``. Any other cleaning is up to the caller.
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

    metric_version = "3"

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

    def _scope(self, query, ret_docs):
        """Analyze the query and describe the analysis.

        Returns:
            The language decisions for these texts, the query terms and the scope of the result.
        """
        context = self._analyzer.context([query, *ret_docs])
        terms = self._analyzer.terms(query, context)
        return context, terms, {"lexical_analyzer": self.lexical_analyzer,
                                "lexical_segmenters": list(context.segmenters),
                                "query_terms": len(terms), "documents_total": len(ret_docs)}

    def _no_terms(self, scope):
        return self._result(scope=scope, failure={
            "type": "insufficient_input",
            "message": "No content terms remained after tokenization and stopword removal."})


class KeywordMatchingMetric(_LexicalMetric):
    """Share of document terms that also occur in the query.

    The share is computed per document over its content terms and averaged as a percentage.
    ``TextAnalyzer`` finds the content terms of each language and removes its function words.
    ``tokenizer="whitespace"`` keeps the version 1 calculation.
    """

    result_name = "Keyword Matching Metric"
    result_unit = "%"

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """Compute the keyword matching score.

        Args:
            query: User query.
            ret_docs: Texts of the retrieved documents.

        Returns:
            Mean share of matching terms as a percentage.
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return self._result(failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        context, query_terms, scope = self._scope(query, ret_docs)
        if not query_terms:
            return self._no_terms(scope)
        scores = []
        for doc in ret_docs:
            doc_tokens = self._analyzer.tokens(doc, context)
            if not doc_tokens:
                continue
            matched_tokens = sum(1 for token in doc_tokens if token in query_terms)
            scores.append(matched_tokens / len(doc_tokens))
        scope["documents_evaluated"] = len(scores)
        if not scores:
            return self._no_terms(scope)
        return self._result(float(np.mean(scores) * 100), scope=scope)


class JaccardSimilarityMetric(_LexicalMetric):
    """Mean Jaccard similarity between the query and each document.

    Both texts are treated as sets of content terms and compared with ``|Q∩D| / |Q∪D|``. The mean
    over all retrieved documents is returned as a percentage.
    """

    result_name = "Jaccard Similarity Metric"
    result_unit = "%"

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """Compute the Jaccard similarity.

        Args:
            query: User query.
            ret_docs: Texts of the retrieved documents.

        Returns:
            Mean similarity as a percentage.
        """
        if not (valid_text(query) and valid_texts(ret_docs)):
            return self._result(failure=text_input_failure(texts=(query,), groups=(ret_docs,)))

        context, query_terms, scope = self._scope(query, ret_docs)
        if not query_terms:
            return self._no_terms(scope)
        scores = []
        for doc in ret_docs:
            doc_terms = self._analyzer.terms(doc, context)
            if not doc_terms:
                continue
            scores.append(len(query_terms & doc_terms) / len(query_terms | doc_terms))
        scope["documents_evaluated"] = len(scores)
        if not scores:
            return self._no_terms(scope)
        return self._result(float(np.mean(scores) * 100), scope=scope)


class QueryTermCoverageMetric(_LexicalMetric):
    """Share of query terms found anywhere in the results (lexical recall).

    Returns ``|Q ∩ (D_1 ∪ ... ∪ D_k)| / |Q|`` as a percentage. This gold-free signal shows whether
    names, numbers and product terms that embedding search tends to miss occur in the results.
    Unlike keyword matching, which measures the density of query terms inside a document, it
    measures recall on the query side. Lexical coverage guarantees neither semantic relevance
    nor answerability. ``scope`` records the number of query terms, the number of covered terms
    and the best coverage by a single document, but never the terms themselves.
    """

    result_name = "Query Term Coverage"
    result_unit = "%"

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        if not (valid_text(query) and valid_texts(ret_docs)):
            return self._result(failure=text_input_failure(texts=(query,), groups=(ret_docs,)))
        context, query_terms, scope = self._scope(query, ret_docs)
        if not query_terms:
            return self._no_terms(scope)
        doc_terms = [self._analyzer.terms(doc, context) & query_terms for doc in ret_docs]
        covered = set().union(*doc_terms)
        scope.update({
            "covered_terms": len(covered),
            "best_single_document_coverage": 100 * max(len(terms) for terms in doc_terms) / len(query_terms),
        })
        return self._result(100 * len(covered) / len(query_terms), scope=scope)


class CosineSimilarityMetric(BaseBuiltinMetric):
    """Mean cosine similarity between the query and document embeddings.

    The value lies between -1 and 1, and a higher value means more similar directions.

    All embeddings must have the same dimension.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """Compute the mean cosine similarity.

        Args:
            query: User query.
            ret_docs: Texts of the retrieved documents.

        Returns:
            Mean cosine similarity.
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
    """Mean Euclidean distance between the query and document embeddings.

    This is the straight-line distance, so a lower value means closer vectors.

    All embeddings must have the same dimension.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """Compute the mean Euclidean distance.

        Args:
            query: User query.
            ret_docs: Texts of the retrieved documents.

        Returns:
            Mean Euclidean distance.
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
    """Mean Manhattan distance between the query and document embeddings.

    This is the sum of absolute differences per dimension, which can be useful for
    high-dimensional data. A lower value means closer vectors.

    All embeddings must have the same dimension.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """Compute the mean Manhattan distance.

        Args:
            query: User query.
            ret_docs: Texts of the retrieved documents.

        Returns:
            Mean Manhattan distance.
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
    """Share of retrieved documents unrelated to the query (cosine similarity <= 0).

    A lower rate means fewer unrelated documents in the results.

    All embeddings must have the same dimension.
    """

    metric_version = "2"

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """Compute the negative rejection rate (NRR).

        Args:
            query: User query.
            ret_docs: Texts of the retrieved documents.

        Returns:
            Share of unrelated documents as a percentage.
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
    """Share of retrieved documents that match a gold document.

    A document counts as relevant when its similarity to a gold document reaches the threshold.
    ``token`` mode compares with Jaccard similarity, ``embedding`` mode with cosine similarity.
    """

    result_name = "Precision"
    result_unit = "0 to 1"
    result_direction = None
    result_metric_version = None

    def __init__(self, param_src: list[str], mode: str = 'token', threshold: float = 0.5,
                 llm_adapter: BaseLLMAdapter = None,
                 embedding_adapter: BaseEmbeddingAdapter = None, tokenizer: str = 'auto',
                 stopwords=True, extra_stopwords=()):
        """Configure the comparison.

        Args:
            param_src: Parameter sources in the form ``module_id.key``.
            mode: ``token`` or ``embedding``.
            threshold: Similarity from which a document counts as relevant.
            llm_adapter: Accepted for a uniform signature. The calculation does not use it.
            embedding_adapter: Adapter for ``embedding`` mode.
            tokenizer: ``TextAnalyzer`` backend for ``token`` mode. ``whitespace`` keeps the version 1
                calculation.
            stopwords: Stopword setting of ``TextAnalyzer``.
            extra_stopwords: Words added to the active stopword list.

        Raises:
            ValueError: If the mode or the threshold is invalid, or ``embedding`` mode has no
                embedding adapter.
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
            self.metric_version = "1" if self._analyzer.resolved_backend == "whitespace" else "3"
            if self.metric_version == "3":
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
        """Compute the precision in the configured mode.

        Args:
            retrieved: Texts of the retrieved documents.
            ground_truth: Texts of the gold documents.

        Returns:
            The precision score.
        """
        if not (valid_texts(retrieved) and valid_texts(ground_truth)):
            return self._result(failure=text_input_failure(groups=(retrieved, ground_truth)))

        relevant_count = 0
        if self.mode == 'token':
            context = self._analyzer.context([*retrieved, *ground_truth])
            retrieved_terms = [self._analyzer.terms(doc, context) for doc in retrieved]
            reference_terms = [terms for doc in ground_truth if (terms := self._analyzer.terms(doc, context))]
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
    """Agreement between two rankings, measured with Kendall's tau.

    Every pair of positions is checked for the same order in both rankings. The value lies
    between -1 and 1, and 1 means that the rankings agree completely.
    """

    metric_version = "2"

    def evaluate(self, ranking1: List[int], ranking2: List[int]) -> Performance:
        """Compute Kendall's tau.

        Args:
            ranking1: First ranking, e.g. ``[1, 2, 3, 4]``.
            ranking2: Second ranking, e.g. ``[1, 3, 2, 4]``.

        Returns:
            Kendall's tau of the two rankings.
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
    """Semantic diversity of the retrieved documents.

    Computed as one minus the mean cosine similarity of all document pairs. A value closer to 1
    means that the documents differ more from each other.
    """

    metric_version = "2"

    def evaluate(self, query: str = None, ret_docs: List[str] = None) -> Performance:
        """Compute the diversity score.

        Args:
            query: Not used by the calculation.
            ret_docs: Texts of the retrieved documents.

        Returns:
            The diversity score.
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
    """GECE: closeness of the query and the results in embedding space.

    Computed as the mean Euclidean distance between the query and the document embeddings. A
    lower value means that the results lie closer to the query.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """Compute the mean Euclidean distance.

        Args:
            query: User query.
            ret_docs: Texts of the retrieved documents.

        Returns:
            Mean distance (coverage error).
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
    """Consistency and coverage based on cosine similarity.

    Returns the mean of the highest similarity (local) and the mean similarity (global). A value
    closer to 1 means that the query and the results lie close together in embedding space.
    """

    def evaluate(self, query: str, ret_docs: List[str]) -> Performance:
        """Compute the consistency score.

        Args:
            query: User query.
            ret_docs: Texts of the retrieved documents.

        Returns:
            Mean of the local and the global similarity.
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
    """Evaluate the semantic diversity of retrieval chunks by measuring the variance of pairwise cosine
    similarities.

    Args:
        embedding_adapter: The embedding model to use.
    """

    metric_version = "2"

    def evaluate(self, query: str = None, ret_docs: list[str] = None) -> Performance:
        """Compute the semantic diversity among retrieval chunks by computing the variance of pairwise cosine
        similarities between their embeddings.

        Args:
            query: Not used by the calculation.
            ret_docs: Retrieved chunks.

        Returns:
            Variance score of pairwise cosine similarities indicating semantic spread.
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
