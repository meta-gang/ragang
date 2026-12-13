const assert = require('node:assert/strict');
const test = require('node:test');
const { pageHarness, transport } = require('./request-harness.cjs');
const state = (requestId, runId) => ({
  query: '질문',
  gen: '답변',
  run_metadata: {
    request_id: requestId,
    run_id: runId,
    started_at: runId === 'old' ? '2026-10-25T10:00:00Z' : '2026-10-25T11:00:00Z',
  },
  execution_summary: { success: true, terminated: false },
  snapshots: {},
});

test('dashboard initially shows latest stored CLI history and pins that selection across foreign refreshes', () => {
  const link = transport();
  link.open();
  const page = pageHarness('Dashboard', link, []);
  page.render();
  link.receive({ topic: 'history', history: { older: { a: state(undefined, 'old') } } });
  assert.equal(page.render().selectedRun.runId, 'old');
  link.receive({
    topic: 'history',
    history: { older: { a: state(undefined, 'old') }, newer: { b: state('foreign', 'new') } },
  });
  assert.equal(page.render().selectedRun.runId, 'old');
  page.control('실행 선택').props.onChange({ target: { value: 'new' } });
  assert.equal(page.render().selectedRun.runId, 'new');
});

test('dashboard waits for the latest owned request and ignores a past batch when a newer query exists', () => {
  const link = transport();
  link.open();
  const batch = link.socket.startRequest('run-rag-file-query', { settings: { file_name: 'one.txt' } });
  link.receive({ topic: 'rag-result-data', request_id: batch.id, storage: { states: { a: state(batch.id, 'old') } } });
  const query = link.socket.startRequest('test-query', { query: 'newer' });
  const page = pageHarness('Dashboard', link, []);
  page.render();
  link.receive({ topic: 'history', history: { previous: { a: state(batch.id, 'old') } } });
  assert.equal(page.render(), undefined, 'late old history cannot replace the pending newer owned request');
  link.receive({
    topic: 'history',
    history: { previous: { a: state(batch.id, 'old') }, owned: { b: state(query.id, 'new') } },
  });
  assert.equal(page.render().selectedRun.runId, 'new');
});

test('explicit batch completion navigation selects the exact batch without choosing a foreign latest run', () => {
  const link = transport();
  link.open();
  const batch = link.socket.startRequest('run-rag-file-query', { settings: { file_name: 'one.txt' } });
  link.receive({
    topic: 'rag-result-data',
    request_id: batch.id,
    persisted: false,
    storage: { states: { a: state(batch.id, 'old') } },
  });
  const page = pageHarness('Dashboard', link, [], { requestId: batch.id });
  page.render();
  link.receive({
    topic: 'history',
    history: { owned: { a: state(batch.id, 'old') }, foreign: { b: state('foreign', 'new') } },
  });
  assert.equal(page.render().selectedRun.runId, 'old');
});

test('history-only dashboard follows a new release and preserves a deliberate selection', () => {
  const link = transport();
  link.open();
  const page = pageHarness('Dashboard', link, [], undefined, true);
  page.render();
  const older = { a: state(undefined, 'old') };
  link.receive({ topic: 'history', history: { older } });
  assert.equal(page.render().selectedRun.runId, 'old');
  link.receive({ topic: 'history', history: { older, newer: { b: state(undefined, 'new') } } });
  assert.equal(page.render().selectedRun.runId, 'new');
  assert.equal(page.render().baselineRun.runId, 'old');
  const latest = state(undefined, 'third');
  latest.run_metadata.started_at = '2026-10-25T12:00:00Z';
  link.receive({ topic: 'history', history: { older, newer: { b: state(undefined, 'new') }, latest: { c: latest } } });
  assert.equal(page.render().baselineRun.runId, 'new');
  page.control('비교 기준 실행').props.onChange({ target: { value: 'run:old' } });
  assert.equal(page.render().baselineRun.runId, 'old');
  page.control('비교 기준 실행').props.onChange({ target: { value: '' } });
  assert.equal(page.render().baselineRun, undefined);
  page.control('비교 기준 실행').props.onChange({ target: { value: 'auto' } });
  page.render().handleDotClick({ payload: { timestamp: 'old' } });
  assert.equal(page.render().selectedRun.runId, 'old');
  assert.equal(page.render().baselineRun, undefined);
});

test('adding a numerically smaller request ID to an old release cannot make it the latest run', () => {
  const link = transport();
  link.open();
  const page = pageHarness('Dashboard', link, [], undefined, true);
  page.render();
  const first = state(undefined, 'old'),
    candidate = state(undefined, 'new');
  const late = { ...first, run_metadata: { ...first.run_metadata, started_at: '2026-10-25T12:00:00Z' } };
  link.receive({
    topic: 'history',
    history: { a: { 100: first, 1: late }, b: { 2: candidate } },
    run_started_at: { a: first.run_metadata.started_at, b: candidate.run_metadata.started_at },
  });
  assert.equal(page.render().selectedRun.runId, 'new');
  assert.equal(page.render().baselineRun.runId, 'old');
});
