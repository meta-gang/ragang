import math
import unittest

import numpy as np

from ragang.evaluator import evaluator_provenance
from ragang.metrics.builtin.retriever.non_llm_based import (
    DiversityMetric, NegativeRejectionRateMetric, PairwiseCosineSimilarityVariance,
    PrecisionMetric, RankingConsistencyKendallTau,
)
from tests.fakes import MappingEmbeddingAdapter


class RetrievalGeometryTests(unittest.TestCase):
    def test_embedding_precision_has_inclusive_cutoff_without_rounding_up_near_misses(self):
        mapping = {
            "q": [1, 1, 0], "parallel": [3, 3, 0], "near": [1, 1, 1e-12],
            "half": [1, 0, 1], "minus_half": [-1, 0, 1],
        }
        embedding = MappingEmbeddingAdapter(mapping)
        for threshold, reference, expected in [
            (1, "q", 1), (1, "parallel", 1), (1, "near", 0),
            (0.5, "half", 1), (math.nextafter(0.5, 1), "half", 0),
            (-0.5, "minus_half", 1), (math.nextafter(-0.5, 1), "minus_half", 0),
        ]:
            with self.subTest(threshold=threshold, reference=reference):
                metric = PrecisionMetric([], mode="embedding", embedding_adapter=embedding, threshold=threshold)
                result = metric.evaluate(["q"], [reference])
                self.assertEqual(result.score, expected)
                self.assertEqual(result.metric_version, "2")
                self.assertEqual(evaluator_provenance(metric)["settings"]["metric_version"], "2")

    def test_zero_cutoff_distinguishes_orthogonal_and_subnormal_signed_cosines(self):
        tiny = np.nextafter(0., 1.)
        embedding = MappingEmbeddingAdapter({
            "q": [1, 2, 0], "orthogonal": [2, -1, 0], "east": [1, 0, 0],
            "slightly_negative": [-tiny, 1e308, 0], "slightly_positive": [tiny, 1e308, 0],
            "zero": [0, 0, 0],
        })
        precision = PrecisionMetric([], mode="embedding", embedding_adapter=embedding, threshold=0)
        rejection = NegativeRejectionRateMetric([], embedding_adapter=embedding)
        for query, doc, match, rejected in [
            ("q", "orthogonal", 1, 100),
            ("east", "slightly_negative", 0, 100),
            ("east", "slightly_positive", 1, 0),
        ]:
            with self.subTest(query=query, doc=doc):
                self.assertEqual(precision.evaluate([query], [doc]).score, match)
                self.assertEqual(rejection.evaluate(query, [doc]).score, rejected)
        for result in (precision.evaluate(["zero"], ["q"]), rejection.evaluate("q", ["zero"])):
            self.assertFalse(result.did_eval)
            self.assertEqual(result.failure["type"], "invalid_embedding_result")

    def test_precision_counts_retrieval_slots_and_exposes_duplicate_text(self):
        for metric in (PrecisionMetric([], tokenizer="regex"), PrecisionMetric(
                [], mode="embedding", embedding_adapter=MappingEmbeddingAdapter())):
            with self.subTest(mode=metric.mode):
                result = metric.evaluate(["query", "query", "answer"], ["query", "query"])
                self.assertEqual(result.scope["unique_retrieved_texts"], 2)
                self.assertEqual(result.scope["documents_total"], 3)
                self.assertEqual(result.score, result.scope["matched_documents"] / 3)

    def test_duplicate_and_near_duplicate_embeddings_retain_expected_spread(self):
        embedding = MappingEmbeddingAdapter({"doc": [1, 1], "x": [1, 0], "near": [1, 1e-9], "orthogonal": [-1, 1]})
        diversity = DiversityMetric([], embedding_adapter=embedding)
        variance = PairwiseCosineSimilarityVariance([], embedding_adapter=embedding)
        self.assertEqual(diversity.evaluate(None, ["doc"] * 3).score, 0)
        self.assertTrue(math.isclose(diversity.evaluate(None, ["x", "near"]).score, 0.5e-18, rel_tol=1e-14))
        self.assertEqual(variance.evaluate(None, ["doc", "orthogonal"]).score, 0)
        # Three pairs, with cosine distances of 0, delta, delta.
        expected = 2 * (0.5e-18) ** 2 / 9
        self.assertTrue(math.isclose(variance.evaluate(None, ["x", "x", "near"]).score, expected, rel_tol=1e-14))

    def test_tau_b_preserves_large_integer_order_and_real_ties(self):
        metric = RankingConsistencyKendallTau([])
        for ranks in ([-1, 2**63 + 1, 2**63 + 2], [10**40 + i for i in range(3)]):
            with self.subTest(ranks=ranks):
                self.assertEqual(metric.evaluate(ranks, [1, 2, 3]).score, 1)
                self.assertEqual(metric.evaluate(ranks, [3, 2, 1]).score, -1)
        ranks_with_ties = [10**40, 10**40, 10**40 + 1]
        result = metric.evaluate(ranks_with_ties, [1, 2, 3])
        self.assertAlmostEqual(result.score, 2 / math.sqrt(6))
        self.assertEqual(result.scope, {"paired_items": 3, "variant": "tau-b"})
        self.assertEqual(result.metric_version, "2")
        self.assertEqual(metric.evaluate([1, 1, 1], [1, 2, 3]).failure["type"], "degenerate_samples")
