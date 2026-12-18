"""Every judge failure names its cause, and the request form adapts to what a local server accepts."""

import asyncio
import contextlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import re
import tempfile
import threading
import unittest
from unittest.mock import patch

import httpx

from ragang import calibration
from ragang.adapters.llm_adapter import OpenAIAdapter
from ragang.calibration import LoopbackJudge
from ragang.cli_script import judge as judge_command
from ragang.core.network.runner import Runner
from ragang.judge_availability import MESSAGES, OUTAGES, JudgeRequestError, JudgeUnavailable, response_problem
from ragang.metrics.builtin.e2e.coverage import SubquestionCoverageMetric
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall
from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric
from ragang.observations import ObservationEvaluator
from ragang.structured_output import matches_schema
from ragang.toolkits.judges import probe_judge
from ragang.toolkits.selection import Selection

SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"], "additionalProperties": False}
GOOD = '{"ok": true}'

# Recorded from llama-cpp-python 0.3.38. The server path is shortened.
LLAMA_CPP_PYTHON = (500, {"error": {"message": (
    "1 validation error:\n  {'type': 'literal_error', 'loc': ('body', 'response_format', 'type'), 'msg': \"Input should "
    "be 'text' or 'json_object'\", 'input': 'json_schema', 'ctx': {'expected': \"'text' or 'json_object'\"}}\n\n"
    "  File \"/Users/someone/venv/llama_cpp/server/app.py\", line 376, in create_chat_completion\n"
    "    POST /v1/chat/completions"), "type": "internal_server_error", "param": None, "code": None}})
LLAMA_CPP_PYTHON_CONTEXT = (400, {"error": {"message": (
    "This model's maximum context length is 4096 tokens. However, you requested 18134 tokens (18034 in the messages, "
    "100 in the completion). Please reduce the length of the messages or completion."),
    "type": "invalid_request_error", "param": "messages", "code": "context_length_exceeded"}})


def completion(text, reason="stop"):
    return 200, {"choices": [{"finish_reason": reason, "message": {"content": text}}]}


def form(body):
    """Name the form of structured output in a request."""
    requested = body.get("response_format") or {}
    if requested.get("type") == "json_object":
        return "json_object_schema" if "schema" in requested else "json_object_prompt"
    return requested.get("type")


class ServerCase(unittest.TestCase):
    """Runs a local server whose ``answer(body)`` returns a status and a JSON body, or raw text."""

    def setUp(self):
        calibration._KNOWN_MODES.clear()
        self.addCleanup(calibration._KNOWN_MODES.clear)
        self.bodies = []
        self.models = None
        case = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status, body):
                data = (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                self.reply(*((200, {"data": [{"id": name} for name in case.models]}) if case.models else (404, "")))

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                case.bodies.append(body)
                self.reply(*case.answer(body))

        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.endpoint = f"http://127.0.0.1:{server.server_port}/v1"
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.answer = lambda body: completion(GOOD)

    def judge(self, **options):
        judge = LoopbackJudge(self.endpoint, "m", **options)
        self.addCleanup(judge.close)
        return judge

    def forms(self):
        return [form(body) for body in self.bodies]


class StructuredOutputTests(ServerCase):
    def accept(self, *accepted, rejection=LLAMA_CPP_PYTHON):
        self.answer = lambda body: completion(GOOD) if form(body) in accepted else rejection

    def test_openai_form_is_used_when_the_server_supports_it(self):
        judge = self.judge()
        self.assertIsNone(judge.structured_output)
        self.assertEqual(judge.request_json("p", "q", SCHEMA), {"text": GOOD})
        self.assertEqual((self.forms(), judge.structured_output), (["json_schema"], "json_schema"))

    def test_llama_cpp_python_form_is_found_once_and_reused_by_later_judges(self):
        self.accept("json_object_schema")
        judge = self.judge()
        for _ in range(2):
            self.assertEqual(judge.request_json("p", "q", SCHEMA), {"text": GOOD})
        self.assertEqual(self.judge().request_json("p", "q", SCHEMA), {"text": GOOD})
        self.assertEqual(self.forms(), ["json_schema"] + ["json_object_schema"] * 3)
        self.assertEqual(self.bodies[1]["response_format"], {"type": "json_object", "schema": SCHEMA})
        self.assertEqual(self.bodies[1]["messages"][0]["content"], "p")

    def test_a_changed_server_is_searched_again(self):
        self.accept("json_object_schema")
        self.judge().request_json("p", "q", SCHEMA)
        self.accept("json_schema", rejection=(422, {"detail": "bad request"}))
        judge = self.judge()
        self.assertEqual(judge.request_json("p", "q", SCHEMA), {"text": GOOD})
        self.assertEqual(judge.structured_output, "json_schema")

    def test_plain_json_carries_the_schema_in_the_prompt(self):
        self.accept("json_object_prompt", rejection=(400, {"error": {"message": "unsupported field"}}))
        judge = self.judge()
        self.assertEqual(judge.request_json("p", "q", SCHEMA), {"text": GOOD})
        self.assertEqual(judge.structured_output, "json_object_prompt")
        self.assertIn(json.dumps(SCHEMA), self.bodies[-1]["messages"][0]["content"])

    def test_a_server_that_ignores_the_schema_next_to_json_object_gets_it_in_the_prompt(self):
        def answer(body):
            return {"json_schema": LLAMA_CPP_PYTHON, "json_object_schema": completion('{"other": 1}'),
                    "json_object_prompt": completion(GOOD)}[form(body)]
        self.answer = answer
        self.assertEqual(self.judge().request_json("p", "q", SCHEMA), {"text": GOOD})

    def test_a_server_that_ignores_json_schema_gets_the_next_form(self):
        def answer(body):
            # Accepts every form but enforces none: only the schema in the prompt reaches the model.
            return completion(GOOD if form(body) == "json_object_prompt" else "pong")
        self.answer = answer
        judge = self.judge()
        self.assertEqual(judge.request_json("p", "q", SCHEMA), {"text": GOOD})
        self.assertEqual((self.forms(), judge.structured_output),
                         (["json_schema", "json_object_schema", "json_object_prompt"], "json_object_prompt"))

    def test_every_form_is_checked_against_the_schema(self):
        for text in ('{"ok": "yes"}', '{"ok": true, "extra": 1}', "Sure!", ""):
            with self.subTest(text):
                self.answer = lambda body: completion(text)
                judge = self.judge()
                self.assertEqual(judge.request_json("p", "q", SCHEMA), {"error": "invalid_structured_output"})
                self.assertIsNone(judge.structured_output)

    def test_unsupported_structured_output_is_named_after_all_forms_fail(self):
        self.accept()
        with self.assertRaises(JudgeRequestError) as caught:
            self.judge().request_json("p", "q", SCHEMA)
        problem = caught.exception.problem
        self.assertEqual((problem.kind, problem.status, len(self.bodies)), ("judge_format_unsupported", 500, 3))
        self.assertIn("Input should be 'text' or 'json_object'", problem.detail)
        self.assertNotIn("someone", str(problem))

    def test_other_failures_are_not_retried(self):
        cases = ((401, {}, "judge_credentials_rejected"), (403, {}, "judge_credentials_rejected"),
                 (404, {"detail": "Not Found"}, "judge_address_not_found"), (500, {}, "judge_server_error"),
                 (503, {}, "judge_unreachable"), (*LLAMA_CPP_PYTHON_CONTEXT, "judge_context_exceeded"),
                 (404, {"error": {"message": "model 'm' not found"}}, "judge_model_not_found"))
        for status, body, kind in cases:
            with self.subTest(kind=kind, status=status):
                self.bodies.clear()
                self.answer = lambda _: (status, body)
                with self.assertRaises(JudgeRequestError) as caught:
                    self.judge().request_json("p", "q", SCHEMA)
                self.assertEqual((caught.exception.problem.kind, len(self.bodies)), (kind, 1))

    def test_the_form_is_part_of_the_evaluator_settings(self):
        def evaluate():
            with tempfile.TemporaryDirectory() as root, self.judge() as judge:
                metric = SubquestionCoverageMetric(["observed.sample_id", "observed.gen"], target="answer",
                                                   checklists={"s": ["언제까지 환불되나요?"]}, llm_adapter=judge)
                worker = ObservationEvaluator("f", [metric], project_root=Path(root))
                before = worker.config_id
                from ragang.core.utils.cli import get_history
                worker.record({"request_id": "r", "release": "v", "query": "q", "answer": "14일", "sample_id": "s"})
                self.assertEqual(worker.config_id, before)
                state = next(iter(get_history("f", project_root=Path(root)).values()))["r"]
                return state["snapshots"]["observed"][0]["performances"][0]

        votes = '{"1": [1]}'
        self.answer = lambda body: completion(votes)
        usual = evaluate()
        calibration._KNOWN_MODES.clear()
        self.answer = lambda body: completion(votes) if form(body) == "json_object_schema" else LLAMA_CPP_PYTHON
        other = evaluate()
        self.assertEqual((usual["_Performance__score"], other["_Performance__score"]), (1, 1))
        self.assertNotIn("structured_output", usual["_Performance__evaluator"]["settings"])
        self.assertEqual(other["_Performance__evaluator"]["settings"]["structured_output"], "json_object_schema")
        self.assertNotEqual(usual["_Performance__evaluator"]["fingerprint"], other["_Performance__evaluator"]["fingerprint"])
        self.assertNotIn("structured_output", other["_Performance__scope"])


class SchemaTests(unittest.TestCase):
    def test_keywords_used_by_the_evaluators(self):
        nested = {"$defs": {"Item": {"type": "object", "properties": {"v": {"type": "integer"}}, "required": ["v"]}},
                  "type": "object", "properties": {"items": {"type": "array", "minItems": 1, "maxItems": 2,
                                                             "items": {"$ref": "#/$defs/Item"}},
                                                   "label": {"anyOf": [{"enum": ["a", "b"]}, {"type": "null"}]}},
                  "required": ["items"]}
        for value, expected in (({"items": [{"v": 1}]}, True), ({"items": [{"v": 1}], "label": "a"}, True),
                                ({"items": [{"v": 1}], "label": None}, True), ({"items": []}, False),
                                ({"items": [{"v": True}]}, False), ({"items": [{}]}, False), ({}, False), ([], False),
                                ({"items": [{"v": 1}] * 3}, False), ({"items": [{"v": 1}], "label": "c"}, False)):
            with self.subTest(value):
                self.assertIs(matches_schema(value, nested), expected)


class CauseTests(ServerCase):
    def test_the_same_cause_has_the_same_type_in_every_metric_and_adapter(self):
        cases = ((lambda body: (404, {"error": {"message": "model 'm' not found"}}), "judge_model_not_found"),
                 (lambda body: (400, {"error": {"message": "temperature must be 1"}}), "judge_request_rejected"),
                 (lambda body: (500, {"error": "boom"}), "judge_server_error"),
                 (lambda body: LLAMA_CPP_PYTHON_CONTEXT, "judge_context_exceeded"))
        for answer, kind in cases:
            self.answer = answer
            for adapter in (self.judge(), OpenAIAdapter("m", "synthetic", self.endpoint + "/chat/completions")):
                for metric, inputs in ((ContextSufficiencyMetric([], llm_adapter=adapter), ("질문", ["문서"])),
                                       (A2RYNFaithfulnessMetricSingleCall([], llm_adapter=adapter), (["문서"], "답변"))):
                    with self.subTest(kind=kind, adapter=type(adapter).__name__, metric=type(metric).__name__):
                        failure = metric.evaluate(*inputs).failure
                        self.assertEqual((failure["type"], failure["message"]), (kind, MESSAGES[kind]))
                        self.assertIn("http_status", failure)

    def test_incomplete_answers_name_the_cause(self):
        for reason, kind in (("length", "judge_output_truncated"), ("content_filter", "judge_refused")):
            self.answer = lambda body: completion("{", reason)
            result = ContextSufficiencyMetric([], llm_adapter=self.judge()).evaluate("질문", ["문서"])
            self.assertEqual((result.score, result.failure["type"]), (None, kind))

    def test_another_web_server_is_not_mistaken_for_a_judge(self):
        for reply in ((200, "<html>Welcome</html>"), (200, {"status": "ok"}), (302, "")):
            with self.subTest(reply):
                self.answer = lambda body: reply
                with self.assertRaises(JudgeRequestError) as caught:
                    self.judge().request("p", "q")
                self.assertEqual(caught.exception.problem.kind, "judge_incompatible_server")

    def test_an_earlier_problem_does_not_explain_a_later_metric(self):
        self.answer = lambda body: (500, {})
        ContextSufficiencyMetric([], llm_adapter=self.judge()).evaluate("질문", ["문서"])
        result = ContextSufficiencyMetric([], llm_adapter=None).evaluate("질문", ["문서"])
        self.assertEqual(result.failure["type"], "judge_adapter_error")

    def test_server_text_is_short_plain_and_free_of_the_request_and_secrets(self):
        question = "김철수 고객의 환불 사유는 무엇인가요?"

        def detail(message, status=400):
            return response_problem(httpx.Response(status, json={"error": {"message": message}}), ("system", question)).detail

        self.assertEqual(detail("bad\x1b[31m\n value‮"), "bad [31m value")
        self.assertEqual(len(detail("word " * 500)), 200)
        self.assertIsNone(detail(f"cannot parse: {question}"))
        self.assertIsNone(detail("cannot parse: " + json.dumps(question)))
        self.assertIsNone(detail("cannot parse ... 고객의 환불 사유는 무엇 ..."))
        self.assertNotIn("sk-abcdef123456", detail("wrong key sk-abcdef123456 in /Users/someone/app.py"))
        self.assertNotIn("someone", detail("wrong key sk-abcdef123456 in /Users/someone/app.py"))
        self.assertIsNone(detail("Incorrect API key provided: abcd", status=401))
        fastapi = {"detail": [{"loc": ["body", "messages"], "msg": "Field required", "input": question}]}
        self.assertEqual(response_problem(httpx.Response(422, json=fastapi), (question,)).detail,
                         "body.messages: Field required")
        self.assertIsNone(response_problem(httpx.Response(500, text="<b>Error</b>")).detail)


class CheckTests(ServerCase):
    def selection(self, **options):
        return Selection.parse({"metrics": [], "model": "m", "endpoint": self.endpoint, **options})

    def test_check_reports_the_form_the_time_and_an_unlisted_model(self):
        self.answer = lambda body: completion(GOOD) if form(body) == "json_object_schema" else LLAMA_CPP_PYTHON
        for models, listed in ((["m"], True), (["m:latest"], True), (["other"], False), (None, None)):
            self.models = models
            result = probe_judge(self.selection())
            self.assertEqual((result["structured_output"], result["model_listed"]), ("json_object_schema", listed))
            self.assertGreaterEqual(result["seconds"], 0)

    def test_check_names_a_judge_that_ignores_the_format(self):
        self.answer = lambda body: completion("pong")
        with self.assertRaises(JudgeUnavailable) as caught:
            probe_judge(self.selection())
        self.assertEqual(caught.exception.kind, "invalid_judge_output")

    def command(self, language, endpoint):
        args = type("Args", (), dict(model="m", endpoint=endpoint, provider="local"))
        out = io.StringIO()
        with patch.dict("os.environ", {"LC_ALL": language}), contextlib.redirect_stdout(out):
            try:
                judge_command.run_check(args)
            except SystemExit as exc:
                return str(exc)
        return out.getvalue()

    def test_command_answers_in_both_languages(self):
        self.assertEqual(set(judge_command._KOREAN), set(MESSAGES))
        self.models = ["other"]
        self.assertIn("연결됨: m", self.command("ko_KR.UTF-8", self.endpoint))
        self.assertIn("does not list this name", self.command("en_US.UTF-8", self.endpoint))
        self.answer = lambda body: (404, {"error": {"message": "model 'm' not found"}})
        self.assertRegex(self.command("ko_KR.UTF-8", self.endpoint), r"이 모델이 없습니다[\s\S]*HTTP 404: model 'm' not found")
        self.assertIn("loopback", self.command("en_US.UTF-8", "http://example.com/v1"))

    def test_dashboard_check_saves_nothing_and_reports_the_cause(self):
        replies = []

        class Handler:
            subscribers = {}

            async def send(self, ws, topic, payload):
                replies.append((topic, payload))

        def check(selection):
            async def dispatch():
                await runner.dispatch({"topic": "check-judge", "selection": selection}, object())
                await asyncio.gather(*runner._background_tasks)

            asyncio.run(dispatch())
            topic, payload = replies[-1]
            self.assertEqual(topic, "judge-check")
            return payload

        with tempfile.TemporaryDirectory() as root:
            runner = Runner(Handler(), None, "support", history_root=Path(root))
            draft = {"metrics": ["ragas.faithfulness"], "model": "m", "endpoint": self.endpoint}
            self.assertEqual((check(draft)["ok"], check(draft)["structured_output"]), (True, "json_schema"))
            self.answer = lambda body: LLAMA_CPP_PYTHON
            reply = check(draft)
            self.assertEqual((reply["ok"], reply["code"], reply["http_status"]), (False, "judge_format_unsupported", 500))
            self.assertFalse(check({**draft, "endpoint": "http://example.com/v1"})["ok"])
            self.assertFalse(check("nonsense")["ok"])
            self.assertFalse(check({**draft, "model": ""})["ok"])
            self.assertEqual(list(Path(root).rglob("*.json")), [])


class DashboardTextTests(unittest.TestCase):
    def test_every_cause_has_a_dashboard_text(self):
        source = Path(__file__).parent.parent / "frontend/src/utils/judge.ts"
        kinds = set(re.findall(r"^  ((?:judge_|invalid_judge_)\w+):", source.read_text(encoding="utf-8"), re.M))
        self.assertLessEqual(set(MESSAGES), kinds)
        self.assertLess(OUTAGES, set(MESSAGES))


if __name__ == "__main__":
    unittest.main()
