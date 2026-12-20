import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from ragang.calibration import calibrate
from ragang.cli_script.entry import main as ragang_main
from ragang.judge_reliability import cohen_kappa, krippendorff_alpha, ppi_mean, repeat_agreement
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall
from ragang.metrics.builtin.generator.citation import CitationSupportMetric, split_cited_sentences
from tests.fakes import SequenceLLMAdapter

# Krippendorff (2011), "Computing Krippendorff's Alpha-Reliability", the 4 observers x 12 units example.
_KRIPPENDORFF_EXAMPLE = [
    [1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None],
    [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, None, 3],
    [None, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, None],
    [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, None],
]


def _text(value):
    return {"text": json.dumps(value, ensure_ascii=False)}


class AgreementStatisticsTests(unittest.TestCase):
    def test_cohen_kappa_matches_the_textbook_formula_and_skips_unmeasured(self):
        result = cohen_kappa([1, 1, 0, 0, 1, 0, 1, 1, None], [1, 0, 0, 0, 1, 1, 1, 1, 0])
        self.assertEqual(result["pairs"], 8)
        self.assertAlmostEqual(result["kappa"], 0.4666666666666667)  # scikit-learn cohen_kappa_score
        self.assertEqual(cohen_kappa([True, True], [True, True])["kappa"], None)
        self.assertEqual(cohen_kappa([None], [1])["pairs"], 0)
        with self.assertRaises(ValueError):
            cohen_kappa([1], [1, 0])
        with self.assertRaises(ValueError):
            cohen_kappa([float("nan")], [1])

    def test_krippendorff_alpha_reproduces_the_published_example(self):
        units = [list(unit) for unit in zip(*_KRIPPENDORFF_EXAMPLE)]
        nominal = krippendorff_alpha(units)
        self.assertAlmostEqual(nominal["alpha"], 0.743421052631579)
        self.assertAlmostEqual(krippendorff_alpha(units, "interval")["alpha"], 0.8491071428571428)
        self.assertEqual(nominal["units"], 11)  # the last unit has a single value and cannot be paired
        self.assertIsNone(krippendorff_alpha([[1, 1], [1, 1]])["alpha"])
        with self.assertRaises(ValueError):
            krippendorff_alpha([["a", "b"]], "interval")

    def test_repeat_agreement_counts_items_that_changed(self):
        result = repeat_agreement([[1, 1, 1], [0, 1, 0], [None, 1, None], [0, 0, None]])
        self.assertEqual((result["items"], result["compared_items"], result["items_with_disagreement"]), (4, 3, 1))
        self.assertAlmostEqual(result["disagreement_rate"], 1 / 3)


class PredictionPoweredMeanTests(unittest.TestCase):
    def test_untuned_estimate_is_the_judge_mean_corrected_by_its_labeled_error(self):
        result = ppi_mean([1, 1, 0, 1], [1, 0, 0, 0], [0, 0, 1, 0, 0, 1], tuned=False)
        # Judge mean on unlabeled 2/6, judge error on labeled (1/4 - 3/4) = -1/2.
        self.assertAlmostEqual(result["estimate"], 2 / 6 + 0.5)
        self.assertEqual(result["judge_weight"], 1.0)
        self.assertAlmostEqual(result["judge_bias_on_labeled"], -0.5)
        self.assertEqual((result["labeled"], result["unlabeled"]), (4, 6))

    def test_tuned_estimate_ignores_an_uninformative_judge(self):
        result = ppi_mean([1, 0, 1, 0], [1, 1, 1, 1], [1, 1, 1])
        self.assertEqual(result["judge_weight"], 0.0)
        self.assertAlmostEqual(result["estimate"], 0.5)
        self.assertEqual(result["interval"], result["human_only"]["interval"])

    def test_agrees_with_the_ppi_reference_implementation(self):
        # ppi-py ppi_mean_ci(alpha=0.05) gives 0.80090 in (0.74856, 0.85323) on these data, using population
        # standard deviations; this estimator uses sample variances and is slightly wider.
        import random
        rng = random.Random(2)
        y = [float(rng.random() < .8) for _ in range(200)]
        f = [v if rng.random() < .7 else 1 - v for v in y]
        unlabeled = [float(rng.random() < .6) for _ in range(2000)]
        result = ppi_mean(y, f, unlabeled)
        self.assertIsNone(result["warning"])
        self.assertIsNone(result["interval_clipped_to"])
        self.assertAlmostEqual(result["estimate"], 0.80090, places=4)
        self.assertAlmostEqual(result["interval"][0], 0.74856, places=3)
        self.assertAlmostEqual(result["interval"][1], 0.85323, places=3)
        self.assertLess(result["interval"][1] - result["interval"][0],
                        result["human_only"]["interval"][1] - result["human_only"]["interval"][0])

    def test_small_samples_stay_within_the_scale_and_warn(self):
        result = ppi_mean([1, 0, 1, 1], [1, 0, 1, 0], [1, 0, 0, 1, 1])
        self.assertEqual(result["interval_clipped_to"], [0.0, 1.0])
        for interval in (result["interval"], result["human_only"]["interval"]):
            self.assertGreaterEqual(interval[0], 0.0)
            self.assertLessEqual(interval[1], 1.0)
        self.assertIn("30", result["warning"])

    def test_rejects_unusable_samples(self):
        for args in (([1], [1], [1]), ([1, 0], [1], [1]), ([1, 0], [1, 0], []), ([1, True], [1, 0], [1]),
                     ([1, 0], [1, float("inf")], [1])):
            with self.subTest(args=args), self.assertRaises(ValueError):
                ppi_mean(*args)


class SeededJudge:
    """Answers sufficiency from the seed it was given, to imitate sampling."""

    def __init__(self):
        self.seed = 10
        self.seen = []

    def request(self, prompt, query):
        self.seen.append(self.seed)
        return _text({"sufficient": self.seed != 11})


class CalibrationRepeatTests(unittest.TestCase):
    @staticmethod
    def row(request_id, answerable=True):
        return {"request_id": request_id, "group_id": request_id, "query": "환불 기한은?",
                "documents": ["30일 이내입니다."], "answerable": answerable}

    def test_repeats_use_new_seeds_and_report_changes_without_changing_outcomes(self):
        judge = SeededJudge()
        judgments = []
        report = calibrate([self.row("a"), self.row("b", False)], judge, repeat=3, judgments=judgments)
        self.assertEqual(judge.seen, [10, 11, 12, 10, 11, 12])
        self.assertEqual(judge.seed, 10)
        repeatability = report["repeatability"]
        self.assertEqual(repeatability["repeats"], 3)
        self.assertEqual(repeatability["ContextSufficiencyMetric"]["items_with_disagreement"], 2)
        # Outcomes use the first answer only: both judged sufficient.
        self.assertEqual(report["outcomes"]["insufficient_context_accepted"]["events"], 1)
        self.assertEqual(report["outcomes"]["sufficient_context_rejected"]["events"], 0)
        self.assertEqual(len(judgments), 6)
        self.assertEqual(judgments[1], {"metric": "ContextSufficiencyMetric", "item": "a", "repeat": 2, "score": 0})

    def test_label_agreement_is_reported_without_repeats(self):
        adapter = SequenceLLMAdapter([_text({"sufficient": True}), _text({"sufficient": False}),
                                      _text({"sufficient": True})])
        report = calibrate([self.row("a"), self.row("b", False), self.row("c")], adapter)
        kappa = report["label_agreement"]["ContextSufficiencyMetric"]
        self.assertEqual(kappa["pairs"], 3)
        self.assertEqual(kappa["kappa"], 1.0)
        self.assertNotIn("repeatability", report)
        with self.assertRaises(ValueError):
            calibrate([self.row("a")], adapter, repeat=0)


class JudgeCommandTests(unittest.TestCase):
    def run_cli(self, *argv):
        output = io.StringIO()
        with redirect_stdout(output):
            with patch.object(sys, "argv", ["ragang", "judge", *argv]):
                ragang_main()
        return json.loads(output.getvalue())

    def write(self, folder, name, rows):
        path = Path(folder) / name
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return str(path)

    def test_agreement_compares_first_judgments_of_two_judges(self):
        with tempfile.TemporaryDirectory() as folder:
            a = self.write(folder, "a.jsonl", [
                {"model": "a", "metric": "M", "item": str(i), "repeat": 1, "score": v} for i, v in enumerate([1, 1, 0, 0])
            ] + [{"model": "a", "metric": "M", "item": "0", "repeat": 2, "score": 0}])
            b = self.write(folder, "b.jsonl", [
                {"model": "b", "metric": "M", "item": str(i), "repeat": 1, "score": v} for i, v in enumerate([1, 0, 0, None])
            ])
            report = self.run_cli("agreement", a, b)
        metric = report["metrics"]["M"]
        self.assertEqual((metric["items"], metric["items_judged_by_all"], metric["cohen"]["pairs"]), (4, 3, 3))
        self.assertAlmostEqual(metric["cohen"]["observed_agreement"], 2 / 3)
        self.assertEqual(report["judges"][1]["models"], ["b"])

    def test_correct_combines_scores_and_labels(self):
        with tempfile.TemporaryDirectory() as folder:
            scores = self.write(folder, "s.jsonl", [{"id": str(i), "score": v} for i, v in enumerate([1, 0, 0, 0, 0, 1, 0, 0, 1, 0])])
            labels = self.write(folder, "l.jsonl", [{"id": str(i), "label": v} for i, v in enumerate([1, 1, 0, 1])])
            report = self.run_cli("correct", "--scores", scores, "--labels", labels)
            self.assertEqual((report["labeled"], report["unlabeled"]), (4, 6))
            missing = self.write(folder, "m.jsonl", [{"id": "zzz", "label": 1}, {"id": "0", "label": 1}])
            with self.assertRaises(SystemExit) as raised:
                self.run_cli("correct", "--scores", scores, "--labels", missing)
            self.assertIn("no judge score", str(raised.exception))


class CitationSupportTests(unittest.TestCase):
    docs = ["환불은 구매 후 7일 이내에 신청할 수 있습니다.", "반품 배송비는 구매자가 부담합니다."]

    def test_splits_sentences_and_attaches_trailing_markers(self):
        sentences = split_cited_sentences("7일 이내에 신청하세요.[1] 배송비는 구매자 부담입니다 [2, 3].\n[1]\n추가 안내는 없습니다.")
        self.assertEqual([s["citations"] for s in sentences], [[1], [2, 3, 1], []])
        self.assertEqual(sentences[1]["sentence"], "배송비는 구매자 부담입니다 .")

    def test_precision_and_recall_follow_trec_support_weights(self):
        answer = "7일 이내에 신청하세요 [1]. 배송비는 판매자가 냅니다 [2]. 영업일 기준입니다 [1]. 감사합니다. 문의는 고객센터로 [9]."
        verdicts = _text({"1": "full", "2": "none", "3": "partial"})
        precision = CitationSupportMetric([], llm_adapter=SequenceLLMAdapter([verdicts])).evaluate(answer, self.docs)
        recall = CitationSupportMetric([], measure="recall", llm_adapter=SequenceLLMAdapter([verdicts])).evaluate(answer, self.docs)
        self.assertAlmostEqual(precision.score, 1.5 / 4)
        self.assertAlmostEqual(recall.score, 1.5 / 5)
        self.assertEqual(precision.scope["citations_out_of_range"], 1)
        self.assertEqual([e["support"] for e in recall.evidence], ["full", "none", "partial", "none", "none"])
        self.assertFalse(recall.evidence[4]["judge_assertion"])
        self.assertEqual(precision.metric_version, "1")

    def test_answers_without_citations_or_bad_judgments_are_not_scored(self):
        metric = CitationSupportMetric([], llm_adapter=SequenceLLMAdapter([_text({"1": "maybe"})]))
        uncited = metric.evaluate("7일 이내에 신청하세요.", self.docs)
        self.assertFalse(uncited.did_eval)
        self.assertEqual(uncited.failure["type"], "insufficient_input")
        malformed = metric.evaluate("7일 이내에 신청하세요 [1].", self.docs)
        self.assertFalse(malformed.did_eval)
        self.assertEqual(malformed.failure["type"], "invalid_judge_output")
        offline = CitationSupportMetric([], llm_adapter=SequenceLLMAdapter([{"error": "offline"}]))
        self.assertFalse(offline.evaluate("신청하세요 [1].", self.docs).did_eval)
        self.assertFalse(metric.evaluate("", self.docs).did_eval)
        with self.assertRaises(ValueError):
            CitationSupportMetric([], measure="f1", llm_adapter=None)

    def test_only_out_of_range_citations_score_zero_without_a_judge(self):
        metric = CitationSupportMetric([], llm_adapter=SequenceLLMAdapter([]))
        result = metric.evaluate("신청하세요 [5].", self.docs)
        self.assertEqual(result.score, 0.0)


class StructuredGroundingTests(unittest.TestCase):
    """Judges answered fabricated answers with [] and left them unmeasured (2026-12-20 qwen2.5 7B trial)."""

    class Judge:
        def __init__(self, text):
            self.text, self.schemas = text, []

        def request(self, prompt, query):
            raise AssertionError("structured request expected")

        def request_json(self, prompt, query, schema):
            self.schemas.append(schema)
            return {"text": self.text}

    def test_structured_adapters_are_asked_for_at_least_one_verdict(self):
        judge = self.Judge('[{"claim":"주차비는 2만 원","grounded":false}]')
        result = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=judge).evaluate(["출장비 규정"], "주차비는 2만 원입니다.")
        self.assertEqual(result.score, 0)
        self.assertEqual(result.metric_version, "3")
        self.assertEqual(judge.schemas[0]["minItems"], 1)
        self.assertEqual(judge.schemas[0]["items"]["properties"]["source_document_indices"]["items"]["maximum"], 0)

    def test_an_empty_verdict_list_is_still_unmeasured(self):
        result = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=self.Judge("[]")).evaluate(["문서"], "답변")
        self.assertFalse(result.did_eval)
        self.assertEqual(result.failure["type"], "invalid_judge_output")
        self.assertEqual(result.metric_version, "3")


if __name__ == "__main__":
    unittest.main()
