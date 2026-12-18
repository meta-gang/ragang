"""Saved runs are deleted completely, only by name and only when nothing depends on them."""

import asyncio
import contextlib
import io
from argparse import Namespace
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from ragang import run_history
from ragang.cli_script import history as command
from ragang.core.network.runner import Runner
from ragang.core.utils.cli import LockTimeout, file_lock, get_history
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.observations import ObservationEvaluator
from ragang.run_history import HistoryBusy, RunHasDependents, RunNotFound, delete_run, list_runs
from ragang.toolkits.replay import evaluate_run
from ragang.toolkits.selection import Selection


class RunHistoryTests(unittest.TestCase):
    def setUp(self):
        # These tests cover replay bookkeeping, which must not depend on the optional Ragas package.
        installed = patch("ragang.toolkits.replay.dependencies_installed", return_value=True)
        installed.start()
        self.addCleanup(installed.stop)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def record(self, release, storage="auto", flow="support", answer="기밀답변"):
        worker = ObservationEvaluator(flow, [JaccardSimilarityMetric(["observed.query", "observed.ret_docs"])],
                                      project_root=self.root, storage=storage)
        for number in range(2):
            worker.record({"request_id": f"r{number}", "release": release, "query": "환불", "answer": answer + release,
                           "documents": ["환불 문서"], "reference": "환불"})

    def keys(self, flow="support"):
        return list(get_history(flow, project_root=self.root))

    def rescored(self):
        self.record("v1")
        source, = self.keys()
        evaluate_run(self.root, "support", source, Selection.parse({"metrics": ["ragas.exact_match"]}))
        return source, next(key for key in self.keys() if key != source)

    def test_both_storages_lose_only_the_named_run(self):
        for storage in ("sqlite", "json"):
            with self.subTest(storage):
                self.root = Path(tempfile.mkdtemp(dir=self.root))
                self.record("v1", storage)
                self.record("v2", storage)
                self.record("v1", storage, flow="other")
                first, second = list_runs("support", project_root=self.root)
                self.assertEqual((first.release, first.requests), ("v1", 2))
                self.assertEqual(delete_run("support", first.key, project_root=self.root), [first.key])
                self.assertEqual(self.keys(), [second.key])
                self.assertEqual(len(self.keys("other")), 1)
                # No copy of the answers stays in the files.
                stored = b"".join(path.read_bytes() for path in (self.root / "history").glob("support.*"))
                self.assertNotIn("기밀답변v1".encode(), stored)
                self.assertIn("기밀답변v2".encode(), stored)
                # The same requests can be evaluated again.
                self.record("v1", storage)
                self.assertEqual(len(self.keys()), 2)

    def test_run_id_is_accepted_and_partial_names_are_not(self):
        self.record("v1")
        item, = list_runs("support", project_root=self.root)
        for name in (item.key[:-1], item.run_id[:12], "", "*", "../support", "r0"):
            with self.assertRaises(RunNotFound):
                delete_run("support", name, project_root=self.root)
        self.assertEqual(delete_run("support", item.run_id, project_root=self.root), [item.key])
        self.assertEqual(self.keys(), [])
        with self.assertRaises(RunNotFound):
            delete_run("missing", "x", project_root=self.root)
        with self.assertRaises(ValueError):
            delete_run("../support", "x", project_root=self.root)

    def test_source_of_a_rescored_run_needs_an_explicit_cascade(self):
        source, derived = self.rescored()
        with self.assertRaises(RunHasDependents) as caught:
            delete_run("support", source, project_root=self.root)
        self.assertEqual(caught.exception.dependents, [derived])
        self.assertEqual(len(self.keys()), 2)
        self.assertEqual(delete_run("support", derived, project_root=self.root), [derived])
        self.assertEqual(self.keys(), [source])
        evaluate_run(self.root, "support", source, Selection.parse({"metrics": ["ragas.exact_match"]}))
        self.assertEqual(len(delete_run("support", source, project_root=self.root, cascade=True)), 2)
        self.assertEqual(self.keys(), [])

    def test_a_running_evaluation_is_not_interrupted(self):
        self.record("v1")
        key, = self.keys()
        for lock in (".observers/support.json.lock", ".evaluators/support.json.replay.lock"):
            held, release = threading.Event(), threading.Event()

            def hold():
                with file_lock(self.root / "history" / lock):
                    held.set()
                    release.wait(30)

            holder = threading.Thread(target=hold)
            holder.start()
            held.wait(30)
            try:
                with patch.object(run_history, "_LOCK_SECONDS", 0.1), self.assertRaises(HistoryBusy):
                    delete_run("support", key, project_root=self.root)
            finally:
                release.set()
                holder.join()
        self.assertEqual(self.keys(), [key])

    def test_dashboard_message_is_validated_and_scoped(self):
        source, derived = self.rescored()
        replies, broadcasts = [], []

        class Handler:
            subscribers = {}

            async def send(self, ws, topic, payload):
                replies.append((topic, payload))

            async def broadcast(self, topic, payload):
                broadcasts.append((topic, payload))

        runner = Runner(Handler(), None, "support", history_root=self.root)

        def send(**message):
            asyncio.run(runner.dispatch({"topic": "delete-run", **message}, object()))
            topic, payload = replies[-1]
            self.assertEqual(topic, "run-deleted")
            return payload

        for key in (None, "", 7, ["x"], {"a": 1}, "x" * 400, "nothing"):
            self.assertEqual(send(history_key=key)["code"], "not_found")
        self.assertEqual(send(history_key=source, cascade="yes"),
                         {"ok": False, "code": "has_dependents", "dependents": [derived], "history_key": source})
        self.assertEqual((len(self.keys()), broadcasts), (2, []))
        self.assertEqual(sorted(send(history_key=source, cascade=True)["deleted"]), sorted([source, derived]))
        self.assertEqual(broadcasts[-1][1]["history"], {})

    def test_command_asks_before_it_deletes(self):
        source, derived = self.rescored()

        def run(name, *, answer=None, yes=False, cascade=False):
            out = io.StringIO()
            with contextlib.chdir(self.root), contextlib.redirect_stdout(out), \
                    patch.object(command.sys.stdin, "isatty", return_value=answer is not None, create=True), \
                    patch("builtins.input", return_value=answer):
                try:
                    command.run_delete(Namespace(flow_id="support", run=name, cascade=cascade, yes=yes))
                except SystemExit as exc:
                    return str(exc.code)
            return out.getvalue()

        self.assertIn("--cascade", run(source, yes=True))
        self.assertIn("--yes", run(derived))
        self.assertIn("지우지 않았습니다", run(derived, answer=""))
        self.assertIn("없습니다", run("unknown", yes=True))
        self.assertEqual(len(self.keys()), 2)
        self.assertIn("1개를 지웠습니다", run(derived, answer="y"))
        self.assertIn("1개를 지웠습니다", run(source, yes=True))
        with contextlib.chdir(self.root), contextlib.redirect_stdout(io.StringIO()) as out:
            command.run_list(Namespace(flow_id="support"))
        self.assertIn("저장된 평가 기록이 없습니다", out.getvalue())


if __name__ == "__main__":
    unittest.main()
