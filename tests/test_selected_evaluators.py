import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from ragang.core.bases.abstracts.base_engine import FlowEngine
from ragang.core.bases.datas.linker import Linker
from ragang.core.utils.cli import get_history, update_history
from ragang.container import RAGContainer
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.modules.custom import CustomModule
from ragang.observations import ObservationError, ObservationEvaluator
from ragang.toolkits.catalog import package_version
from ragang.toolkits.replay import evaluate_run
from ragang.toolkits.sample import terminal_inputs
from ragang.toolkits.scoring import evaluate_selected
from ragang.toolkits.selection import Selection, SelectionStore


def select(*keys, **kwargs):
    return Selection.parse(dict(metrics=list(keys), **kwargs))


class Captured(CustomModule):
    async def execute(self, query):
        return {"gen": "five", "documents": [{"source_id": "travel", "text": "five"}], "reference": "five"}


class Retrieve(CustomModule):
    async def execute(self, query):
        return {"documents": [{"text": "five", "source_id": "travel"}], "reference_ids": ["travel"]}


class Answer(CustomModule):
    async def execute(self, documents, reference_ids):
        return {"gen": documents[0]["text"]}


class SelectionTests(unittest.TestCase):
    def setUp(self):
        # These tests cover replay bookkeeping, which must not depend on the optional Ragas package.
        installed = patch("ragang.toolkits.replay.dependencies_installed", return_value=True)
        installed.start()
        self.addCleanup(installed.stop)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = SelectionStore(self.root, "demo")
        self.event = dict(request_id="q1", release="dec", query="how much?", answer="five",
                          documents=[{"source_id": "travel", "text": "five"}])

    def states(self):
        return get_history("demo", project_root=self.root)

    def test_selection_is_per_flow_and_rejects_ambiguous_requests(self):
        settings = select("ragas.exact_match")
        self.store.save(settings)
        self.assertEqual(settings, self.store.read())
        self.assertEqual(SelectionStore(self.root, "other").read().metrics, ())
        for args in (dict(metrics=["unknown"]), dict(metrics=["ragas.exact_match"] * 2),
                     dict(metrics=["ragchecker.faithfulness"]),
                     dict(metrics=[], endpoint="https://example.org/v1"), dict(metrics=[], endpoint="http://127.0.0.1:99999")):
            with self.assertRaises(ValueError):
                Selection.parse(args)
        self.assertEqual(settings, self.store.read())

    def test_saved_selection_applies_to_running_observer_and_rotates_config(self):
        worker = ObservationEvaluator("demo", [JaccardSimilarityMetric(["observed.query", "observed.ret_docs"])],
                                      project_root=self.root)
        self.assertTrue(worker.record(self.event))
        settings = select("ragas.exact_match", "ragas.id_recall")
        self.store.save(settings)
        self.assertTrue(worker.record(self.event))
        self.assertFalse(worker.record(self.event))
        runs = self.states()
        self.assertEqual(len(runs), 2)
        run = next(s["q1"] for s in runs.values() if len(s["q1"]["snapshots"]["observed"][0]["performances"]) == 3)
        for p in run["snapshots"]["observed"][0]["performances"][1:]:
            self.assertEqual(p["_Performance__failure"]["type"], "insufficient_input")
            self.assertIsNone(p["_Performance__score"])
            self.assertTrue(p["_Performance__scope"]["toolkit_metric"])
        for invalid in ({"reference_ids": "travel"}, {"reference_ids": [3]}, {"reference": []}):
            with self.assertRaises(ObservationError):
                worker.record(dict(self.event, **invalid))

    def test_pending_input_dependency_failure_and_multi_turn_are_independent(self):
        rules = select("ragas.id_precision", "ragas.id_recall", "ragchecker.faithfulness", model="local").rules
        row = dict(self.event, reference_ids=["travel"], documents=[], conversation=[{"role":"user", "content":"prior"}])
        with patch("ragang.toolkits.scoring.package_version", return_value=None):
            a,b,c = evaluate_selected(rules, row)
            self.assertEqual([x.failure["type"] for x in (a,b,c)],
                             ["insufficient_input", "evaluator_dependency_missing", "insufficient_input"])
            row["documents"] = self.event["documents"]
            self.assertIn("standalone", evaluate_selected(rules, row)[-1].failure["message"])
        self.assertNotEqual(select("ragchecker.faithfulness", model="a").fingerprint,
                            select("ragchecker.faithfulness", model="b").fingerprint)

    def test_replay_keeps_source_and_reuses_completed_results(self):
        worker = ObservationEvaluator("demo", [JaccardSimilarityMetric(["observed.query", "observed.ret_docs"])],
                                      project_root=self.root)
        worker.record(dict(self.event, sample_id="s1", reference_ids=["travel"]))
        key, original = next(iter(self.states().items()))
        settings = select("ragas.exact_match")
        first = evaluate_run(self.root, "demo", key, settings)
        replay_key = next(k for k in self.states() if k != key)
        second = evaluate_run(self.root, "demo", replay_key, settings)
        self.assertEqual((first["saved"], second["saved"], first["run_id"]), (1,0,second["run_id"]))
        self.assertEqual(self.states()[key], original)
        derived = self.states()[replay_key]["q1"]
        self.assertEqual(derived["run_metadata"]["evaluation_source"], key)
        self.assertEqual(derived["sample_id"], "s1")
        self.assertEqual(derived["snapshots"]["observed"][0]["data"]["reference_ids"], ["travel"])

    def test_replay_without_the_selected_library_creates_no_run(self):
        worker = ObservationEvaluator("demo", [JaccardSimilarityMetric(["observed.query", "observed.ret_docs"])],
                                      project_root=self.root)
        worker.record(dict(self.event, reference="five"))
        key = next(iter(self.states()))
        installed = {"ragas": "0.4.4"}
        from ragang.toolkits.catalog import dependencies_installed
        with patch("ragang.toolkits.catalog.package_version", side_effect=installed.get), \
                patch("ragang.toolkits.replay.dependencies_installed", dependencies_installed):
            with self.assertRaisesRegex(ValueError, r'Install ragchecker .*pip install "ragang\[ragchecker\]".*No run was created'):
                evaluate_run(self.root, "demo", key, select("ragas.exact_match", "ragchecker.faithfulness", model="m"))
            self.assertEqual(len(self.states()), 1)
            from ragang.toolkits.catalog import catalog
            self.assertEqual({m["library"]: m["installed"] for m in catalog()}, {"ragas": True, "ragchecker": False})
            # RAGChecker also needs RefChecker.
            installed["ragchecker"] = "0.1.9"
            self.assertFalse(next(m for m in catalog() if m["library"] == "ragchecker")["installed"])
            self.assertEqual(evaluate_run(self.root, "demo", key, select("ragas.exact_match"))["saved"], 1)

    def test_retry_after_failed_measurement_preserves_previous_attempt(self):
        worker = ObservationEvaluator("demo", [JaccardSimilarityMetric(["observed.query","observed.ret_docs"])],
                                      project_root=self.root)
        worker.record(dict(self.event, reference="five"))
        key = next(iter(self.states()))
        settings = select("ragas.exact_match")
        with patch("ragang.toolkits.scoring.package_version", return_value=None):
            first = evaluate_run(self.root, "demo", key, settings)
            again = evaluate_run(self.root, "demo", key, settings)
        self.assertNotEqual(first["run_id"], again["run_id"])
        self.assertEqual(len(self.states()), 3)

    def test_native_engine_applies_saved_selection_and_isolates_doc_ids(self):
        self.store.save(select("ragas.id_recall"))
        cont = RAGContainer("demo", modules=[Captured("gen", is_starter=True)])
        engine = FlowEngine([cont], project_root=self.root)
        result = engine.invoke("travel")
        state = engine.get_result("demo", next(iter(result["demo"])))
        self.assertEqual(state.gen, "five")
        self.assertEqual(state.evaluation_summary["configured_e2e_metrics"], 1)
        self.assertEqual(state.performances[0].failure["type"], "insufficient_input")
        self.assertEqual(terminal_inputs({"ret_docs":["new"]}, {"ret_docs":["old"], "sources":[{"source_id":"wrong"}]}),
                         {"documents":[{"text":"new"}]})

    @unittest.skipUnless(package_version("ragas"), "Ragas extra")
    def test_upstream_deterministic_metrics_distinguish_zero_misses_and_missing_ids(self):
        settings = select("ragas.id_recall", "ragas.id_precision", "ragas.exact_match", "ragas.string_presence")
        row = dict(self.event, reference="four", reference_ids=["other"])
        def scores():
            return {p.scope["toolkit_metric"]: p for p in evaluate_selected(settings.rules, row)}
        self.assertEqual([p.score for p in scores().values()], [0., 0., 0., 0.])
        row["documents"] = []
        self.assertEqual(scores()["ragas.id_recall"].score, 0)
        self.assertEqual(scores()["ragas.id_recall"].scope["documents_evaluated"], 0)
        self.assertEqual(scores()["ragas.id_precision"].failure["type"], "insufficient_input")
        row["documents"] = [{"text":"unknown ID"}]
        self.assertEqual(scores()["ragas.id_recall"].failure["type"], "insufficient_input")

    @unittest.skipUnless(package_version("ragas"), "Ragas extra")
    def test_native_terminal_inputs_survive_save_and_replay_by_run_id(self):
        self.store.save(select("ragas.id_recall"))
        cont = RAGContainer("demo", [Retrieve("search", is_starter=True),
                                     Answer("answer", linker=Linker("search"))])
        engine = FlowEngine([cont], project_root=self.root)
        engine.invoke("travel")
        state = next(iter(cont.storage.results.values()))
        self.assertEqual(state.performances[0].score, 1)
        self.assertEqual(state.evaluation_inputs["documents"][0]["source_id"], "travel")
        update_history("demo", time.time(), [state], project_root=self.root)
        result = evaluate_run(self.root, "demo", state.run_metadata["run_id"], select("ragas.id_precision"))
        self.assertEqual(result["saved"], 1)
        derived = next(next(iter(q.values())) for q in self.states().values()
                       if next(iter(q.values()))["run_metadata"].get("evaluation_source"))
        self.assertEqual(derived["snapshots"]["observed"][0]["performances"][0]["_Performance__score"], 1)

    @unittest.skipUnless(package_version("ragchecker"), "RAGChecker extra")
    def test_structured_claims_reject_malformed_or_empty_response(self):
        from ragang.toolkits.checker_metrics import StructuredExtractor
        from ragang.toolkits.scoring import MeasurementError
        extractor = StructuredExtractor(model="local")
        item = {"subject":"회사", "predicate":"한도", "object":"5만원"}
        claims = extractor.parse_claims(json.dumps({"claims":[item,item]}))
        self.assertEqual([c.content for c in claims], [["회사","한도","5만원"]])
        for raw, kind in (("unexpected","invalid_judge_output"), ('{"claims":[]}',"insufficient_input"),
                          ('{"claims":[{"subject":"s"}]}',"invalid_judge_output")):
            with self.assertRaises(MeasurementError) as raised:
                extractor.parse_claims(raw)
            self.assertEqual(raised.exception.kind, kind)
