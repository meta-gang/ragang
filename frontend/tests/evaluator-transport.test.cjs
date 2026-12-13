const assert = require('node:assert/strict');
const test = require('node:test');
const { transport } = require('./request-harness.cjs');

test('a disconnected tab can reload evaluator settings without later applying edits or starting a replay', () => {
  const link = transport();
  for (const topic of [
    'get-evaluator-selection',
    'save-evaluator-selection',
    'evaluate-saved-run',
    'check-judge',
    'delete-run',
  ])
    assert.equal(link.socket.send({ topic }), false);
  link.open();
  const sent = link.sent().map((m) => m.topic);
  assert.ok(sent.includes('get-evaluator-selection'));
  assert.ok(!sent.includes('save-evaluator-selection'));
  assert.ok(!sent.includes('evaluate-saved-run'));
  assert.ok(!sent.includes('delete-run'));
  assert.ok(!sent.includes('check-judge'));
});
