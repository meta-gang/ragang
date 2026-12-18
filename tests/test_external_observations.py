import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import websockets

from ragang.cli_script.observe import _lines, _load_metrics
from ragang.comparison import compare_runs, summarize_run
from ragang.core.bases.datas.performance import Performance
from ragang.core.network.socket_server import main as serve
from ragang.core.utils.cli import get_history
from ragang.metrics.builtin.e2e.llm_based import AnswerAbstentionMetric
from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric, QueryTermCoverageMetric
from ragang.observations import append_observation, ObservationError, ObservationEvaluator

DEMO = Path(__file__).resolve().parents[1] / 'examples' / 'observed_support'
EVENTS = [json.loads(line) for line in (DEMO / 'requests.jsonl').read_text(encoding='utf-8').splitlines()]
CLI = [sys.executable, '-c', 'from ragang.cli_script.entry import main; main()']


def results(state):
    return {p['_Performance__metric']: (p['_Performance__score'], (p['_Performance__failure'] or {}).get('type'))
            for p in state['snapshots']['observed'][0]['performances']}


class ExternalObservationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.worker = ObservationEvaluator('support', _load_metrics(DEMO / 'metrics.py'), project_root=self.root)

    def history(self):
        return list(get_history('support', project_root=self.root).values())

    def test_missing_and_failed_observations_keep_the_measured_metric_identity(self):
        class Judge:
            def request(self, prompt, query):
                if "malformed" in query:
                    return {"text": "{}"}
                if "unavailable" in query:
                    raise RuntimeError("unavailable")
                return {"text": json.dumps({"sufficient": True} if '"sufficient"' in prompt else {"abstained": False})}

        metrics = [ContextSufficiencyMetric(["observed.query", "observed.ret_docs"], llm_adapter=Judge()),
                   AnswerAbstentionMetric(["observed.query", "observed.gen"], llm_adapter=Judge()),
                   QueryTermCoverageMetric(["observed.query", "observed.ret_docs"], tokenizer="regex")]
        worker = ObservationEvaluator("support", metrics, project_root=self.root)
        for key in ("measured", "malformed", "missing", "unavailable"):
            event = dict(EVENTS[0], request_id=key, query=key)
            if key == "missing":
                del event["documents"], event["answer"]
            worker.record(event)
        run, = self.history()

        def records(request):
            return run[request]["snapshots"]["observed"][0]["performances"]

        def identities(request):
            return [tuple(p["_Performance__" + field] for field in ("metric", "unit", "direction", "metric_version"))
                    for p in records(request)]

        expected = [("Context Sufficiency", "binary", "higher", "2"), ("Answer Abstention", "binary", None, "1"),
                    ("Query Term Coverage", "%", "higher", "3")]
        for key in run:
            self.assertEqual(identities(key), expected)
        for key, reason in (("missing", "insufficient_input"), ("malformed", "invalid_judge_output"),
                            ("unavailable", "judge_adapter_error")):
            for performance in records(key)[:2]:
                self.assertIsNone(performance["_Performance__score"])
                self.assertEqual(performance["_Performance__failure"]["type"], reason)

    def test_deployment_regression_with_identical_lexical_score_and_distinct_failure_states(self):
        for event in EVENTS:
            self.assertTrue(self.worker.record(event))
        baseline, candidate = self.history()
        correct, wrong = results(baseline['r-001']), results(candidate['r-002'])
        report = compare_runs(baseline, candidate)
        self.assertEqual(report['configuration']['scope'], 'observation_evaluators')
        self.assertEqual(report['pairing']['paired_query_count'], 1)
        deltas = {m['metric']: m['delta'] for m in report['metrics']}
        self.assertEqual((deltas['refund_window'], deltas['Jaccard Similarity Metric']), (-1, 0))
        self.assertEqual(correct['Jaccard Similarity Metric'], (75, None))
        self.assertEqual(wrong['Jaccard Similarity Metric'], correct['Jaccard Similarity Metric'])
        self.assertEqual(correct['refund_window'], (1, None))
        self.assertEqual(wrong['refund_window'], (0, None))
        self.assertEqual(results(candidate['r-003'])['refund_window'], (None, 'insufficient_input'))
        self.assertEqual(results(candidate['r-004'])['resolution_allowed'], (None, 'external_check_error'))
        self.assertEqual(summarize_run(candidate)['execution_health'], {'attempted': 3, 'succeeded': 2, 'failed': 1, 'unknown': 0})
        self.assertIsNone(summarize_run(candidate)['latency_mean'])
        state = candidate['r-002']
        self.assertEqual(state['execution_trace'], [])
        self.assertEqual(state['snapshots']['observed'][0]['data']['sources'], [{'source_id': 'refund-kr', 'version': 'v3'}])

    def test_same_id_replayed_by_concurrent_workers_evaluates_once_and_preserves_conflicts(self):
        with patch.object(self.worker, '_evaluate', wraps=self.worker._evaluate) as evaluated:
            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(sorted(pool.map(self.worker.record, [EVENTS[0], EVENTS[0]])), [False, True])
            self.assertEqual(evaluated.call_count, 1)
        restarted = ObservationEvaluator('support', _load_metrics(DEMO / 'metrics.py'), project_root=self.root)
        self.assertFalse(restarted.record(dict(EVENTS[0], observed_at='2026-01-01T12:00:00+09:00')))
        with self.assertRaises(ObservationError):
            restarted.record(dict(EVENTS[0], answer='changed'))
        self.assertEqual(self.history()[0]['r-001']['gen'], EVENTS[0]['answer'])
        changed = ObservationEvaluator('support', [JaccardSimilarityMetric(['observed.query', 'observed.ret_docs'])],
                                       project_root=self.root)
        self.assertTrue(changed.record(EVENTS[0]))
        self.assertEqual(len(self.history()), 2)

    def test_real_empty_retrieval_and_unrecorded_retrieval_are_distinguishable(self):
        self.worker.record(dict(EVENTS[0], documents=[]))
        self.worker.record({k: v for k, v in dict(EVENTS[0], request_id='absent').items() if k != 'documents'})
        empty, absent = self.history()[0].values()
        self.assertEqual(results(empty)['current_policy'], (0, None))
        self.assertEqual(results(absent)['current_policy'], (None, 'insufficient_input'))
        self.assertEqual(results(empty)['Jaccard Similarity Metric'], (None, 'insufficient_input'))
        self.assertEqual(results(absent)['Jaccard Similarity Metric'], (None, 'insufficient_input'))
        self.assertNotIn('ret_docs', absent['snapshots']['observed'][0]['data'])

    def test_evaluator_exception_and_invalid_score_never_become_zero(self):
        original = self.worker.metrics[2]
        with patch.object(original, 'evaluate', side_effect=RuntimeError('offline grader unavailable')):
            self.worker.record(EVENTS[0])
        self.assertEqual(results(self.history()[0]['r-001'])['refund_window'], (None, 'RuntimeError'))
        with patch.object(original, 'evaluate', return_value=Performance(score=float('nan'))):
            self.worker.record(EVENTS[1])
        self.assertEqual(results(self.history()[1]['r-002'])['refund_window'], (None, 'ValueError'))

    def test_capture_and_batch_import_continue_after_a_malformed_line_and_replay(self):
        path = self.root / 'inbox' / 'requests.jsonl'
        append_observation(path, **EVENTS[0])
        with path.open('ab') as f:
            f.write(b'{invalid}\n')
        append_observation(path, **EVENTS[1])
        cmd = CLI + ['observe', '-F', 'support', '--input', str(path), '--metrics', str(DEMO / 'metrics.py')]
        for expected in ['2 saved, 0 already recorded', '0 saved, 2 already recorded']:
            imported = subprocess.run(cmd, cwd=self.root, capture_output=True, text=True, timeout=20)
            self.assertEqual(imported.returncode, 1)
            self.assertIn(expected, imported.stdout)
            self.assertIn('Line 2 rejected', imported.stderr)
        self.assertEqual(len(self.history()), 2)
        with self.assertRaises(ObservationError):
            self.worker.record(dict(EVENTS[0], answer='\ud800'))
        with self.assertRaises(ValueError):
            ObservationEvaluator('../bad', self.worker.metrics, project_root=self.root)

    def test_follow_waits_for_newline_and_drains_renamed_input(self):
        path = self.root / 'live.jsonl'
        path.write_bytes(b'first')
        stream = _lines(path, True)
        self.addCleanup(stream.close)
        def finish_line(_):
            with path.open('ab') as file:
                file.write(b' line\n')
        with patch('ragang.cli_script.observe.time.sleep', finish_line):
            self.assertEqual(next(stream), (1, b'first line\n'))
        def rotate(_):
            with path.open('ab') as file:
                file.write(b'last line\n')
            path.rename(self.root / 'old.jsonl')
            path.write_bytes(b'new file\n')
        with patch('ragang.cli_script.observe.time.sleep', rotate):
            self.assertEqual(next(stream), (2, b'last line\n'))
            self.assertEqual(next(stream), (1, b'new file\n'))

    def test_capture_separates_new_events_from_a_missing_newline_or_partial_record(self):
        path = self.root / 'capture.jsonl'
        for tail in (json.dumps(EVENTS[0]).encode(), b'{"partial":'):
            path.write_bytes(tail)
            append_observation(path, **EVENTS[1])
            lines = path.read_bytes().splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[0], tail)
            self.assertEqual(json.loads(lines[1])['request_id'], EVENTS[1]['request_id'])

    def test_replay_reads_one_history_snapshot_and_observes_other_writers_and_removal(self):
        self.worker = ObservationEvaluator('support', self.worker.metrics, project_root=self.root, storage='json')
        for event in EVENTS:
            self.worker.record(event)
        restarted = ObservationEvaluator('support', _load_metrics(DEMO / 'metrics.py'), project_root=self.root, storage='json')
        with patch('ragang.observations.get_history', wraps=get_history) as read:
            self.assertEqual([restarted.record(event) for event in EVENTS], [False] * len(EVENTS))
            self.assertEqual(read.call_count, 1)
        extra = dict(EVENTS[0], request_id='other-writer')
        self.assertTrue(self.worker.record(extra))
        with patch('ragang.observations.get_history', wraps=get_history) as read:
            self.assertFalse(restarted.record(extra))
            self.assertEqual(read.call_count, 1)
        (self.root / 'history' / 'support.json').unlink()
        self.assertTrue(restarted.record(EVENTS[0]))

    def test_indexed_storage_extends_existing_run_and_keeps_legacy_records_readable(self):
        original = ObservationEvaluator('support', self.worker.metrics, project_root=self.root, storage='json')
        original.record(EVENTS[0])
        legacy = self.root / 'history' / 'support.json'
        before = legacy.read_bytes()
        worker = ObservationEvaluator('support', self.worker.metrics, project_root=self.root, storage='sqlite')
        self.assertFalse(worker.record(EVENTS[0]))
        with self.assertRaises(ObservationError):
            worker.record(dict(EVENTS[0], answer='conflict'))
        self.assertTrue(worker.record(dict(EVENTS[0], request_id='new')))
        self.assertFalse(self.worker.record(dict(EVENTS[0], request_id='new')))
        with self.assertRaises(ObservationError):
            worker.record(dict(EVENTS[0], request_id='new', answer='conflict'))
        self.assertEqual(legacy.read_bytes(), before)
        self.assertEqual([list(run) for run in self.history()], [['r-001', 'new']])
        self.assertTrue(self.worker.record(EVENTS[1]))
        self.assertEqual(len(self.history()), 2)
        self.assertEqual(legacy.read_bytes(), before)

    def test_failed_sqlite_write_can_be_retried_without_a_partial_result(self):
        real_dumps = json.dumps
        def serialize(value, **kwargs):
            if isinstance(value, dict) and 'snapshots' in value:
                raise ValueError('serialization failed')
            return real_dumps(value, **kwargs)
        with patch('ragang.observations.json.dumps', side_effect=serialize):
            with self.assertRaisesRegex(ValueError, 'serialization failed'):
                self.worker.record(EVENTS[0])
        self.assertEqual(self.history(), [])
        self.assertTrue(self.worker.record(EVENTS[0]))
        self.assertFalse(self.worker.record(EVENTS[0]))

    def test_refund_decision_covers_negation_preserves_unknown_conditions_and_versions_the_rule(self):
        rule = self.worker.metrics[2]
        for answer, expected in [
            ('구매 후 30일 이내에 환불할 수 있습니다.', 1),
            ('구매일로부터 030일 이내에는 환불할 수 있습니다.', 1),
            ('구매 후 90일 이내에 환불할 수 있습니다.', 0),
            ('구매 후 30일 이내에 환불할 수 없습니다.', 0),
            ('구매 후 30일 이내에 환불할 수 있습니다. 예외는 상담원에게 문의하세요.', None),
        ]:
            with self.subTest(answer=answer):
                result = rule.evaluate(answer)
                self.assertEqual(result.score, expected)
                self.assertEqual(result.did_eval, expected is not None)
        self.assertEqual({r.rubric_version for r in self.worker.metrics[1:]}, {'refund-demo-v2'})


class LiveObservationTests(unittest.IsolatedAsyncioTestCase):
    async def test_consumer_persists_with_dashboard_closed_then_refreshes_a_subscribed_client(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'requests.jsonl'
            process = await asyncio.create_subprocess_exec(
                *CLI, 'observe', '-F', 'support', '--input', str(path), '--metrics', str(DEMO / 'metrics.py'), '--follow',
                cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            server = None
            try:
                append_observation(path, **EVENTS[0])
                async with asyncio.timeout(15):
                    while not get_history('support', project_root=root):
                        await asyncio.sleep(0.05)
                with socket.socket() as available:
                    available.bind(('127.0.0.1', 0))
                    port = available.getsockname()[1]
                ready = asyncio.Event()
                server = asyncio.create_task(serve(root, 'support', '127.0.0.1', port, on_ready=ready.set, history_only=True))
                await asyncio.wait_for(ready.wait(), 5)
                async with websockets.connect(f'ws://127.0.0.1:{port}') as client:
                    await client.send(json.dumps({'topic': 'subscribe', 'topics': ['history']}))
                    await client.send(json.dumps({'topic': 'start!'}))
                    first = json.loads(await asyncio.wait_for(client.recv(), 5))
                    self.assertEqual(len(first['history']), 1)
                    key = next(iter(first['history']))
                    self.assertEqual(first['run_started_at'][key], first['history'][key]['r-001']['run_metadata']['started_at'])
                    append_observation(path, **EVENTS[1])
                    # Live changes arrive as partial messages that hold only the new or changed runs.
                    latest = dict(first['history'])
                    async with asyncio.timeout(8):
                        while True:
                            update = json.loads(await client.recv())
                            self.assertIs(update.get('partial'), True)
                            self.assertNotIn(key, update['history'])
                            latest.update(update['history'])
                            if len(latest) == 2:
                                break
                    self.assertEqual(results(list(latest.values())[1]['r-002'])['refund_window'], (0, None))
                    await client.send(json.dumps({'topic': 'test-query', 'request_id': 'ui-click', 'query': 'unused'}))
                    async with asyncio.timeout(4):
                        while (reply := json.loads(await client.recv()))['topic'] != 'error':
                            pass
                    self.assertEqual(reply['request_id'], 'ui-click')
            finally:
                if server:
                    server.cancel()
                    await asyncio.gather(server, return_exceptions=True)
                if process.returncode is None:
                    process.terminate()
                await process.communicate()
