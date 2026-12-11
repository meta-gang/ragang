"""Korean-aware lexical metrics, selective-generation signals and paired uncertainty."""

from __future__ import annotations

import json
import unittest
from unittest import mock

from ragang.comparison import compare_runs
from ragang.diagnostics import diagnose_state
from ragang.evaluator import attach_evaluator_context
from ragang.metrics.builtin import text_analysis
from ragang.metrics.builtin.e2e.llm_based import AnswerAbstentionMetric
from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric
from ragang.metrics.builtin.retriever.non_llm_based import (
    JaccardSimilarityMetric, KeywordMatchingMetric, PrecisionMetric, QueryTermCoverageMetric,
)
from ragang.metrics.builtin.text_analysis import TextAnalyzer, kiwi_available
from tests.fakes import ConstantLLMAdapter


class TextAnalyzerTests(unittest.TestCase):
    def test_regex_backend_strips_korean_particles_and_stopwords(self):
        analyzer = TextAnalyzer("regex")
        self.assertEqual(analyzer.tokens("환불은 학교에서 가능한가요?"), ["환불", "학교", "가능한가요"])
        # One-syllable particles are not cut from two-syllable nouns.
        self.assertEqual(analyzer.tokens("사과 나이"), ["사과", "나이"])
        self.assertEqual(analyzer.tokens("What is the REFUND window?"), ["refund", "window"])

    def test_whitespace_backend_is_the_legacy_split(self):
        analyzer = TextAnalyzer("whitespace")
        self.assertEqual(analyzer.tokens("환불은  The a"), ["환불은", "The", "a"])
        self.assertEqual(analyzer.describe(), "whitespace")

    def test_custom_and_extra_stopwords(self):
        self.assertEqual(TextAnalyzer("regex", stopwords=False).tokens("the refund"), ["the", "refund"])
        self.assertEqual(TextAnalyzer("regex", extra_stopwords=["Refund"]).tokens("the refund policy"),
                         ["policy"])
        self.assertIn("custom-stopwords", TextAnalyzer("regex", stopwords=["x"]).describe())
        with self.assertRaises(ValueError):
            TextAnalyzer("regex", stopwords="the")

    def test_unknown_backend_and_missing_kiwi_are_explicit(self):
        with self.assertRaises(ValueError):
            TextAnalyzer("spacy")
        with mock.patch.object(text_analysis, "kiwi_available", return_value=False):
            with self.assertRaises(ImportError):
                TextAnalyzer("kiwi")
            self.assertEqual(TextAnalyzer("auto").resolved_backend, "regex")

    @unittest.skipUnless(kiwi_available(), "kiwipiepy is optional")
    def test_kiwi_backend_keeps_content_morphemes(self):
        tokens = TextAnalyzer("kiwi").tokens("환불은 구매 후 14일 이내에 가능합니다. RAGANG의 값은?")
        self.assertIn("환불", tokens)
        self.assertIn("ragang", tokens)
        self.assertIn("14", tokens)
        self.assertNotIn("은", tokens)
        self.assertNotIn("에", tokens)


class LexicalMetricTests(unittest.TestCase):
    def test_particles_no_longer_hide_korean_matches(self):
        query, docs = "환불 기간은", ["환불은 14일 이내", "배송 기간"]
        legacy = JaccardSimilarityMetric([], tokenizer="whitespace").evaluate(query, docs)
        analyzed = JaccardSimilarityMetric([], tokenizer="regex").evaluate(query, docs)
        self.assertEqual(legacy.score, 0.0)
        self.assertGreater(analyzed.score, 0.0)
        self.assertEqual(analyzed.metric_version, "2")
        self.assertIsNone(legacy.metric_version)
        self.assertEqual(analyzed.scope["lexical_analyzer"], "regex/default-stopwords/v1")

    def test_stopword_only_input_is_not_evaluated_instead_of_zero(self):
        for metric in (KeywordMatchingMetric([], tokenizer="regex"),
                       JaccardSimilarityMetric([], tokenizer="regex"),
                       QueryTermCoverageMetric([], tokenizer="regex")):
            with self.subTest(metric=type(metric).__name__):
                result = metric.evaluate("what is the", ["refund policy"])
                self.assertFalse(result.did_eval)
                self.assertIsNone(result.score)
                self.assertEqual(result.failure["type"], "insufficient_input")
        documents_without_terms = KeywordMatchingMetric([], tokenizer="regex").evaluate("refund", ["the a", "?"])
        self.assertFalse(documents_without_terms.did_eval)

    def test_valid_zero_remains_evaluated(self):
        result = QueryTermCoverageMetric([], tokenizer="regex").evaluate("refund", ["shipping"])
        self.assertTrue(result.did_eval)
        self.assertEqual(result.score, 0.0)

    def test_query_term_coverage_counts_without_copying_terms(self):
        result = QueryTermCoverageMetric([], tokenizer="regex").evaluate(
            "환불 기간 배송", ["환불은 가능", "배송은 3일"])
        self.assertAlmostEqual(result.score, 200 / 3)
        self.assertEqual(result.scope["covered_terms"], 2)
        self.assertAlmostEqual(result.scope["best_single_document_coverage"], 100 / 3)
        self.assertNotIn("환불", json.dumps(result.scope, ensure_ascii=False))

    def test_tokenizer_is_part_of_evaluator_identity(self):
        regex = attach_evaluator_context(
            JaccardSimilarityMetric([], tokenizer="regex").evaluate("a refund", ["refund"]),
            JaccardSimilarityMetric([], tokenizer="regex"))
        legacy = attach_evaluator_context(
            JaccardSimilarityMetric([], tokenizer="whitespace").evaluate("a refund", ["refund"]),
            JaccardSimilarityMetric([], tokenizer="whitespace"))
        self.assertEqual(regex.evaluator["settings"]["lexical_analyzer"], "regex/default-stopwords/v1")
        self.assertNotEqual(regex.evaluator["fingerprint"], legacy.evaluator["fingerprint"])

    def test_precision_token_mode_uses_analyzer(self):
        analyzed = PrecisionMetric([], tokenizer="regex", threshold=0.5).evaluate(["환불은 가능"], ["환불 가능"])
        legacy = PrecisionMetric([], tokenizer="whitespace", threshold=0.5).evaluate(["환불은 가능"], ["환불 가능"])
        self.assertEqual((analyzed.score, legacy.score), (1.0, 0.0))
        self.assertEqual(analyzed.metric_version, "2")


class SelectiveGenerationTests(unittest.TestCase):
    def judge(self, payload):
        return ConstantLLMAdapter({"text": payload if isinstance(payload, str) else json.dumps(payload)})

    def test_context_sufficiency_scores_and_failures(self):
        metric = ContextSufficiencyMetric([], llm_adapter=self.judge({"sufficient": True, "reason": "has date"}))
        result = metric.evaluate("When?", ["It opened in 1999."])
        self.assertEqual((result.score, result.unit, result.metric_version), (1.0, "binary", "2"))
        self.assertEqual(result.scope["signal"], "context_sufficiency")
        self.assertTrue(result.evidence[0]["judge_assertion"])
        no = ContextSufficiencyMetric([], llm_adapter=self.judge('```json\n{"sufficient": false}\n```'))
        self.assertEqual(no.evaluate("When?", ["Unrelated."]).score, 0.0)
        for bad in ('{"sufficient": "yes"}', "Sufficient: yes", '[{"sufficient": true}]',
                    '{"sufficient": true, "reason": 3}'):
            with self.subTest(response=bad):
                failed = ContextSufficiencyMetric([], llm_adapter=self.judge(bad)).evaluate("q", ["d"])
                self.assertFalse(failed.did_eval)
                self.assertEqual(failed.failure["type"], "invalid_judge_output")
        adapter_error = ContextSufficiencyMetric([], llm_adapter=ConstantLLMAdapter({"error": "Timeout"}))
        self.assertEqual(adapter_error.evaluate("q", ["d"]).failure["type"], "judge_adapter_error")
        self.assertEqual(ContextSufficiencyMetric([]).evaluate("q", []).failure["type"], "insufficient_input")
        with self.assertRaises(ValueError):
            ContextSufficiencyMetric([], max_docs=0)

    def test_context_sufficiency_records_truncation(self):
        metric = ContextSufficiencyMetric([], llm_adapter=self.judge({"sufficient": True}), max_docs=1)
        result = metric.evaluate("q", ["a", "b"])
        self.assertEqual((result.scope["documents_evaluated"], result.scope["documents_truncated"]), (1, True))

    def test_answer_abstention(self):
        result = AnswerAbstentionMetric([], llm_adapter=self.judge({"abstained": True})).evaluate(
            "q", "I don't know.")
        self.assertEqual(result.score, 1.0)
        self.assertIsNone(result.direction)
        self.assertFalse(AnswerAbstentionMetric([], llm_adapter=self.judge("no")).evaluate("q", "a").did_eval)
        self.assertFalse(AnswerAbstentionMetric([]).evaluate("q", " ").did_eval)

    @staticmethod
    def state(sufficient, abstained):
        def perf(metric, score, signal):
            return {"metric": metric, "unit": "binary", "score": score, "did_eval": True,
                    "failure": None, "scope": {"signal": signal}}
        return {
            "gen": "answer",
            "snapshots": {"retriever": [{"data": {"ret_docs": ["d"]},
                                         "performances": [perf("Context Sufficiency", sufficient,
                                                               "context_sufficiency")]}]},
            "performances": [perf("Answer Abstention", abstained, "answer_abstention")],
        }

    def test_diagnosis_combines_sufficiency_and_abstention(self):
        codes = lambda state: {item["code"] for item in diagnose_state(state)["inferences"]}
        self.assertIn("answered_with_insufficient_context", codes(self.state(0.0, 0.0)))
        self.assertIn("abstained_despite_sufficient_context", codes(self.state(1.0, 1.0)))
        self.assertFalse(codes(self.state(1.0, 0.0)) & {
            "answered_with_insufficient_context", "abstained_despite_sufficient_context"})
        self.assertFalse(codes(self.state(0.0, 1.0)) & {
            "answered_with_insufficient_context", "abstained_despite_sufficient_context"})
        retried = self.state(0.0, 0.0)
        retried["snapshots"]["retriever"].append({
            "data": {"ret_docs": ["d2"]},
            "performances": [{"metric": "Context Sufficiency", "unit": "binary", "score": 1.0,
                              "did_eval": True, "failure": None, "scope": {"signal": "context_sufficiency"}}]})
        self.assertNotIn("answered_with_insufficient_context", codes(retried))


class PairedUncertaintyTests(unittest.TestCase):
    @staticmethod
    def run_states(scores):
        return {
            f"q{index}": {
                "query": f"question {index}",
                "performances": [{"metric": "AQS", "unit": "-1 to 1", "score": score, "did_eval": True,
                                  "failure": None}],
                "snapshots": {},
            }
            for index, score in enumerate(scores)
        }

    def metric(self, before, after):
        report = compare_runs(self.run_states(before), self.run_states(after))
        (metric,) = report["metrics"]
        return metric["paired"]

    def test_consistent_improvement_has_interval_excluding_zero(self):
        paired = self.metric([0.1, 0.2, 0.3, 0.4, 0.5, 0.6], [0.3, 0.35, 0.5, 0.55, 0.7, 0.8])
        self.assertEqual(paired["difference_counts"], {"candidate_higher": 6, "candidate_lower": 0, "equal": 0})
        low, high = paired["bootstrap"]["interval"]
        self.assertTrue(0 < low <= high)
        self.assertTrue(paired["bootstrap"]["excludes_zero"])

    def test_mixed_changes_include_zero_and_are_deterministic(self):
        before, after = [0.5] * 6, [0.7, 0.3, 0.6, 0.4, 0.5, 0.55]
        first, second = self.metric(before, after), self.metric(before, after)
        self.assertEqual(first["bootstrap"], second["bootstrap"])
        self.assertFalse(first["bootstrap"]["excludes_zero"])
        self.assertEqual(first["difference_counts"]["equal"], 1)

    def test_small_samples_report_no_interval(self):
        paired = self.metric([0.1, 0.2], [0.3, 0.4])
        self.assertIsNone(paired["bootstrap"]["interval"])
        self.assertEqual(paired["bootstrap"]["note"], "requires_at_least_5_paired_samples")


if __name__ == "__main__":
    unittest.main()
