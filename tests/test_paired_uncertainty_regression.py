from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch

import numpy as np

from ragang.cli_script.compare.main import _print_report
from ragang.comparison import _paired_uncertainty, compare_runs


class ReleaseComparisonTests(unittest.TestCase):
    def report(self, before, after):
        def states(scores):
            return {str(i): {"performances": [
                {"metric": "distance", "unit": "distance", "score": score, "did_eval": True}
            ]} for i, score in enumerate(scores)}
        return compare_runs(states(before), states(after))

    def test_small_nonzero_delta_and_interval_survive_serialization(self):
        for step in (1e-8, -1e-8):
            row = self.report([0.0] * 8, [step] * 8)["metrics"][0]
            self.assertEqual(row["delta"], step)
            self.assertEqual(row["paired"]["bootstrap"]["interval"], [step, step])
            self.assertIs(row["paired"]["bootstrap"]["excludes_zero"], True)

    def test_large_finite_means_and_unrepresentable_individual_differences(self):
        row = self.report([0.0] * 8, [1.1e308, 1.2e308] * 4)["metrics"][0]
        low, high = row["paired"]["bootstrap"]["interval"]
        self.assertLess(low, row["delta"])
        self.assertLess(row["delta"], high)

        report = self.report([-1e308, 1e308, 0, 0, 0], [1e308, -1e308, 0, 0, 0])
        self.assertEqual(report["metrics"][0]["paired"]["bootstrap"]["note"], "numeric_range_exceeded")
        with redirect_stdout(StringIO()) as output:
            _print_report(report, baseline_label="base", candidate_label="next")
        self.assertIn("수치 표현 범위", output.getvalue())
        self.assertNotIn("표본이 적어", output.getvalue())

    def test_seeded_small_batches_match_reference_resampling(self):
        values = np.asarray([4.0, -2.0, -1.0, 3.0, 0.0, 1.0, 2.0])
        indices = np.random.default_rng(0).integers(len(values), size=(2000, len(values)))
        expected = np.percentile(values[indices].mean(axis=1), [2.5, 97.5])
        with patch("ragang.comparison._BOOTSTRAP_BATCH_DRAWS", 29):
            result = _paired_uncertainty([0.0] * len(values), values.tolist())
        np.testing.assert_allclose(result["bootstrap"]["interval"], expected)
