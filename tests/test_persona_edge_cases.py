"""Regressions found by the 2026-12-18 persona round (Windows files, re-running init, live dashboards)."""

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from ragang.calibration import LoopbackJudge, normalize_endpoint
from ragang.calibration import run as run_calibration
from ragang.cli_script import observe
from ragang.cli_script.compare.main import _print_report, _select_runs
from ragang.cli_script.entry import run_command
from ragang.cli_script.init.main import run as run_init
from ragang.comparison import compare_runs
from ragang.core.network.runner import Runner
from ragang.core.utils.cli import read_queries
from ragang.observations import ObservationEvaluator
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.toolkits.selection import Selection

CLI = [sys.executable, '-c', 'from ragang.cli_script.entry import main; main()']
BOM = b'\xef\xbb\xbf'
LABEL = {"request_id": "a", "query": "정산서 기한은?", "documents": ["귀임 후 7영업일 이내에 제출한다."],
         "answerable": True, "answer": "7영업일 이내입니다.", "abstained": False, "answer_correct": True}


class InitTests(unittest.TestCase):
    def test_rerunning_init_keeps_edited_project_files_unless_forced(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'project'
            run_init(Namespace(path=str(target), force=False))
            manager = target / 'manager.py'
            original = manager.read_text(encoding='utf-8')
            # Re-running over an unchanged project copies nothing new and succeeds.
            run_init(Namespace(path=str(target), force=False))
            manager.write_text(original + '# my change\n', encoding='utf-8')
            with self.assertRaises(SystemExit) as stopped:
                run_init(Namespace(path=str(target), force=False))
            self.assertIn('manager.py', str(stopped.exception.code))
            self.assertIn('--force', str(stopped.exception.code))
            self.assertTrue(manager.read_text(encoding='utf-8').endswith('# my change\n'))
            run_init(Namespace(path=str(target), force=True))
            self.assertEqual(manager.read_text(encoding='utf-8'), original)


class QueryFileTests(unittest.TestCase):
    def read(self, data: bytes, name='q.txt', **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / name
            path.write_bytes(data)
            return read_queries(path, **kwargs)

    def test_windows_byte_order_mark_is_not_part_of_the_first_question(self):
        self.assertEqual(self.read(BOM + '첫 질문\r\n둘째 질문\r\n'.encode()), ['첫 질문', '둘째 질문'])

    def test_legacy_korean_encoding_and_broken_json_are_reported_without_traceback(self):
        with self.assertRaisesRegex(ValueError, 'not UTF-8'):
            self.read('가나다\n'.encode('cp949'))
        with self.assertRaisesRegex(ValueError, 'not valid JSON'):
            self.read(b'{bad', name='q.json', generated=True)

    def test_line_separators_inside_a_question_do_not_split_it(self):
        self.assertEqual(self.read('하나\u2028계속\n'.encode()), ['하나\u2028계속'])


class CalibrateTests(unittest.TestCase):
    def args(self, root, **values):
        return Namespace(**{"endpoint": "http://127.0.0.1:9/v1", "model": "m", "case_ids": False,
                            "grounding_rubric": "default", "group_intervals": False, "output": None, **values,
                            "input": values.get("input", root / "labels.jsonl")})

    def test_unwritable_report_path_stops_before_any_judgment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'labels.jsonl').write_text(json.dumps(LABEL) + '\n', encoding='utf-8')
            with patch('ragang.calibration.calibrate') as calibrate, self.assertRaises(SystemExit) as stopped:
                run_calibration(self.args(root, output=root / 'missing' / 'report.json'))
            calibrate.assert_not_called()
            self.assertIn('Cannot write the report', str(stopped.exception.code))

    def test_labels_with_byte_order_mark_are_read_and_unknown_fields_are_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            label = dict(LABEL)
            label['answer_corect'] = label.pop('answer_correct')
            (root / 'labels.jsonl').write_bytes(BOM + json.dumps(label).encode() + b'\n')
            report = {"outcomes": {"x": {"measured": 1}}, "unmeasured_judgments": {}}
            stderr = io.StringIO()
            with patch('ragang.calibration.calibrate', return_value=report) as calibrate, \
                    contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                run_calibration(self.args(root))
            self.assertEqual(calibrate.call_args.args[0][0]['request_id'], 'a')
            self.assertIn('answer_corect', stderr.getvalue())

    def test_invalid_label_rows_and_missing_files_are_one_line_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(SystemExit, 'not found'):
                run_calibration(self.args(root))
            (root / 'labels.jsonl').write_text('', encoding='utf-8')
            with self.assertRaisesRegex(SystemExit, 'No labeled requests'):
                run_calibration(self.args(root))
            (root / 'labels.jsonl').write_bytes('가'.encode('cp949'))
            with self.assertRaisesRegex(SystemExit, 'not UTF-8'):
                run_calibration(self.args(root))


class EndpointTests(unittest.TestCase):
    def test_pasted_spaces_and_completion_paths_are_removed(self):
        for pasted in (' http://127.0.0.1:8080/v1', 'http://127.0.0.1:8080/v1 \n', 'http://127.0.0.1:8080/v1/',
                       'http://127.0.0.1:8080/v1/chat/completions'):
            with self.subTest(pasted=pasted):
                self.assertEqual(normalize_endpoint(pasted), 'http://127.0.0.1:8080/v1')
                self.assertEqual(Selection.parse({"metrics": [], "endpoint": pasted}).endpoint,
                                 'http://127.0.0.1:8080/v1')
                with LoopbackJudge(pasted, 'm') as judge:
                    self.assertEqual(judge.url, 'http://127.0.0.1:8080/v1/chat/completions')


class ObserveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, self.cwd)

    def args(self, **values):
        return Namespace(**{"flow_id": "f", "input": str(self.root / "in.jsonl"), "follow": False, "metrics": None,
                            "storage": "auto", **values})

    def event(self, request_id):
        return json.dumps({"request_id": request_id, "release": "v1", "query": "숙박비 상한은?", "answer": "10만원",
                           "documents": ["숙박비 상한은 10만원이다."]}, ensure_ascii=False).encode()

    def test_byte_order_mark_and_legacy_encoding(self):
        (self.root / 'in.jsonl').write_bytes(BOM + self.event('r1') + b'\n' + '{"query": "가"}'.encode('cp949') + b'\n')
        stderr, stdout = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stdout), self.assertRaises(SystemExit):
            observe.run(self.args())
        self.assertIn('1 saved', stdout.getvalue())
        self.assertIn('Line 2 rejected (not UTF-8 text', stderr.getvalue())

    def test_unusable_input_and_metrics_files_are_one_line_errors(self):
        with self.assertRaisesRegex(SystemExit, 'Observation file not found'):
            observe.run(self.args())
        with self.assertRaisesRegex(SystemExit, 'Observation file not found'):
            observe.run(self.args(input=str(self.root)))
        (self.root / 'in.jsonl').write_bytes(self.event('r1') + b'\n')
        cases = {'missing.py': 'not found', 'none.py': 'returned NoneType', 'nothing.py': 'define a function metrics',
                 'empty.py': 'Supply observation metrics'}
        (self.root / 'none.py').write_text('def metrics():\n    return None\n', encoding='utf-8')
        (self.root / 'nothing.py').write_text('x = 1\n', encoding='utf-8')
        (self.root / 'empty.py').write_text('def metrics():\n    return []\n', encoding='utf-8')
        for name, message in cases.items():
            with self.subTest(name=name), self.assertRaisesRegex(SystemExit, message):
                observe.run(self.args(metrics=str(self.root / name)))

    def test_ctrl_c_prints_the_summary_and_keeps_saved_requests(self):
        (self.root / 'in.jsonl').write_bytes(self.event('r1') + b'\n' + self.event('r2') + b'\n')
        original = ObservationEvaluator.record
        calls = []

        def record(worker, event, **kwargs):
            calls.append(event['request_id'])
            if len(calls) == 2:
                raise KeyboardInterrupt
            return original(worker, event, **kwargs)

        stdout = io.StringIO()
        with patch.object(ObservationEvaluator, 'record', record), contextlib.redirect_stdout(stdout), \
                self.assertRaises(SystemExit) as stopped:
            observe.run(self.args())
        self.assertEqual(stopped.exception.code, 130)
        self.assertIn('1 saved', stdout.getvalue())

    def test_release_spaces_do_not_create_a_lookalike_run(self):
        worker = ObservationEvaluator('f', [JaccardSimilarityMetric(['observed.query', 'observed.ret_docs'])],
                                      project_root=self.root)
        base = {"query": "q", "answer": "a", "documents": ["d"]}
        self.assertTrue(worker.record({**base, "request_id": "r1", "release": "v1"}))
        self.assertTrue(worker.record({**base, "request_id": "r2", "release": "v1 "}))
        from ragang.core.utils.cli import get_history
        self.assertEqual(len(get_history('f', project_root=self.root)), 1)


def _state(query, score, *, source=None, metric="Jaccard"):
    metadata = {"started_at": "2026-12-18T00:00:00+00:00"}
    if source:
        metadata["evaluation_source"] = source
    return {"query": query, "snapshots": {}, "run_metadata": metadata, "performances": [
        {"metric": metric, "unit": "%", "score": score, "did_eval": True, "failure": None}]}


class CompareTests(unittest.TestCase):
    def test_default_comparison_skips_a_rescore_of_the_same_answers(self):
        history = {
            "261218000000000000-a": {"1": _state("q", 10)},
            "261218000100000000-b": {"1": _state("q", 20)},
            "261218000200000000-c": {"1": _state("q", 20, source="261218000100000000-b")},
        }
        for states, minute in zip(history.values(), range(3)):
            for state in states.values():
                state["run_metadata"]["started_at"] = f"2026-12-18T00:0{minute}:00+00:00"
        self.assertEqual(_select_runs(history, None, None), ("261218000000000000-a", "261218000200000000-c"))
        only_source = {key: history[key] for key in list(history)[1:]}
        self.assertEqual(_select_runs(only_source, None, None), tuple(only_source))

    def test_a_metric_that_a_run_never_attempted_is_not_called_unevaluated(self):
        baseline = {"1": _state("q", 10)}
        candidate = {"1": {**_state("q", 10), "performances": _state("q", 10)["performances"] + [
            {"metric": "Faithfulness", "unit": "ratio", "score": 1.0, "did_eval": True, "failure": None}]}}
        report = compare_runs(baseline, candidate)
        faithfulness = next(m for m in report["metrics"] if m["metric"] == "Faithfulness")
        self.assertEqual(faithfulness["paired"]["not_evaluated"], {"baseline": 0, "candidate": 0})
        self.assertEqual(faithfulness["paired"]["not_recorded"], {"baseline": 1, "candidate": 0})
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            _print_report(report, baseline_label="a", candidate_label="b")
        self.assertIn("이 지표 기록 없음: 기준 실행 1개, 비교 실행 0개", output.getvalue())
        self.assertNotIn("미평가", output.getvalue())

    def test_identical_scores_are_reported_as_no_difference(self):
        states = {str(i): _state(f"q{i}", 10 + i) for i in range(6)}
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            _print_report(compare_runs(states, states), baseline_label="a", candidate_label="a")
        self.assertIn("모든 질문에서 차이 없음", output.getvalue())


class EntryTests(unittest.TestCase):
    def test_usage_mistakes_and_ctrl_c_are_short_messages(self):
        def fail(error):
            def command(args):
                raise error
            return Namespace(func=command)

        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as stopped:
            run_command(fail(ValueError("History run not found: x")))
        self.assertEqual(stopped.exception.code, 1)
        self.assertIn("Error: History run not found: x", stderr.getvalue())
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            run_command(fail(KeyboardInterrupt()))
        self.assertEqual(stopped.exception.code, 130)
        # Programming errors keep their traceback.
        with self.assertRaises(TypeError):
            run_command(fail(TypeError("bug")))

    def test_a_metric_needing_an_uninstalled_extra_names_the_extra(self):
        def fail(error):
            def command(args):
                raise error
            return Namespace(func=command)

        def raised_from(message, module):
            try:
                try:
                    raise ModuleNotFoundError(f"No module named '{module}'", name=module)
                except ImportError as cause:
                    raise ImportError(message) from cause
            except ImportError as error:
                return error

        cases = [
            (raised_from("Install ragang[ir] to use RankedRetrievalMetric", "ir_measures"), "ragang[ir]", None),
            (ModuleNotFoundError("No module named 'ragas'", name="ragas"), "No module named 'ragas'",
             'pip install "ragang[ragas]"'),
            (ModuleNotFoundError("No module named 'refchecker.base'", name="refchecker.base"), "refchecker",
             'pip install "ragang[ragchecker]"'),
            (ModuleNotFoundError("No module named 'my_metrics'", name="my_metrics"), "my_metrics", None),
        ]
        for error, shown, hint in cases:
            stderr = io.StringIO()
            with self.subTest(error=str(error)), contextlib.redirect_stderr(stderr), \
                    self.assertRaises(SystemExit) as stopped:
                run_command(fail(error))
            self.assertEqual(stopped.exception.code, 1)
            self.assertIn(shown, stderr.getvalue())
            self.assertNotIn("Traceback", stderr.getvalue())
            self.assertEqual(stderr.getvalue().count("pip install"), int(hint is not None))
            if hint:
                self.assertIn(hint, stderr.getvalue())

    def test_observe_with_a_metrics_file_needing_a_missing_extra_has_no_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "in.jsonl").write_text('{"request_id": "r1", "query": "q", "answer": "a"}\n', encoding="utf-8")
            Path(tmp, "metrics.py").write_text(
                "from ragang.metrics.builtin.retriever.ranking import RankedRetrievalMetric\n"
                "def metrics():\n"
                "    return [RankedRetrievalMetric(['observed.sample_id', 'observed.documents'], qrels={}, measure='Recall', k=3)]\n",
                encoding="utf-8")
            # Hide ir_measures as if ragang[ir] were not installed.
            code = ("import sys; sys.modules['ir_measures'] = None; "
                    "sys.argv = ['ragang', 'observe', '-F', 'f', '--input', 'in.jsonl', '--metrics', 'metrics.py']; "
                    "from ragang.cli_script.entry import main; main()")
            result = subprocess.run([sys.executable, "-c", code], cwd=tmp, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Install ragang[ir] to use RankedRetrievalMetric", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_cli_has_no_traceback_for_a_missing_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(CLI[:2] + [CLI[2].replace('main()', 'import sys; sys.argv=["ragang","compare","-F","f","--baseline","x","--candidate","y"]; main()')],
                                    cwd=tmp, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)


class DashboardTests(unittest.TestCase):
    def runner(self, root):
        replies, broadcasts = [], []

        class Handler:
            subscribers = {"history": {object()}}

            async def send(self, ws, topic, payload):
                replies.append((topic, payload))

            async def broadcast(self, topic, payload):
                broadcasts.append((topic, payload))

        return Runner(Handler(), None, "f", history_root=root), replies, broadcasts

    def test_live_updates_send_only_changed_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner, _, broadcasts = self.runner(Path(tmp))
            history = {"a": {"1": _state("q", 1)}, "b": {"1": _state("q", 2)}}
            with patch("ragang.core.network.runner.get_history", side_effect=lambda *a, **k: json.loads(json.dumps(history))):
                asyncio.run(runner._start_react({}, None))
                self.assertEqual(set(broadcasts[-1][1]["history"]), {"a", "b"})
                self.assertNotIn("partial", broadcasts[-1][1])
                history["c"] = {"1": _state("q", 3)}
                del history["a"]
                asyncio.run(runner._start_react({}, None, changes_only=True))
                self.assertEqual((set(broadcasts[-1][1]["history"]), broadcasts[-1][1]["removed"],
                                  broadcasts[-1][1]["partial"]), ({"c"}, ["a"], True))
                count = len(broadcasts)
                asyncio.run(runner._start_react({}, None, changes_only=True))
                self.assertEqual(len(broadcasts), count)
                # A live feed that grows one run sends only its new request.
                history["b"]["2"] = _state("q2", 5)
                asyncio.run(runner._start_react({}, None, changes_only=True))
                update = broadcasts[-1][1]
                self.assertEqual((update["history"], update["patched"], update["removed"]),
                                 ({"b": {"2": history["b"]["2"]}}, ["b"], []))
                self.assertEqual(update["run_started_at"], {"b": "2026-12-18T00:00:00+00:00"})
                # A request from a tab still receives the full history.
                asyncio.run(runner._start_react({}, None))
                self.assertEqual({key: len(states) for key, states in broadcasts[-1][1]["history"].items()},
                                 {"b": 2, "c": 1})

    def test_invalid_judge_address_message_is_not_redacted(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner, replies, _ = self.runner(Path(tmp))
            asyncio.run(runner.dispatch({"topic": "save-evaluator-selection", "selection": {
                "metrics": [], "endpoint": "http://10.0.0.1/v1"}}, object()))
            self.assertIn("http://127.0.0.1:8080/v1", replies[-1][1]["error"])

    def test_delete_during_this_dashboards_rescore_is_busy_at_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            runner, replies, _ = self.runner(Path(tmp))

            async def scenario():
                async with runner._replay_lock:
                    with patch("ragang.core.network.runner.delete_run") as delete:
                        await runner.dispatch({"topic": "delete-run", "history_key": "k"}, object())
                    delete.assert_not_called()

            asyncio.run(scenario())
            self.assertEqual(replies[-1][1]["code"], "busy")



class ProfileRootTests(unittest.TestCase):
    def test_project_root_given_as_a_string_loads_custom_criteria(self):
        from ragang.metrics.profiles import ProfileCheck
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "evaluation_profiles.json").write_text(json.dumps({"profiles": [{
                "id": "p", "version": "1", "name": {"en": "P", "ko": "P"},
                "criteria": [{"id": "c", "stage": "generator", "critical": True, "label": {"en": "C", "ko": "C"}}]}]}),
                encoding="utf-8")
            check = ProfileCheck(["observed.gen"], "p", "c", rubric_version="v1", project_root=tmp)
        self.assertEqual(check.evaluate(True).score, 1)


if __name__ == "__main__":
    unittest.main()
