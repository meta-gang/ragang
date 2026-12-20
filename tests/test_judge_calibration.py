import io
import hashlib
import json
import socket
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from ragang.calibration import LoopbackJudge, calibrate, main
from ragang.evaluator import evaluator_provenance
from ragang.judge_availability import JudgeUnavailable
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall
from tests.fakes import SequenceLLMAdapter


class JudgeCalibrationTests(unittest.TestCase):
    @staticmethod
    def row(request_id, group_id, **labels):
        return {"request_id": request_id, "group_id": group_id, "query": "환불 기한은?",
                "documents": ["30일 이내입니다."], "answerable": True, **labels}

    def test_grouping_measured_denominators_and_no_raw_text(self):
        def payload(value):
            return {"text": json.dumps(value, ensure_ascii=False)}
        def grounding(vote):
            return payload([{"claim": "claim", "grounded": vote}])
        rows = [
            self.row("a", "group1", answer="7일", abstained=False, answer_correct=False),
            self.row("b", "group1", answer="6일", abstained=False, answer_correct=False),
            self.row("c", "group2", answer="8일", abstained=False, answer_correct=False),
            self.row("d", "group3", answer="모릅니다.", abstained=True),
            self.row("e", "group4", answerable=False, documents=[]),
        ]
        adapter = SequenceLLMAdapter([
            payload({"sufficient": True}), payload({"abstained": False}), grounding(True),
            payload({"abstained": False}), grounding(False),  # same group, no extra context call
            payload({"sufficient": False}), payload({"abstained": True}), grounding(False),
            {"error": "offline"}, payload({"abstained": True}),
        ])
        result = calibrate(rows, adapter)
        wrong = result["outcomes"]["wrong_answer_grounding_accepted"]
        self.assertEqual((wrong["eligible"], wrong["measured"], wrong["events"]), (3, 3, 1))
        self.assertEqual(wrong["event_rate"], 1 / 3)
        self.assertEqual(wrong["group_macro_rate"], 1 / 4)
        rejected = result["outcomes"]["sufficient_context_rejected"]
        self.assertEqual((rejected["eligible"], rejected["unmeasured"], rejected["events"]), (3, 1, 1))
        self.assertIsNone(result["outcomes"]["insufficient_context_accepted"]["event_rate"])
        self.assertEqual(result["outcomes"]["observed_refusal_on_answerable"]["events"], 1)
        self.assertEqual(result["outcomes"]["answer_attempt_judged_refusal"]["events"], 1)
        self.assertEqual(result["labels"]["answer_correct"], 3)
        self.assertNotIn("환불", json.dumps(result, ensure_ascii=False))

    def test_failures_truncated_scopes_and_missing_labels_are_distinct(self):
        rows = [self.row("a", "a", documents=["문서"] * 11, answer="1일", answer_correct=True, abstained=False),
                self.row("b", "b", answerable=False)]
        responses = [{"text": '{"sufficient":false}'}, {"text": 'invalid'},
                     {"text": '[{"claim":"기한","grounded":false}]'}, {"text": '{"sufficient": true}'}]
        result = calibrate(rows, SequenceLLMAdapter(responses))["outcomes"]
        for name in ("sufficient_context_rejected", "correct_answer_grounding_rejected", "answer_attempt_judged_refusal"):
            self.assertEqual((result[name]["eligible"], result[name]["unmeasured"]), (1, 1))
            self.assertIsNone(result[name]["event_rate"])
        self.assertEqual(result["insufficient_context_accepted"]["events"], 1)
        self.assertEqual(result["observed_refusal_on_answerable"]["events"], 0)
        self.assertEqual(result["wrong_answer_grounding_accepted"]["eligible"], 0)

    def test_validates_panel_before_judging(self):
        good = self.row("one", "group")
        for rows in ([good, good], [good, {**good, "request_id": "two", "documents": ["different"]}],
                     [{**good, "answer_correct": False}], [{**good, "abstained": False}],
                     [{**good, "answer": "정보 부족", "abstained": True, "answer_correct": False}],
                     [{**good, "answerable": 1}], []):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                calibrate(rows, None)

    def test_policies_use_identical_measured_candidates_in_both_label_classes(self):
        rows = [self.row(str(i), str(i), answer="목요일", abstained=False, answer_correct=correct)
                for i, correct in enumerate((False, True, True))]
        responses = []
        for index, context in enumerate(('{"sufficient":false}', '{"sufficient":false}', 'invalid')):
            responses.append({"text": context})
            if index == 0:  # Identical question/answer pairs reuse one refusal judgment.
                responses.append({"text": '{"abstained":false}'})
            responses.append({"text": '[{"claim":"목요일","grounded":true}]'})
        report = calibrate(rows, SequenceLLMAdapter(responses))["paired_policies"]
        first = report["all_claims_grounded"]
        second = report["all_claims_grounded_and_context_sufficient"]
        self.assertEqual(first["wrong_answer_accepted"]["events"], 1)
        self.assertEqual(second["wrong_answer_accepted"]["events"], 0)
        self.assertEqual(first["correct_answer_rejected"]["events"], 0)
        self.assertEqual(second["correct_answer_rejected"]["events"], 1)
        for outcomes in report.values():
            self.assertEqual(outcomes["correct_answer_rejected"]["measured"], 1)
            self.assertEqual(outcomes["correct_answer_rejected"]["unmeasured"], 1)

    def test_cli_outputs_aggregates_only_and_rejects_nonlocal_destination(self):
        for url in ("https://external.invalid/v1", "http://localhost@external.invalid/v1", "file:///tmp/model"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                LoopbackJudge(url, "test")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "requests.jsonl"
            path.write_text(json.dumps(self.row("private-id", "private-group"), ensure_ascii=False), encoding="utf-8")
            output = io.StringIO()
            with patch.object(LoopbackJudge, "request", return_value={"text": '{"sufficient": true}'}), redirect_stdout(output):
                main([str(path), "--model", "fixture"])
            report = json.loads(output.getvalue())
            self.assertEqual(report["request_groups"], 1)
            self.assertEqual(report["outcomes"]["sufficient_context_rejected"]["event_rate"], 0)
            for value in ("private-id", "private-group", "환불"):
                self.assertNotIn(value, output.getvalue())

    def test_an_unusable_judge_stops_the_calibration_instead_of_reporting_nothing(self):
        rows = [self.row(str(i), str(i), answer="7일", abstained=False, answer_correct=False) for i in range(5)]
        server_error = {"error": "HTTPStatusError", "status_code": 500}
        cases = [([{"error": "ConnectionError"}], "judge_unreachable", 1),
                 ([{"error": "HTTPStatusError", "status_code": 404}], "judge_address_not_found", 1),
                 ([server_error] * 3, "judge_server_error", 3)]
        for responses, kind, calls in cases:
            with self.subTest(kind=kind):
                adapter = SequenceLLMAdapter(responses + [{"text": '{"sufficient": true}'}] * 20)
                with self.assertRaises(JudgeUnavailable) as caught:
                    calibrate(rows, adapter)
                used = len(responses) + 20 - len(list(adapter.responses))
                self.assertEqual((caught.exception.kind, used), (kind, calls))

    def test_a_single_server_error_is_reported_as_unmeasured(self):
        rows = [self.row(str(i), str(i)) for i in range(3)]
        adapter = SequenceLLMAdapter([{"error": "HTTPStatusError", "status_code": 500},
                                      {"text": '{"sufficient": true}'}, {"text": '{"sufficient": true}'}])
        report = calibrate(rows, adapter)
        self.assertEqual(report["unmeasured_judgments"], {"ContextSufficiencyMetric": {"judge_server_error": 1}})
        self.assertEqual(report["outcomes"]["sufficient_context_rejected"]["measured"], 2)

    def test_cli_exits_with_an_error_when_the_judge_cannot_be_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "requests.jsonl"
            path.write_text(json.dumps(self.row("a", "a")), encoding="utf-8")
            output = Path(tmp) / "report.json"
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            with self.assertRaises(SystemExit) as caught:
                main([str(path), "--model", "m", "--endpoint", f"http://127.0.0.1:{port}/v1", "--output", str(output)])
            self.assertIn("could not be reached", str(caught.exception.code))
            self.assertFalse(output.exists())
            with self.assertRaises(SystemExit) as caught:
                main([str(path), "--model", " "])
            self.assertIn("model name", str(caught.exception.code))
            stderr = io.StringIO()
            with patch.object(LoopbackJudge, "request", return_value={"text": "invalid"}), redirect_stdout(io.StringIO()), \
                    redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
                main([str(path), "--model", "fixture", "--output", str(output)])
            self.assertIn("No judgment was measured", str(caught.exception.code))
            self.assertIn("1 judgment(s) were unmeasured (invalid_judge_output)", stderr.getvalue())
            self.assertTrue(output.exists())

    def test_opt_in_case_ids_locate_judge_errors_without_copying_request_text(self):
        rows = [self.row("bad-outcome", "shared", answer="7일", abstained=False, answer_correct=False),
                self.row("refusal", "shared", answer="답변을 보류합니다.", abstained=True)]
        adapter = SequenceLLMAdapter([{"text": '{"sufficient":false}'}, {"text": '{"abstained":false}'},
                                      {"text": '[{"claim":"기한","grounded":true}]'}, {"text": 'invalid'}])
        report = calibrate(rows, adapter, include_case_ids=True)
        self.assertEqual(report["review_cases"], [
            {"group_id": "shared", "status": "mismatch", "outcome": "sufficient_context_rejected"},
            {"group_id": "shared", "request_id": "bad-outcome", "status": "mismatch",
             "outcome": "wrong_answer_grounding_accepted"},
            {"group_id": "shared", "request_id": "refusal", "status": "unmeasured",
             "outcome": "refusal_judged_answer_attempt"},
        ])
        self.assertNotIn("7일", json.dumps(report, ensure_ascii=False))

    def test_grounding_rubric_matches_public_trial_and_has_separate_provenance(self):
        adapter = Mock(spec=["request"])  # a text-only adapter; structured requests are tested separately
        adapter.request.return_value = {"text": '[{"claim":"기한","grounded":true}]'}
        original = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=adapter)
        pilot = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=adapter, grounding_rubric="ko-pilot-v1")
        self.assertEqual(original.evaluate(["문서"], "답").score, 1)
        original_prompt, original_input = adapter.request.call_args.args
        self.assertEqual(pilot.evaluate(["문서"], "답").score, 1)
        pilot_prompt, pilot_input = adapter.request.call_args.args
        self.assertEqual(original_input, pilot_input)
        self.assertNotEqual(original_prompt, pilot_prompt)
        self.assertEqual(hashlib.sha256(pilot_prompt.encode()).hexdigest(),
                         "b0d44ae64289afea3f2451d1211e4b370f345d65a84fefc0e77a59b2c8d3972b")
        # The pilot text is unchanged; the suffix records that adapters with request_json now get a schema.
        self.assertEqual(pilot.prompt_version, "ko-grounding-trial-1+schema")
        self.assertNotEqual(evaluator_provenance(original)["fingerprint"], evaluator_provenance(pilot)["fingerprint"])
        with self.assertRaises(ValueError):
            A2RYNFaithfulnessMetricSingleCall([], grounding_rubric="unknown")
