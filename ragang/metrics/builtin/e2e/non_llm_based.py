
from ragang.metrics.builtin._validation import embedding_groups, pairwise_cosine_mean, valid_text, valid_texts
import numpy as np
from ragang.core.bases.datas.performance import Performance
from ragang.core.bases.abstracts.base_metric import BaseMetric
from ragang.adapters.llm_adapter import BaseLLMAdapter
from ragang.adapters.embedding_adapter import BaseEmbeddingAdapter


class BaseBuiltinMetric(BaseMetric):
    def __init__(self, param_src: list[str], llm_adapter: BaseLLMAdapter = None, embedding_adapter: BaseEmbeddingAdapter = None):
        super().__init__(param_src)
        self.llm_adapter = llm_adapter
        self.embedding_adapter = embedding_adapter


class AnswerQuerySimilarity(BaseBuiltinMetric):
    """
    Cosine similarity between the genrated anser and user

    :param embedding_adapter: The embedding model to use
    :type: BaseEmbeddingAdapter
    :ivar embedding_adapter: Stores the embedding model
    :vartype embedding_adapter: BaseEmbeddingAdapter
    """

    def evaluate(self, query: str = None, gen: str = None) -> Performance:
        """
        Compute cosine similarity between the embedded genrated anser and user query

        :param query: User query
        :type query: str
        :param gen: Genrateor's answer
        :type gen: str
        :returns: Cosine similarity between query_vec and ans_vec
        :rtype: Performance
        """
        if not (valid_text(query) and valid_text(gen)):
            return Performance(unit='-1 to 1', metric='AQS', _eval=False,
                               failure={"type": "invalid_metric_input", "message": "Metric requires non-empty text inputs of the declared types."})
        (embeddings,) = embedding_groups(self.embedding_adapter, [query, gen], cosine=True)
        if len(embeddings) < 2:  # embedding api failed
            return Performance(unit="-1 to 1", metric="AQS", _eval=False)
        query_vec, ans_vec = embeddings[0], embeddings[1]

        aqs_score = np.clip(query_vec @ ans_vec, -1.0, 1.0)

        return Performance(score=aqs_score, unit="-1 to 1", metric="AQS")


class e2eCosineConsistencyMetric(BaseBuiltinMetric):
    """
    End to end consistency metric via mean cosine-similarity.

    :param embedding_adapter: The embedding model to use
    :type embedding_adapter: BaseEmbeddingAdapter
    :ivar embedding_adapter: Stores the embedding model to use
    :vartype embedding_adapter: BaseEmbeddingAdapter
    """

    def evaluate(self, query: str = None, gens: list[str] = None) -> Performance:
        """
        Calculates the mean cosine similarity between each pair of generated answers.

        :param gens: list of generated answers
        :type gens: list[str]
        :returns: Performance object with the mean cosine similarity score
        :rtype: Performance
        """
        if not (valid_texts(gens, minimum=2)):
            return Performance(unit='-1 to 1', metric='E2E Consistency', _eval=False,
                               failure={"type": "invalid_metric_input", "message": "Metric requires non-empty text inputs of the declared types."})
        try:
            (gen_vectors,) = embedding_groups(self.embedding_adapter, gens, cosine=True)
            if len(gen_vectors) < 2:
                return Performance(unit="-1 to 1", metric="E2E Consistency", _eval=False)
            score = pairwise_cosine_mean(gen_vectors)
        except Exception as exc:
            return Performance(
                unit="-1 to 1",
                metric="E2E Consistency",
                _eval=False,
                failure={
                    "type": type(exc).__name__,
                    "message": "Consistency calculation failed.",
                },
            )

        return Performance(score=float(score), unit="-1 to 1", metric="E2E Consistency")


class e2eCovarianceConsistencyMetric(BaseBuiltinMetric):
    """
    End to end consistency metric via variance of cosine-similarity.

    :param embedding_adapter: The embedding model to use
    :type embedding_adapter: BaseEmbeddingAdapter
    :ivar embedding_adapter: Stores the embedding model to use
    :vartype embedding_adapter: BaseEmbeddingAdapter
    """

    def evaluate(self, query: str = None, gens: list[str] = None) -> Performance:
        """
        Calculates the variance of cosine similarities between the query and each generated answer.

        :param query: input query string
        :type query: str
        :param gens: list of generated answers
        :type gens: list[str]
        :returns: Performance object with the variance of cosine similarities
        :rtype: Performance
        """
        if not (valid_text(query) and valid_texts(gens, minimum=2)):
            return Performance(unit='variance', metric='E2E Query-Answer Consistency Variance', _eval=False,
                               failure={"type": "invalid_metric_input", "message": "Metric requires non-empty text inputs of the declared types."})
        try:
            query_vector, gen_vectors = embedding_groups(self.embedding_adapter, [query], gens, cosine=True)
            if not len(query_vector):
                return Performance(unit="variance", metric="E2E Query-Answer Consistency Variance", _eval=False)
            cos_sims = np.clip(gen_vectors @ query_vector[0], -1.0, 1.0)
            consistency_score = float(np.var(cos_sims))
        except Exception as exc:
            return Performance(
                unit="variance",
                metric="E2E Query-Answer Consistency Variance",
                _eval=False,
                failure={
                    "type": type(exc).__name__,
                    "message": "Consistency variance calculation failed.",
                },
            )

        return Performance(score=consistency_score, unit="variance", metric="E2E Query-Answer Consistency Variance")
