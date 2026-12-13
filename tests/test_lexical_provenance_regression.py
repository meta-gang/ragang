from unittest import TestCase
from unittest.mock import patch

from ragang.evaluator import evaluator_provenance
from ragang.metrics.builtin.retriever.non_llm_based import (
    JaccardSimilarityMetric, PrecisionMetric, QueryTermCoverageMetric,
)
from ragang.metrics.builtin.text_analysis import TextAnalyzer


class LexicalConfigurationTests(TestCase):
    def test_effective_stopwords_separate_evaluators_without_disclosing_words(self):
        first = JaccardSimilarityMetric([], tokenizer="regex", stopwords=["legacy"])
        second = JaccardSimilarityMetric([], tokenizer="regex", stopwords=["2026"])
        same = JaccardSimilarityMetric([], tokenizer="regex", stopwords=False, extra_stopwords=["ＬＥＧＡＣＹ"])
        inputs = ("legacy plan 2026", ["legacy plan"])
        self.assertEqual((first.evaluate(*inputs).score, second.evaluate(*inputs).score), (50, 100))
        self.assertNotIn("legacy", first.lexical_analyzer)
        self.assertNotEqual(evaluator_provenance(first)["fingerprint"], evaluator_provenance(second)["fingerprint"])
        self.assertEqual(evaluator_provenance(first)["fingerprint"], evaluator_provenance(same)["fingerprint"])

    def test_kiwi_engine_and_model_versions_change_evaluator_identity(self):
        versions = {"kiwipiepy": "0.25.1", "kiwipiepy-model": "0.25.0"}
        with patch("ragang.metrics.builtin.text_analysis.kiwi_available", return_value=True), \
             patch("ragang.metrics.builtin.text_analysis.sudachi_available", return_value=False), \
             patch("ragang.metrics.builtin.text_analysis.icu_available", return_value=False), \
             patch("ragang.metrics.builtin.text_analysis.version", side_effect=versions.__getitem__):
            def fingerprint():
                return evaluator_provenance(JaccardSimilarityMetric([], tokenizer="kiwi"))["fingerprint"]
            original = fingerprint()
            versions["kiwipiepy-model"] = "0.26.0"
            model_update = fingerprint()
            versions["kiwipiepy"] = "0.26.0"
            self.assertEqual(len({original, model_update, fingerprint()}), 3)
            self.assertEqual(TextAnalyzer("auto").describe(), TextAnalyzer("kiwi").describe())

    def test_precision_requires_comparable_terms_and_keeps_all_retrieved_documents_in_denominator(self):
        precision = PrecisionMetric([], threshold=0, tokenizer="regex", extra_stopwords=["placeholder"])
        for retrieved, references in ((["refund"], ["the", "placeholder"]), (["the"], ["refund"])):
            result = precision.evaluate(retrieved, references)
            self.assertFalse(result.did_eval)
            self.assertIsNone(result.score)
            self.assertEqual(result.failure["type"], "insufficient_input")
        self.assertEqual(precision.evaluate(["the", "refund"], ["the", "refund"]).score, 0.5)
        self.assertEqual(PrecisionMetric([], tokenizer="regex").evaluate(["refund"], ["shipping"]).score, 0)
        # A known query term absent from every recorded document has measured zero coverage.
        self.assertEqual(QueryTermCoverageMetric([], tokenizer="regex").evaluate("refund", ["the"]).score, 0)
