import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx

from ragang.core.utils.cli import get_history
from ragang.evaluator import evaluator_provenance
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.observations import ObservationEvaluator
from ragang.toolkits import judges
from ragang.toolkits.catalog import install_options, package_version
from ragang.toolkits.replay import evaluate_run
from ragang.toolkits.scoring import ToolkitMetric, evaluate_selected
from ragang.toolkits.selection import Selection, SelectionStore


FAKE_KEY = "test-key-not-a-secret"
SCHEMA = {"type": "object", "properties": {"label": {"type": "string", "default": "x"},
                                           "items": {"type": "array", "items": {"$ref": "#/$defs/Item"}}},
          "$defs": {"Item": {"type": "object", "properties": {"claim": {"type": "string"}}}}}


def select(**kwargs):
    return Selection.parse(dict(kwargs.pop("value", {}), **kwargs))


class ProviderSelectionTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(judges._session_keys.clear)

    def test_cloud_providers_use_official_address_and_local_stays_unchanged(self):
        local = select(metrics=["ragchecker.faithfulness"], model="qwen")
        self.assertEqual(local.serialize(), {"metrics": ["ragchecker.faithfulness"], "model": "qwen",
                                             "endpoint": "http://127.0.0.1:11434/v1"})
        cloud = select(metrics=["ragchecker.faithfulness"], model="gpt-x", provider="openai",
                       endpoint="http://127.0.0.1:1/v1")
        self.assertEqual(cloud.endpoint, "https://api.openai.com/v1")
        self.assertEqual(Selection.parse(cloud.serialize()), cloud)
        for bad in ({"provider": "other"}, {"provider": "openai", "api_key": FAKE_KEY}):
            with self.assertRaises(ValueError):
                select(metrics=[], **bad)
        with self.assertRaises(ValueError):
            select(metrics=["ragas.faithfulness"], provider="anthropic")

    def test_local_provenance_is_unchanged_and_cloud_records_the_provider(self):
        local = evaluator_provenance(ToolkitMetric("ragas.faithfulness", select(metrics=["ragas.faithfulness"], model="m")))
        self.assertNotIn("judge_provider", local["settings"])
        self.assertEqual((local["settings"]["temperature"], local["settings"]["seed"]), (0, 0))
        claude = evaluator_provenance(ToolkitMetric("ragas.faithfulness", select(
            metrics=["ragas.faithfulness"], model="claude-opus-5-5", provider="anthropic")))
        self.assertEqual(claude["settings"]["judge_provider"], "anthropic")
        self.assertIsNone(claude["settings"]["temperature"])

    def test_session_key_is_never_saved_echoed_or_recorded(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            self.assertFalse(judges.credential_status()["openai"]["configured"])
            judges.set_session_key("openai", FAKE_KEY)
            status = judges.credential_status()
            self.assertTrue(status["openai"]["configured"])
            self.assertNotIn(FAKE_KEY, json.dumps(status))
            selection = select(metrics=["ragas.faithfulness"], model="gpt-x", provider="openai")
            SelectionStore(Path(tmp), "demo").save(selection)
            saved = "".join(p.read_text() for p in Path(tmp).rglob("*") if p.is_file())
            self.assertNotIn(FAKE_KEY, saved)
            self.assertNotIn(FAKE_KEY, json.dumps(evaluator_provenance(selection.rules[0])))
            judges.set_session_key("openai", "")
            self.assertFalse(judges.credential_status()["openai"]["configured"])
        for provider, key in (("local", "k"), ("openai", "a b"), ("nope", "k")):
            with self.assertRaises(ValueError):
                judges.set_session_key(provider, key)

    def test_missing_key_is_not_evaluated_before_any_request(self):
        selection = select(metrics=["ragchecker.faithfulness"], model="gpt-x", provider="gemini")
        row = dict(query="q", answer="a", documents=[{"text": "d", "source_id": "s"}])
        with patch.dict(os.environ, {}, clear=True), \
                patch("ragang.toolkits.scoring.package_version", return_value="1"), \
                patch.object(httpx.Client, "send", side_effect=AssertionError("no request expected")):
            [result] = evaluate_selected(selection.rules, row)
        self.assertFalse(result.did_eval)
        self.assertIsNone(result.score)
        self.assertEqual(result.failure["type"], "judge_credentials_missing")
        self.assertIn("GEMINI_API_KEY", result.failure["message"])

    def test_install_options_report_download_sizes(self):
        options = {o["extra"]: o for o in install_options()}
        self.assertEqual(set(options), {"ko", "multilingual", "ragas", "ragchecker", "api"})
        self.assertGreater(options["ragchecker"]["download_gb"], 1)
        self.assertIn("ragang[ragas]", options["ragas"]["command"])


class OpenAICompatibleJudgeTests(unittest.TestCase):
    def judge(self, provider, handler):
        judge = judges.OpenAICompatibleJudge(judges.PROVIDERS[provider], "model-x", FAKE_KEY)
        judge.client = httpx.Client(base_url=judge.provider.base_url, transport=httpx.MockTransport(handler),
                                    headers=judge.client.headers)
        return judge

    def test_strict_schema_and_provider_sampling(self):
        seen = []

        def handler(request):
            seen.append((str(request.url), request.headers["authorization"], json.loads(request.content)))
            return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]})

        self.assertEqual(self.judge("openai", handler).request_json("p", "q", SCHEMA), {"text": "{}"})
        self.judge("gemini", handler).request_json("p", "q", SCHEMA)
        (url, auth, body), (gurl, _, gbody) = seen
        self.assertEqual(url, "https://api.openai.com/v1/chat/completions")
        self.assertTrue(gurl.startswith("https://generativelanguage.googleapis.com/"))
        self.assertEqual(auth, "Bearer " + FAKE_KEY)
        self.assertNotIn("temperature", body)
        self.assertEqual(body["seed"], 0)
        self.assertEqual((gbody["temperature"], "seed" in gbody), (0, False))
        schema = body["response_format"]["json_schema"]
        self.assertTrue(schema["strict"])
        self.assertEqual(schema["schema"]["required"], ["label", "items"])
        self.assertFalse(schema["schema"]["$defs"]["Item"]["additionalProperties"])
        self.assertNotIn("default", schema["schema"]["properties"]["label"])
        self.assertIn("default", SCHEMA["properties"]["label"])

    def test_rejected_key_and_truncation_are_not_scores(self):
        judge = self.judge("openai", lambda r: httpx.Response(401, json={}))
        with self.assertRaises(judges.JudgeRequestError) as caught:
            judge.request_json("p", "q", SCHEMA)
        self.assertEqual(caught.exception.problem.kind, "judge_credentials_rejected")
        judge = self.judge("openai", lambda r: httpx.Response(200, json={
            "choices": [{"finish_reason": "length", "message": {"content": "{"}}]}))
        self.assertEqual(judge.request_json("p", "q", SCHEMA), {"error": "incomplete_completion"})


@unittest.skipUnless(package_version("anthropic"), "Install the api extra")
class AnthropicJudgeTests(unittest.TestCase):
    def judge(self, handler):
        import anthropic
        transport_lib = httpx
        if int(anthropic.__version__.split(".")[0]) >= 1:  # SDK 1.x and later use httpx2.
            import httpx2 as transport_lib
        judge = judges.AnthropicJudge(judges.PROVIDERS["anthropic"], "claude-opus-5-5", FAKE_KEY)
        judge.client = anthropic.Anthropic(api_key=FAKE_KEY, max_retries=0, http_client=transport_lib.Client(
            transport=transport_lib.MockTransport(lambda request: handler(request, transport_lib))))
        return judge

    @staticmethod
    def message(stop_reason, content, lib=httpx):
        return lib.Response(200, json={"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
                                         "stop_reason": stop_reason, "stop_sequence": None, "content": content,
                                         "usage": {"input_tokens": 1, "output_tokens": 1}})

    def test_structured_output_through_the_sdk(self):
        bodies = []

        def handler(request, lib):
            bodies.append((str(request.url), json.loads(request.content)))
            return self.message("end_turn", [{"type": "thinking", "thinking": "", "signature": "s"},
                                             {"type": "text", "text": '{"label": "ok"}'}], lib)

        self.assertEqual(self.judge(handler).request_json("p", "q", SCHEMA), {"text": '{"label": "ok"}'})
        url, body = bodies[0]
        self.assertEqual(url, "https://api.anthropic.com/v1/messages")
        self.assertEqual((body["model"], body["system"], body["max_tokens"]), ("claude-opus-5-5", "p", 16000))
        self.assertNotIn("temperature", body)
        self.assertEqual(body["output_config"]["format"]["type"], "json_schema")
        self.assertFalse(body["output_config"]["format"]["schema"]["additionalProperties"])

    def test_refusal_truncation_and_bad_key_are_not_scores(self):
        self.assertEqual(self.judge(lambda r, lib: self.message("refusal", [], lib)).request_json("p", "q", SCHEMA),
                         {"error": "refusal"})
        self.assertEqual(self.judge(lambda r, lib: self.message("max_tokens", [{"type": "text", "text": "{"}], lib))
                         .request_json("p", "q", SCHEMA), {"error": "incomplete_completion"})
        with self.assertRaisesRegex(judges.JudgeRequestError, "rejected the API key"):
            self.judge(lambda r, lib: lib.Response(401, json={"type": "error", "error": {
                "type": "authentication_error", "message": "invalid"}})).request_json("p", "q", SCHEMA)
        with self.assertRaises(judges.JudgeRequestError):
            self.judge(lambda r, lib: lib.Response(400, json={"type": "error", "error": {
                "type": "invalid_request_error", "message": "bad"}})).request_json("p", "q", SCHEMA)


class RagasTelemetryTests(unittest.TestCase):
    def test_ragas_analytics_are_off(self):
        self.assertEqual(os.environ.get("RAGAS_DO_NOT_TRACK"), "true")

    @unittest.skipUnless(package_version("ragas"), "Install the ragas extra")
    def test_ragas_never_posts_usage_events(self):
        import ragang.toolkits.ragas_metrics  # noqa: F401  (clears Ragas's cached opt-out check)
        from ragas import _analytics
        with patch.object(_analytics.requests, "post", side_effect=AssertionError("telemetry sent")) as post:
            self.assertTrue(_analytics.do_not_track())
            _analytics.track(_analytics.EvaluationEvent(metrics=["m"], num_rows=1, evaluation_type="SINGLE_TURN",
                                                        language="ko"))
        post.assert_not_called()


class ReplayCarryOverTests(unittest.TestCase):
    def setUp(self):
        # These tests cover replay bookkeeping, which must not depend on the optional Ragas package.
        installed = patch("ragang.toolkits.replay.dependencies_installed", return_value=True)
        installed.start()
        self.addCleanup(installed.stop)

    def test_rescored_run_shows_earlier_results_too(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            worker = ObservationEvaluator("demo", [JaccardSimilarityMetric(["observed.query", "observed.ret_docs"])],
                                          project_root=root)
            worker.record(dict(request_id="q1", release="dec", query="how much?", answer="five", reference="five",
                               documents=[{"source_id": "travel", "text": "five"}]))
            key = next(iter(get_history("demo", project_root=root)))
            settings = Selection.parse({"metrics": ["ragas.id_recall"]})
            first = evaluate_run(root, "demo", key, settings)
            history = get_history("demo", project_root=root)
            replay_key = next(k for k in history if k != key)
            state = history[replay_key]["q1"]
            results = {p["_Performance__metric"]: p for p in state["snapshots"]["observed"][0]["performances"]}
            self.assertEqual(len(results), 2)
            source = history[key]["q1"]["snapshots"]["observed"][0]["performances"][0]
            carried = results[source["_Performance__metric"]]
            self.assertEqual(carried["_Performance__score"], source["_Performance__score"])
            self.assertEqual(carried["_Performance__evaluator"], source["_Performance__evaluator"])
            self.assertEqual(carried["_Performance__scope"]["carried_from_run"], history[key]["q1"]["run_metadata"]["run_id"])
            self.assertEqual(state["evaluation_summary"], {"attempted": 1, "evaluated": 0, "not_evaluated": 1,
                                                           "carried_over": 1})
            self.assertEqual(results["Ragas · ID Context Recall"]["_Performance__failure"]["type"], "insufficient_input")
            again = evaluate_run(root, "demo", replay_key, settings)
            self.assertEqual((again["run_id"], again["saved"]), (first["run_id"], 0))

    def test_carried_failures_do_not_start_a_new_attempt(self):
        from ragang.toolkits.replay import _has_measurement_error
        failed = {"_Performance__failure": {"type": "evaluator_error"}}
        carried = dict(failed, _Performance__scope={"carried_from_run": "r"})
        wrap = lambda p: {"q": {"snapshots": {"observed": [{"performances": [p]}]}}}
        self.assertTrue(_has_measurement_error(wrap(failed)))
        self.assertFalse(_has_measurement_error(wrap(carried)))


if __name__ == "__main__":
    unittest.main()


class DashboardMessageTests(unittest.TestCase):
    def test_key_message_and_selection_payload_never_carry_the_key(self):
        import asyncio
        from ragang.core.network.runner import Runner

        class Socket:
            def __init__(self):
                self.sent = []

            async def send(self, text):
                self.sent.append(json.loads(text))

        self.addCleanup(judges._session_keys.clear)
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            runner = Runner(None, None, "demo", history_root=Path(tmp))
            ws = Socket()

            async def exchange():
                await runner.topic_map["set-judge-key"]({"provider": "anthropic", "api_key": FAKE_KEY}, ws)
                await runner.topic_map["set-judge-key"]({"provider": "local", "api_key": FAKE_KEY}, ws)
                await runner.topic_map["get-evaluator-selection"]({}, ws)

            asyncio.run(exchange())
            key_reply, rejected, payload = ws.sent
            self.assertEqual((key_reply["topic"], key_reply["ok"]), ("judge-key", True))
            self.assertTrue(key_reply["credentials"]["anthropic"]["configured"])
            self.assertFalse(rejected["ok"])
            self.assertNotIn(FAKE_KEY, json.dumps(ws.sent))
            self.assertTrue(payload["judge_notice"]["ko"].startswith(
                "모델이 판정한 결과라 정확하지 않을 수 있어요. 한 번 확인해 주세요."))
            self.assertIn("판정 모델의 성능", payload["judge_notice"]["ko"])
            self.assertEqual({p["key"] for p in payload["providers"]}, {"local", "openai", "anthropic", "gemini"})
            self.assertIn("download_gb", payload["install"][0])
