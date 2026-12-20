"""A request whose judge is unavailable is left out, and a later run evaluates it."""

import asyncio
import contextlib
import io
import json
from argparse import Namespace
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import patch

import httpx
import requests

from ragang.adapters.llm_adapter import OpenAIAdapter
from ragang.cli_script import observe
from ragang.core.bases.datas.performance import Performance
from ragang.core.network.runner import Runner
from ragang.core.utils.cli import get_history
from ragang.judge_availability import JudgeProblem, JudgeRequestError, JudgeUnavailable, classify_problem, watch_judge
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall
from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.observations import ObservationEvaluator
from ragang.toolkits import judges
from ragang.toolkits.replay import evaluate_run
from ragang.toolkits.selection import Selection, SelectionStore

REQUEST = httpx.Request("POST", "http://127.0.0.1/v1")


def event(number):
    return {"request_id": f"r{number}", "release": "v1", "query": f"환불 기간 {number}", "answer": "14일입니다.",
            "documents": ["환불 기간은 14일입니다."], "reference": "14일"}


async def dispatched(runner, message):
    """Dispatch a dashboard message and wait for the work that it started."""
    await runner.dispatch(message, object())
    await asyncio.gather(*runner._background_tasks)


class Judge:
    """Answers, or fails the way the next item of ``problems`` says."""

    def __init__(self, *problems):
        # Private, because public attributes belong to the evaluator configuration.
        self._problems = list(problems)
        self._calls = 0

    @property
    def calls(self):
        return self._calls

    def request(self, prompt, query):
        self._calls += 1
        problem = self._problems.pop(0) if self._problems else None
        if isinstance(problem, Exception):
            raise problem
        return problem or {"text": json.dumps({"sufficient": True})}


def closed_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class ClassificationTests(unittest.TestCase):
    def test_outages_are_separated_from_bad_answers(self):
        status = lambda code: httpx.HTTPStatusError("x", request=REQUEST, response=httpx.Response(code, request=REQUEST))
        cases = [
            (httpx.ConnectError("x"), "judge_unreachable"), (httpx.ConnectTimeout("x"), "judge_unreachable"),
            (httpx.ReadTimeout("x"), "judge_timeout"), (requests.exceptions.ConnectionError(), "judge_unreachable"),
            (requests.exceptions.ReadTimeout(), "judge_timeout"), (ConnectionRefusedError(), "judge_unreachable"),
            (status(401), "judge_credentials_rejected"), (status(403), "judge_credentials_rejected"),
            (status(404), "judge_address_not_found"), (status(429), "judge_rate_limited"), (status(503), "judge_unreachable"),
            (status(400), None), (status(500), "judge_server_error"), (ValueError("x"), None), (RuntimeError("unavailable"), None),
            (judges.JudgeCredentialsMissing("openai"), "judge_credentials_missing"),
            (JudgeRequestError(JudgeProblem("judge_unreachable")), "judge_unreachable"),
            (JudgeRequestError(JudgeProblem("judge_request_rejected", 400)), None),
            ({"error": "ConnectionError"}, "judge_unreachable"), ({"error": "HTTPStatusError", "status_code": 401}, "judge_credentials_rejected"),
            ({"error": "HTTPStatusError", "status_code": 500}, "judge_server_error"), ({"error": "incomplete_completion"}, None),
            ({"text": ""}, None), (None, None),
        ]
        for problem, expected in cases:
            with self.subTest(problem=repr(problem)):
                found = classify_problem(problem)
                self.assertEqual(found.kind if found and found.outage else None, expected)
        try:
            try:
                raise httpx.ConnectError("x")
            except httpx.ConnectError as exc:
                raise RuntimeError("wrapped by a library") from exc
        except RuntimeError as wrapped:
            self.assertEqual(classify_problem(wrapped).kind, "judge_unreachable")

    def test_nothing_is_collected_outside_the_block(self):
        judge = Judge(httpx.ConnectError("x"), httpx.ConnectError("x"))
        metric = ContextSufficiencyMetric([], llm_adapter=judge)
        with watch_judge() as outages:
            self.assertFalse(metric.evaluate("질문", ["문서"]).did_eval)
        metric.evaluate("질문", ["문서"])
        self.assertEqual([problem.kind for problem in outages], ["judge_unreachable"])

    def test_failure_types_do_not_depend_on_the_http_library(self):
        for problem in (httpx.ConnectError("x"), {"error": "ConnectionError"}, requests.exceptions.ConnectionError()):
            result = A2RYNFaithfulnessMetricSingleCall([], llm_adapter=Judge(problem)).evaluate(["문서"], "답변")
            self.assertEqual(result.failure["type"], "judge_unreachable")


class ProjectCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def worker(self, judge, **options):
        return ObservationEvaluator("support", [
            JaccardSimilarityMetric(["observed.query", "observed.ret_docs"], tokenizer="regex"),
            ContextSufficiencyMetric(["observed.query", "observed.ret_docs"], llm_adapter=judge)],
            project_root=self.root, **options)

    def saved(self):
        return {qid for states in get_history("support", project_root=self.root).values() for qid in states}


class ObservationTests(ProjectCase):
    def test_request_is_saved_only_once_the_judge_works(self):
        for storage in ("sqlite", "json"):
            with self.subTest(storage):
                judge = Judge(httpx.ConnectError("x"), {"error": "HTTPStatusError", "status_code": 401})
                self.root = Path(tempfile.mkdtemp(dir=self.root))
                worker = self.worker(judge, storage=storage)
                for kind in ("judge_unreachable", "judge_credentials_rejected"):
                    with self.assertRaises(JudgeUnavailable) as caught:
                        worker.record(event(1))
                    self.assertEqual(caught.exception.kind, kind)
                    self.assertEqual(self.saved(), set())
                self.assertTrue(worker.record(event(1)))
                self.assertFalse(worker.record(event(1)))
                self.assertEqual(self.saved(), {"r1"})

    def test_malformed_judge_output_is_still_recorded_with_its_reason(self):
        self.assertTrue(self.worker(Judge({"text": "nonsense"})).record(event(1)))
        state = next(iter(get_history("support", project_root=self.root).values()))["r1"]
        failures = [p["_Performance__failure"] for p in state["snapshots"]["observed"][0]["performances"]]
        self.assertEqual([failure and failure["type"] for failure in failures], [None, "invalid_judge_output"])

    def test_a_lookup_never_evaluates(self):
        judge = Judge()
        worker = self.worker(judge)
        worker.record(event(1))
        self.assertFalse(worker.record(event(1), evaluate=False))
        with self.assertRaises(JudgeUnavailable):
            worker.record(event(2), evaluate=False)
        self.assertEqual(judge.calls, 1)


class ObserveCommandTests(ProjectCase):
    def run_observe(self, judge, count, follow=False, events=None):
        path = self.root / "events.jsonl"
        events = events if events is not None else [event(n) for n in range(count)]
        path.write_text("".join(json.dumps(item) + "\n" for item in events), encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        lines = observe._lines(path, False)
        metrics = [ContextSufficiencyMetric(["observed.query", "observed.ret_docs"], llm_adapter=judge)]
        code = 0
        with contextlib.chdir(self.root), patch.object(observe, "_load_metrics", return_value=metrics), \
                patch.object(observe, "_lines", return_value=lines), patch.object(observe.time, "sleep") as sleep, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                observe.run(Namespace(flow_id="support", metrics=None, input=str(path), follow=follow, storage="auto"))
            except SystemExit as exc:
                code = exc.code
        return out.getvalue(), err.getvalue(), code, [call.args[0] for call in sleep.call_args_list]

    def test_batch_stops_asking_a_dead_judge_and_the_next_run_continues(self):
        judge = Judge(None, *[httpx.ConnectError("x")] * 50)
        out, err, code, _ = self.run_observe(judge, 10)
        self.assertIn("1 saved, 0 already recorded, 0 rejected, 9 skipped.", out)
        self.assertIn("run the same command again", out)
        self.assertEqual((code, judge.calls), (1, 4))
        self.assertEqual(err.count("skipped, not saved"), 3)
        out, _, code, _ = self.run_observe(Judge(), 10)
        self.assertIn("9 saved, 1 already recorded, 0 rejected.", out)
        self.assertEqual((code, len(self.saved())), (0, 10))

    def test_follow_waits_with_growing_delays_and_then_saves_in_order(self):
        judge = Judge(*[httpx.ConnectError("x")] * 7)
        out, err, code, delays = self.run_observe(judge, 2, follow=True)
        self.assertEqual(delays, [2, 4, 8, 16, 32, 60, 60])
        self.assertIn("Line 1 is waiting", err)
        self.assertIn("The judge is available again", err)
        self.assertIn("2 saved", out)
        self.assertEqual(code, 0)

    def test_follow_does_not_wait_forever_for_a_request_that_times_out(self):
        out, err, code, _ = self.run_observe(Judge(*[httpx.ReadTimeout("x")] * 3), 2, follow=True)
        self.assertIn("1 saved, 0 already recorded, 0 rejected, 1 skipped.", out)
        self.assertEqual(self.saved(), {"r1"})

    def test_follow_does_not_wait_forever_for_a_request_that_fails_on_the_server(self):
        server_error = JudgeRequestError(JudgeProblem("judge_server_error", 500))
        out, err, code, _ = self.run_observe(Judge(*[server_error] * 3), 2, follow=True)
        self.assertIn("1 saved, 0 already recorded, 0 rejected, 1 skipped.", out)
        self.assertEqual(self.saved(), {"r1"})

    def test_server_errors_are_not_saved_and_the_next_run_evaluates_them(self):
        server_error = JudgeRequestError(JudgeProblem("judge_server_error", 500))
        judge = Judge(*[server_error] * 50)
        out, err, code, _ = self.run_observe(judge, 6)
        self.assertIn("0 saved, 0 already recorded, 0 rejected, 6 skipped.", out)
        self.assertIn("server's log", out)
        self.assertEqual((code, judge.calls, self.saved()), (1, 3, set()))
        out, _, code, _ = self.run_observe(Judge(), 6)
        self.assertIn("6 saved, 0 already recorded, 0 rejected.", out)
        self.assertEqual((code, len(self.saved())), (0, 6))

    def test_a_metric_that_never_measures_is_reported_and_fails_the_command(self):
        nonsense = {"text": "nonsense"}
        out, err, code, _ = self.run_observe(Judge(*[nonsense] * 3), 3)
        self.assertIn("3 saved, 0 already recorded, 0 rejected.", out)
        self.assertIn("Context Sufficiency: 0 scored, 3 failed (invalid_judge_output 3), 0 not evaluated", out)
        self.assertIn("No score at all for: Context Sufficiency.", out)
        self.assertIn("ragang history list -F support", out)
        self.assertEqual(err.count("could not be measured (invalid_judge_output"), 1)
        self.assertEqual((code, len(self.saved())), (1, 3))
        # The failures stay saved: a second run only finds them and reports nothing new.
        out, _, code, _ = self.run_observe(Judge(), 3)
        self.assertIn("0 saved, 3 already recorded, 0 rejected.", out)
        self.assertNotIn("Measurement failed", out)
        self.assertEqual(code, 0)

    def test_partial_measurement_failures_are_listed_without_failing_the_command(self):
        out, err, code, _ = self.run_observe(Judge(None, {"text": "nonsense"}, None), 3)
        self.assertIn("Context Sufficiency: 2 scored, 1 failed (invalid_judge_output 1), 0 not evaluated", out)
        self.assertNotIn("No score at all", out)
        self.assertIn("Line 2: Context Sufficiency could not be measured", err)
        self.assertEqual(code, 0)

    def test_missing_inputs_are_not_reported_as_measurement_failures(self):
        events = [event(0), {k: v for k, v in event(1).items() if k != "documents"}]
        judge = Judge()
        out, err, code, _ = self.run_observe(judge, 2, events=events)
        self.assertIn("2 saved", out)
        self.assertNotIn("Measurement failed", out)
        self.assertNotIn("could not be measured", err)
        self.assertEqual((code, judge.calls), (0, 1))


class RescoreTests(ProjectCase):
    def setUp(self):
        super().setUp()
        # These tests cover replay bookkeeping, which must not depend on the optional Ragas package.
        installed = patch("ragang.toolkits.replay.dependencies_installed", return_value=True)
        installed.start()
        self.addCleanup(installed.stop)
        worker = ObservationEvaluator("support", [JaccardSimilarityMetric(["observed.query", "observed.ret_docs"])],
                                      project_root=self.root)
        for number in range(3):
            worker.record(event(number))
        self.key, = get_history("support", project_root=self.root)

    def runs(self):
        return get_history("support", project_root=self.root)

    def test_dashboard_creates_no_run_without_a_judge(self):
        local = {"metrics": ["ragas.context_recall"], "model": "m", "endpoint": f"http://127.0.0.1:{closed_port()}/v1"}
        cloud = {"metrics": ["ragas.context_recall"], "model": "m", "provider": "openai"}
        replies = []

        class Handler:
            subscribers = {}

            async def send(self, ws, topic, payload):
                replies.append((topic, payload))

            async def broadcast(self, topic, payload):
                pass

        runner = Runner(Handler(), None, "support", history_root=self.root)
        for selection, code in ((local, "judge_unreachable"), (cloud, "judge_credentials_missing")):
            SelectionStore(self.root, "support").save(Selection.parse(selection))
            with patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
                asyncio.run(dispatched(runner, {"topic": "evaluate-saved-run", "history_key": self.key,
                                                "selection": selection}))
            topic, payload = replies[-1]
            self.assertEqual((topic, payload["ok"], payload["code"]), ("evaluator-replay", False, code))
            self.assertEqual(list(self.runs()), [self.key])

    def test_a_slow_judge_check_does_not_hold_the_other_messages(self):
        replies = []
        release = threading.Event()

        class Handler:
            subscribers = {}

            async def send(self, ws, topic, payload):
                replies.append(topic)

            async def broadcast(self, topic, payload):
                pass

        def slow_probe(selection):
            release.wait(10)
            return {"seconds": 0, "structured_output": "json_schema", "model_listed": None}

        async def scenario():
            runner = Runner(Handler(), None, "support", history_root=self.root)
            selection = {"metrics": [], "model": "m"}
            await runner.dispatch({"topic": "check-judge", "selection": selection}, object())
            await runner.dispatch({"topic": "get-evaluator-selection"}, object())
            await runner.dispatch({"topic": "delete-run", "history_key": "missing"}, object())
            answered_first = list(replies)
            release.set()
            await asyncio.gather(*runner._background_tasks)
            return answered_first

        with patch("ragang.core.network.runner.probe_judge", slow_probe):
            answered_first = asyncio.run(scenario())
        self.assertEqual(answered_first, ["evaluator-selection", "run-deleted"])
        self.assertEqual(replies[-1], "judge-check")

    def test_interrupted_rescore_continues_in_the_same_run(self):
        selection = Selection.parse({"metrics": ["ragas.exact_match"]})
        original = ObservationEvaluator.record
        calls = []

        def fail_second(worker, item, **options):
            calls.append(item)
            if len(calls) == 2:
                raise JudgeUnavailable("judge_unreachable")
            return original(worker, item, **options)

        # The optional Ragas package is not needed for this test.
        measured = patch("ragang.observations.evaluate_selected",
                         side_effect=lambda rules, row: [Performance(1, "ratio", "Ragas · Exact Match")])
        measured.start()
        self.addCleanup(measured.stop)
        with patch.object(ObservationEvaluator, "record", fail_second):
            first = evaluate_run(self.root, "support", self.key, selection)
        self.assertEqual((first["saved"], first["skipped"], first["code"]), (2, 1, "judge_unreachable"))
        second = evaluate_run(self.root, "support", self.key, selection)
        self.assertEqual((second["run_id"], second["saved"]), (first["run_id"], 1))
        self.assertNotIn("code", second)
        self.assertEqual(len(self.runs()), 2)


class AdapterTests(unittest.TestCase):
    def test_cloud_adapter_reports_a_rejected_key(self):
        response = requests.Response()
        response.status_code = 401
        with patch("requests.post", return_value=response), watch_judge() as outages:
            ContextSufficiencyMetric([], llm_adapter=OpenAIAdapter("m", "synthetic")).evaluate("질문", ["문서"])
        self.assertEqual([problem.kind for problem in outages], ["judge_credentials_rejected"])


if __name__ == "__main__":
    unittest.main()
