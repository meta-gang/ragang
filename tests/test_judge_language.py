import json
import unittest

from ragang import judge_language
from ragang.evaluator import evaluator_provenance
from ragang.metrics.builtin.e2e.llm_based import AnswerAbstentionMetric
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall
from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric


class Recorder:
    def __init__(self, text):
        self.text, self.prompts = text, []

    def request(self, prompt, query):
        self.prompts.append(prompt)
        return {"text": self.text}


class ScriptDetectionTests(unittest.TestCase):
    def test_detects_the_main_script(self):
        self.assertTrue(judge_language.in_language("문서에 근거가 없습니다 (3万).", "ko"))
        self.assertFalse(judge_language.in_language("文档中没有提到电池更换的具体费用。", "ko"))
        self.assertTrue(judge_language.in_language("文档中没有提到。", "zh"))
        self.assertTrue(judge_language.in_language("文書に記載がありません。", "ja"))
        self.assertFalse(judge_language.in_language("文書に記載がありません。", "zh"))
        self.assertTrue(judge_language.in_language("Нет данных", "ru"))
        self.assertTrue(judge_language.in_language("3,000", "ko"))
        self.assertEqual(judge_language.off_language(["한국어", "中文说明", "", None], "ko"), 1)
        with self.assertRaises(ValueError):
            judge_language.validate("xx")


class ReasonLanguageTests(unittest.TestCase):
    def test_grounding_asks_for_the_language_and_counts_drift(self):
        judge = Recorder(json.dumps([{"claim": "주차비는 2만 원", "grounded": False, "reason": "文档中未提及停车费。"}],
                                    ensure_ascii=False))
        metric = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=judge, reason_language="ko")
        result = metric.evaluate(["출장비 규정"], "주차비는 2만 원입니다.")
        self.assertEqual(result.score, 0)
        self.assertIn("Korean (한국어)", judge.prompts[0])
        self.assertIn("반드시 한국어", judge.prompts[0])
        self.assertEqual(result.scope["reason_language"], "ko")
        self.assertEqual(result.scope["texts_in_other_language"], 1)
        plain = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=judge)
        self.assertNotEqual(evaluator_provenance(metric)["fingerprint"], evaluator_provenance(plain)["fingerprint"])
        plain.evaluate(["출장비 규정"], "주차비는 2만 원입니다.")
        self.assertNotIn("Korean (한국어)", judge.prompts[1])

    def test_sufficiency_and_abstention_record_the_language(self):
        judge = Recorder('{"sufficient": true, "reason": "문서에 기한이 있습니다."}')
        result = ContextSufficiencyMetric([], llm_adapter=judge, reason_language="ko").evaluate("기한은?", ["7일"])
        self.assertEqual((result.score, result.scope["texts_in_other_language"]), (1, 0))
        judge = Recorder('{"abstained": false, "reason": "The answer gives a date."}')
        result = AnswerAbstentionMetric([], llm_adapter=judge, reason_language="ko").evaluate("기한은?", "7일입니다.")
        self.assertEqual((result.score, result.scope["texts_in_other_language"]), (0, 1))
        with self.assertRaises(ValueError):
            AnswerAbstentionMetric([], reason_language="klingon")


if __name__ == "__main__":
    unittest.main()
