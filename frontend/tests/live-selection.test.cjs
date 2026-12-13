const assert = require('node:assert/strict');
const test = require('node:test');
const { pageHarness, transport } = require('./request-harness.cjs');
const queryState = (requestId, query = '새 질문', answer = '본인 답변') => ({
  query,
  gen: answer,
  run_metadata: { request_id: requestId, run_id: `run-${requestId}` },
  execution_summary: { success: true, terminated: false },
  execution_trace: [{ execution_id: 'e1', module_id: 'ret', status: 'completed', next_modules: [] }],
  snapshots: { ret: [{ performances: [{ metric: 'valid zero', unit: 'original unit', score: 0, did_eval: true }] }] },
});

test('a late history response cannot select an old query while a newly sent request is pending', () => {
  const link = transport();
  link.open();
  const page = pageHarness('TestQuery', link);
  page.render();
  page.send();
  const id = link.socket.currentRequest('query').id;
  link.receive({ topic: 'history', history: { older: { old: queryState('foreign', '이전 질문', '타인 답변') } } });
  assert.equal(page.render().activeQuery, '');
  assert.equal(page.render().selectedQuery, undefined);
  assert.equal(page.render().messages.length, 1);
  link.receive({
    topic: 'module-statu',
    request_id: 'foreign',
    module: 'ret',
    query_id: 'old',
    execution_id: 'old-step',
    statu: 'completed',
  });
  assert.equal(page.render().activeQuery, '');
  link.receive({
    topic: 'module-statu',
    request_id: id,
    module: 'ret',
    query_id: 'new',
    execution_id: 'new-step',
    statu: 'running',
  });
  link.receive({
    topic: 'module-statu',
    request_id: id,
    module: 'ret',
    query_id: 'new',
    execution_id: 'new-step',
    statu: 'completed',
  });
  assert.equal(page.render().activeQuery, 'new');
  assert.equal(page.render().selectedQuery.executions.length, 1);
  assert.equal(page.render().selectedQuery.executions[0].status, 'completed');
  assert.equal(link.sent().filter((message) => message.topic === 'test-query').length, 1);
});

test('shared initial history remains manually selectable and direct owned failures remain consumable', () => {
  const link = transport();
  link.open();
  const page = pageHarness('TestQuery', link);
  page.render();
  link.receive({ topic: 'history', history: { initial: { old: queryState('foreign', '이전 질문', '저장 답변') } } });
  assert.equal(page.render().activeQuery, '');
  assert.equal(page.render().messages.length, 0);
  page.select('old');
  assert.equal(page.render().selectedQuery.executions.length, 1);
  assert.match(page.render().messages[0].text, /저장 답변/);
  page.send();
  const id = link.socket.currentRequest('query').id;
  const failed = queryState(id);
  failed.execution_summary = { success: false, terminated: true };
  failed.execution_trace[0].status = 'failed';
  link.receive({ topic: 'rag-result-data', request_id: id, persisted: false, storage: { states: { new: failed } } });
  assert.equal(page.render().activeQuery, 'new');
  assert.equal(page.render().selectedQuery.outcome, 'failed');
});

test('reconnected history restores only the exact request including zero without replaying an execution', () => {
  const link = transport();
  link.open();
  const page = pageHarness('TestQuery', link);
  page.render();
  page.send();
  const id = link.socket.currentRequest('query').id;
  link.connections.at(-1).close();
  link.timers.at(-1)();
  link.open();
  link.receive({
    topic: 'history',
    history: { latest: { foreign: queryState('other', '새 질문', '다른 탭 답변'), owned: queryState(id) } },
  });
  const view = page.render();
  assert.equal(view.activeQuery, 'owned');
  assert.equal(view.selectedQuery.outcome, 'completed');
  assert.equal(view.metrics[0].metrics[0].score, 0);
  assert.equal(view.metrics[0].metrics[0].didEval, true);
  assert.equal(
    view.messages.some((message) => message.text.includes('다른 탭 답변')),
    false,
  );
  assert.equal(link.sent().filter((message) => message.topic === 'test-query').length, 1);
  assert.equal(
    link.sent().some((message) => message.topic === 'get-request-status' && message.request_id === id),
    true,
  );
});

test('two clients asking the exact same question consume only their own correlation IDs', () => {
  const a = transport(),
    b = transport();
  a.open();
  b.open();
  const one = pageHarness('TestQuery', a),
    two = pageHarness('TestQuery', b);
  one.render();
  two.render();
  one.send('동일 질문');
  two.send('동일 질문');
  const ownA = a.socket.currentRequest('query').id,
    ownB = b.socket.currentRequest('query').id;
  assert.notEqual(ownA, ownB);
  for (const [id, qid, answer] of [
    [ownA, 'qa', 'A 답변'],
    [ownB, 'qb', 'B 답변'],
  ]) {
    const event = {
      topic: 'rag-result-data',
      request_id: id,
      storage: { states: { [qid]: queryState(id, '동일 질문', answer) } },
    };
    a.receive(event);
    b.receive(event);
  }
  assert.equal(one.render().activeQuery, 'qa');
  assert.equal(two.render().activeQuery, 'qb');
  assert.equal(
    one.render().messages.some((m) => m.text.includes('B 답변')),
    false,
  );
  assert.equal(
    two.render().messages.some((m) => m.text.includes('A 답변')),
    false,
  );
});

test('an offline submit does not clear its input or add an optimistic question or queued execution', () => {
  const link = transport(),
    page = pageHarness('TestQuery', link);
  page.render();
  const input = page.send('보내지 못한 질문');
  assert.equal(input.value, '보내지 못한 질문');
  assert.equal(page.render().messages.length, 0);
  assert.equal(link.socket.currentRequest('query'), undefined);
  link.open();
  assert.equal(
    link.sent().some((message) => message.topic === 'test-query'),
    false,
  );
});

test('manually selecting a failed shared record restores both its trace and graph status', () => {
  const link = transport();
  link.open();
  const page = pageHarness('TestQuery', link);
  page.render();
  const failed = queryState('foreign');
  failed.execution_summary = { success: false, terminated: true };
  failed.execution_trace[0].status = 'failed';
  link.receive({ topic: 'rag-container', 'rag-container': [], module_ids: ['ret'] });
  link.receive({ topic: 'history', history: { saved: { q: failed } } });
  page.select('q');
  assert.equal(page.render().selectedQuery.executions[0].status, 'failed');
  assert.equal(page.render().nodes[0].data.status, 'failed');
});
