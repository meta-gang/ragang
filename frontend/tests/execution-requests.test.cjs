const assert = require('node:assert/strict');
const test = require('node:test');
const { loadTS } = require('./load-ts.cjs');
const { ExecutionRequests, requestStatusText } = loadTS('src/apis/executionRequests.ts');
const { transport, pageHarness } = require('./request-harness.cjs');
const state = (id, success = true) => ({
  query: '같은 질문',
  gen: 'answer',
  run_metadata: { request_id: id, run_id: `run-${id}` },
  execution_summary: { success, terminated: !success },
});

test('offline execution commands are never queued or replayed while safe read subscriptions recover', () => {
  const link = transport();
  assert.equal(link.socket.startRequest('test-query', { query: 'one' }), false);
  assert.equal(link.socket.send({ topic: 'test-query', request_id: 'arbitrary', query: 'one' }), false);
  link.socket.subscribe(['history']);
  link.socket.send({ topic: 'start!' });
  link.open();
  assert.equal(
    link.sent().some((message) => message.topic === 'test-query'),
    false,
  );
  const request = link.socket.startRequest('test-query', { query: 'one' });
  assert.ok(request);
  assert.equal(link.socket.startRequest('test-query', { query: 'double click' }), false);
  assert.match(link.sent().find((message) => message.topic === 'test-query').request_id, /^[a-f0-9-]{36}$/);
  link.connections.at(-1).close();
  link.timers.at(-1)();
  link.open();
  assert.equal(link.sent().filter((message) => message.topic === 'test-query').length, 1);
  assert.ok(link.sent().some((message) => message.topic === 'get-request-status' && message.request_id === request.id));
});

test('tracker survives an unmounted page and exact ID history restores terminal status in either arrival order', () => {
  for (const statusFirst of [true, false]) {
    const requests = new ExecutionRequests();
    requests.register('own', 'test-query', 'same');
    requests.connectionLost();
    const status = { topic: 'request-status', request_id: 'own', status: 'completed', query_ids: ['q'] };
    const history = { run: { q: state('own'), foreign: state('other') } };
    if (statusFirst) requests.accept(status);
    requests.acceptHistory(history);
    if (!statusFirst) requests.accept(status);
    const record = requests.get('own');
    assert.equal(record.status, 'completed');
    assert.equal(record.disconnected, false);
    assert.deepEqual(Object.keys(record.result.storage.states), ['q']);
    assert.equal(requests.accept({ topic: 'request-status', request_id: 'own', status: 'running' }), false);
    assert.equal(requests.accept({ topic: 'request-status', request_id: 'own', status: 'unknown' }), false);
  }
});

test('unknown and untagged events do not invent a result, and a stale owned request cannot take current ownership', () => {
  const requests = new ExecutionRequests();
  const first = requests.register('first', 'test-query', 'same');
  assert.equal(requests.accept({ topic: 'rag-result-data', storage: { states: { q: state('first') } } }), false);
  requests.accept({ topic: 'request-status', request_id: 'first', status: 'unknown' });
  assert.equal(requests.get('first').result, undefined);
  assert.match(requestStatusText(requests.get('first')), /단정하지 않습니다/);
  requests.register('second', 'test-query', 'same');
  requests.accept({ topic: 'rag-result-data', request_id: first.id, storage: { states: { old: state(first.id) } } });
  assert.equal(requests.current('query').id, 'second');
  assert.equal(requests.current('query').result, undefined);
  requests.acceptHistory({ legacy: { unknown: { query: 'same', execution_summary: { success: true } } } });
  assert.equal(requests.get('second').result, undefined);
});

test('persist failures keep the actual result and warning independently of request status', () => {
  const requests = new ExecutionRequests();
  requests.register('own', 'run-rag-file-query', 'one.txt');
  requests.accept({ topic: 'error', request_id: 'own', module: 'history', message: '저장하지 못함' });
  requests.accept({
    topic: 'rag-result-data',
    request_id: 'own',
    persisted: false,
    storage: { states: { q: state('own') } },
  });
  requests.accept({ topic: 'request-status', request_id: 'own', status: 'failed', persisted: false });
  const record = requests.get('own');
  assert.equal(record.result.persisted, false);
  assert.equal(record.persisted, false);
  assert.equal(record.warning, '저장하지 못함');
  assert.ok(record.result.storage.states.q);
  assert.equal(record.status, 'failed');
});

function startBatch(page) {
  page.render();
  page.link.receive({ topic: 'custom-query-files', files: ['한글.txt'] });
  page.render().setSelectedFileName('한글.txt');
  page.render().handleNextStep();
  const handler = page.render().handleNextStep;
  handler();
  handler();
  return page.link.socket.currentRequest('batch');
}

test('batch progress, error and navigation ignore another client even for the same question', () => {
  const link = transport();
  link.open();
  const page = pageHarness('Settings', link),
    request = startBatch(page);
  assert.ok(request);
  assert.equal(link.sent().filter((message) => message.topic === 'run-rag-file-query').length, 1);
  link.receive({ topic: 'rag-on', request_id: 'foreign', 'query-num': 100 });
  link.receive({ topic: 'ended-query', request_id: 'foreign', 'end-query': 'foreign' });
  link.receive({ topic: 'error', request_id: 'foreign', message: '타인 실패' });
  link.receive({ topic: 'rag-result-data', request_id: 'foreign', storage: { states: { q: state('foreign') } } });
  assert.equal(page.render().totalQueries, 0);
  assert.equal(page.navigations.length, 0);
  assert.doesNotMatch(page.render().error, /타인 실패/);
  link.receive({ topic: 'rag-on', request_id: request.id, 'query-num': 2 });
  link.receive({ topic: 'ended-query', request_id: request.id, 'end-query': 'one' });
  link.receive({ topic: 'ended-query', request_id: request.id, 'end-query': 'one' });
  assert.equal(page.render().progress, 50);
  link.receive({ topic: 'request-status', request_id: request.id, status: 'completed' });
  assert.equal(page.navigations.length, 0);
  assert.equal(page.render().recoveryNeeded, true);
  link.receive({ topic: 'history', history: { finished: { q: state(request.id) } } });
  page.render();
  assert.deepEqual(page.navigations, ['/dashboard']);
  link.receive({ topic: 'rag-result-data', request_id: request.id, storage: { states: { q: state(request.id) } } });
  page.render();
  assert.equal(page.navigations.length, 1);
});

test('batch results received while unmounted are restored on return without replay and navigate once', () => {
  const link = transport();
  link.open();
  const initial = pageHarness('Settings', link),
    request = startBatch(initial);
  // The same transport outlives either page instance. No execution listener is needed to preserve this result.
  initial.unmount();
  link.receive({ topic: 'rag-result-data', request_id: request.id, storage: { states: { q: state(request.id) } } });
  const returned = pageHarness('Settings', link);
  returned.render();
  assert.deepEqual(returned.navigations, ['/dashboard']);
  const again = pageHarness('Settings', link);
  again.render();
  assert.equal(again.navigations.length, 0);
  assert.equal(link.sent().filter((message) => message.topic === 'run-rag-file-query').length, 1);
});

test('reset during an active query does not orphan its ownership or allow a second execution', () => {
  const link = transport();
  link.open();
  const page = pageHarness('TestQuery', link);
  page.render();
  page.send();
  const id = link.socket.currentRequest('query').id;
  page.render().handleReset();
  assert.equal(link.socket.currentRequest('query').id, id);
  page.send('another');
  assert.equal(link.sent().filter((message) => message.topic === 'test-query').length, 1);
});

test('live result failures and following runner error are preserved before the final status reply', () => {
  const requests = new ExecutionRequests();
  requests.register('own', 'test-query', 'same');
  requests.accept({ topic: 'rag-result-data', request_id: 'own', storage: { states: { q: state('own', false) } } });
  assert.equal(requests.get('own').status, 'failed');
  requests.accept({ topic: 'error', request_id: 'own', message: '모듈 실행 오류의 구체적인 사유' });
  assert.equal(requests.get('own').error, '모듈 실행 오류의 구체적인 사유');
  requests.connectionLost();
  assert.equal(requests.recoverable().length, 1);
  requests.accept({ topic: 'request-status', request_id: 'own', status: 'failed' });
  assert.equal(requests.get('own').disconnected, false);
  assert.equal(requests.get('own').serverStatusConfirmed, true);
  assert.equal(requests.recoverable().length, 0);
});

test('a terminal result still queries status on reconnect until the server confirms final processing', () => {
  const link = transport();
  link.open();
  const request = link.socket.startRequest('test-query', { query: 'same' });
  link.receive({ topic: 'rag-result-data', request_id: request.id, storage: { states: { q: state(request.id) } } });
  assert.equal(link.socket.getRequest(request.id).status, 'completed');
  link.connections.at(-1).close();
  link.timers.at(-1)();
  link.open();
  assert.equal(
    link.sent().some((message) => message.topic === 'get-request-status' && message.request_id === request.id),
    true,
  );
  link.receive({ topic: 'request-status', request_id: request.id, status: 'failed', persisted: false });
  const record = link.socket.getRequest(request.id);
  assert.equal(record.status, 'failed');
  assert.match(requestStatusText(record), /결과를 저장하지 못했습니다/);
  assert.equal(record.result.storage.states.q.execution_summary.success, true);
});

test('malformed or incomplete states do not manufacture a completed execution', () => {
  for (const states of [
    null,
    {},
    { q: null },
    { q: [] },
    { q: {} },
    { q: { execution_summary: { terminated: false } } },
  ]) {
    const requests = new ExecutionRequests();
    requests.register('own', 'test-query', 'same');
    requests.accept({ topic: 'rag-result-data', request_id: 'own', storage: { states } });
    assert.notEqual(requests.get('own').status, 'completed');
  }
});

test('latest current request uses send order across query and batch while display numbers stay human', () => {
  const requests = new ExecutionRequests();
  requests.register('batch', 'run-rag-file-query', 'one.txt');
  requests.register('query', 'test-query', 'same');
  assert.equal(requests.latestCurrent().id, 'query');
  assert.equal(requests.current('batch').label, '실행 요청 1');
  assert.equal(requests.current('query').label, '질문 요청 1');
  requests.accept({ topic: 'request-status', request_id: 'batch', status: 'failed' });
  assert.equal(requests.latestCurrent().id, 'query');
});

test('a pre-execution validation failure is not mislabeled as a disk persistence failure', () => {
  const requests = new ExecutionRequests();
  requests.register('own', 'run-rag-file-query', 'missing.txt');
  requests.accept({ topic: 'error', request_id: 'own', message: '질문 파일이 없습니다.' });
  requests.accept({ topic: 'request-status', request_id: 'own', status: 'failed', persisted: false });
  assert.match(requestStatusText(requests.get('own')), /질문 파일이 없습니다/);
  assert.doesNotMatch(requestStatusText(requests.get('own')), /저장하지 못했습니다/);
});
