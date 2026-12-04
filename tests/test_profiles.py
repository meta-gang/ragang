from http.client import HTTPConnection
from http.server import HTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from ragang.core.bases.abstracts.base_engine import FlowEngine
from ragang.metrics.profiles import ProfileCheck, profile_catalog


class WorkProfileTests(unittest.TestCase):
    def test_industry_defaults_and_strict_values(self):
        profiles = {p["id"]: p for p in profile_catalog()["profiles"]}
        self.assertGreaterEqual(len(profiles), 16)
        self.assertTrue(all({c["stage"] for c in p["criteria"]} ==
                            {"retriever", "generator", "end_to_end"} for p in profiles.values()))
        metric = ProfileCheck(["review.approved_runbook"], "it_operations", "approved_runbook",
                              rubric_version="rules-3")
        self.assertEqual(metric.evaluate(True).score, 1)
        self.assertTrue(metric.evaluate(False).did_eval)
        self.assertEqual(metric.evaluate(False).score, 0)
        for value in (None, "false", 0, 1, []):
            self.assertFalse(metric.evaluate(value).did_eval)
        self.assertEqual(metric.evaluate(False).scope["rubric_version"], "rules-3")
        with self.assertRaises(ValueError):
            ProfileCheck([], "it_operations", "approved_runbook", rubric_version="rules-3")

    def test_catalog_custom_criteria_are_validated_and_versioned(self):
        with TemporaryDirectory() as path:
            root = Path(path)
            profile = {
                "id": "warehouse_a", "version": "2026.1", "name": {"en": "Warehouse A", "ko": "창고 A"},
                "criteria": [{"id": "shift_check", "stage": "end_to_end", "critical": True,
                              "label": {"en": "Check the shift record", "ko": "교대 기록을 봤나요?"}}],
            }
            file = root / "evaluation_profiles.json"
            file.write_text(json.dumps({"profiles": [profile]}), encoding="utf-8")
            metric = ProfileCheck(["out.shift_check"], "warehouse_a", "shift_check",
                                  rubric_version="shift-v2", project_root=root)
            self.assertEqual(metric.evaluate(True).scope["profile_version"], "2026.1")
            self.assertEqual(profile_catalog(root)["profiles"][-1], profile)
            profile["criteria"].append(profile["criteria"][0])
            file.write_text(json.dumps({"profiles": [profile]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                profile_catalog(root)

    def test_bilingual_catalog_uses_local_dashboard_route(self):
        from ragang.cli_script.show.main import dashboard_handler

        with TemporaryDirectory() as path, HTTPServer(("127.0.0.1", 0), None) as server:
            port = server.server_address[1]
            server.RequestHandlerClass = dashboard_handler(Path(path), "127.0.0.1", port)
            worker = Thread(target=server.serve_forever)
            worker.start()
            client = HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                client.request("GET", "/ragang-profiles.json")
                response = client.getresponse()
                self.assertEqual(response.status, 200)
                remote = json.loads(response.read())
                self.assertEqual(remote, profile_catalog())
            finally:
                client.close()
                server.shutdown()
                worker.join()

    def test_profile_is_bound_to_real_module_outputs(self):
        from examples.profile_demo.manager import containers
        (container,) = containers()
        FlowEngine([container]).invoke_batch(["Roll back staging", "Roll back production"])
        results = {result.query: result for result in container.storage.results.values()}
        good = results["Roll back staging"]
        other = results["Roll back production"]
        self.assertEqual(good.snapshots["ret"][0].performances[0].score, 1)
        self.assertEqual(other.snapshots["ret"][0].performances[0].score, 0)
        skipped = other.snapshots["output"][0].performances[0]
        self.assertFalse(skipped.did_eval)
        self.assertEqual(skipped.failure['type'], 'insufficient_input')
        self.assertEqual(skipped.metric, "recovery_steps")
        self.assertEqual(skipped.unit, "binary")
        self.assertEqual(skipped.scope["criterion_id"], "recovery_steps")
        self.assertEqual(other.performances[0].score, 1)
        self.assertEqual(other.performances[0].scope["evaluation_stage"], "end_to_end")
