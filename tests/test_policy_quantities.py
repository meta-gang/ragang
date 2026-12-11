from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest

from ragang.core.utils.cli import get_history
from ragang.evaluator import evaluator_provenance
from ragang.metrics.quantities import ExactQuantityCheck
from ragang.observations import ObservationEvaluator


@unittest.skipUnless(find_spec("pint"), "install ragang[units] to exercise policy quantities")
class PolicyQuantityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        profile = {"id": "api_support", "version": "1", "name": {"en": "API support", "ko": "API 안내"},
                   "criteria": [{"id": "duration", "stage": "generator", "critical": True,
                                 "label": {"en": "Gave the configured duration", "ko": "설정된 시간을 안내했나요?"}}]}
        (self.root / "evaluation_profiles.json").write_text(json.dumps({"profiles": [profile]}))

    def metric(self, expected):
        return ExactQuantityCheck(["observed.gen"], "api_support", "duration", expected=expected,
                                  rubric_version="source-v1", project_root=self.root)

    def test_public_policy_units_and_missing_answers_through_observe(self):
        metric = self.metric("30분")
        worker = ObservationEvaluator("duration_test", [metric], project_root=self.root)
        observations = {"converted": ("1,800초", 1), "decimal": ("0.5 시간", 1),
                        "wrong-unit": ("30초", 0), "other-dimension": ("30 MB", 0),
                        "range": ("30~60분", None), "negated": ("30분이 아닙니다", None),
                        "missing-unit": ("30", None), "multiple": ("30분 또는 90분", None)}
        for name, (answer, _) in observations.items():
            worker.record({"request_id": name, "query": "토큰 유효기간은?", "release": "units", "answer": answer})
        history = next(iter(get_history("duration_test", project_root=self.root).values()))
        for name, (_, expected_score) in observations.items():
            with self.subTest(name=name):
                item, = history[name]["snapshots"]["observed"][0]["performances"]
                self.assertEqual(item["_Performance__score"], expected_score)
                if expected_score is None:
                    self.assertEqual(item["_Performance__failure"]["type"], "insufficient_input")
                else:
                    self.assertIn("기준 30분", item["_Performance__evidence"][0]["reason"])
        self.assertNotEqual(evaluator_provenance(metric)["fingerprint"],
                            evaluator_provenance(self.metric("30초"))["fingerprint"])

    def test_exact_conversions_and_ambiguous_units(self):
        for expected, observed, score in [
            ("30초", "30,000 ms", 1), ("30초", "30분", 0), ("8 bit", "1 byte", 1),
            ("1 MiB", "1,048,576 B", 1), ("1 MiB", "1 MB", 0), ("1 MB", "1,000 kB", 1),
            ("0초", "0 B", 0), ("1 kB", "1 KB", None), ("1초", "1000,000초", None),
        ]:
            with self.subTest(expected=expected, observed=observed):
                self.assertEqual(self.metric(expected).evaluate(observed).score, score)
        with self.assertRaises(ValueError):
            self.metric("영업일 기준 한 달")
