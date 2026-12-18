const assert = require('node:assert/strict');
const test = require('node:test');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { loadTS } = require('./load-ts.cjs');

const run = (id, questions, persisted) => ({
  timestamp: `key-${id}`,
  runId: id,
  date: `2026-12-1${id}`,
  persisted,
  modules: [{ moduleName: 'observed', queries: questions.map((queryId) => ({ queryId, metrics: [] })) }],
});
const render = (runs) => {
  const { RunHistory } = loadTS('src/pages/Dashboard/RunHistory.tsx');
  const labels = Object.fromEntries(runs.map((item) => [item.runId, `실행 ${item.runId}`]));
  return renderToStaticMarkup(React.createElement(RunHistory, { runs, labels, onDeleted() {} }));
};

test('every saved run has its own named delete button, newest first', () => {
  const markup = render([run('1', ['a', 'b', 'a']), run('2', ['a'])]);
  assert.deepEqual(
    [...markup.matchAll(/aria-label="([^"]+)"/g)].map((match) => match[1]),
    ['실행 2 기록 지우기', '실행 1 기록 지우기'],
  );
  assert.match(markup, /저장된 평가 기록 2개/);
  assert.match(markup, /질문 2건/);
});

test('a result that was never saved has nothing to delete', () => {
  assert.equal(render([run('1', ['a'], false)]), '');
  assert.doesNotMatch(render([run('1', ['a']), run('2', ['a'], false)]), /실행 2/);
});

test('a partial history message keeps the saved runs it does not mention', () => {
  const { mergeHistoryRuns } = loadTS('src/pages/Dashboard/historyMerge.ts');
  const previous = [run('1', ['a']), run('2', ['a']), run('3', ['a'], false)];
  const changed = { ...run('2', ['a', 'b']) };
  const merged = mergeHistoryRuns(previous, [changed, run('4', ['c'])], true, ['key-1']);
  assert.deepEqual(
    merged.map((item) => [item.runId, item.modules[0].queries.length]),
    [['2', 2], ['3', 1], ['4', 1]],
  );
  // A full message replaces every saved run, and an unsaved result stays until its saved copy arrives.
  assert.deepEqual(
    mergeHistoryRuns(previous, [run('5', ['a'])], false).map((item) => item.runId),
    ['3', '5'],
  );
  assert.deepEqual(
    mergeHistoryRuns(previous, [run('3', ['a'])], false).map((item) => [item.runId, item.persisted]),
    [['3', undefined]],
  );
});

test('a partial history message merges new requests into a run the page already has', () => {
  const { applyHistoryMessage } = loadTS('src/pages/Dashboard/historyMerge.ts');
  const full = applyHistoryMessage({}, { history: { a: { q1: 1 }, b: { q1: 1 } } });
  assert.deepEqual(full.changed, ['a', 'b']);
  const patch = applyHistoryMessage(full.saved, {
    partial: true,
    patched: ['a'],
    removed: ['b'],
    history: { a: { q2: 2 }, c: { q1: 3 } },
  });
  assert.deepEqual(patch.saved, { a: { q1: 1, q2: 2 }, c: { q1: 3 } });
  assert.deepEqual([patch.changed, patch.removed, patch.resync], [['a', 'c'], ['b'], false]);
  assert.deepEqual(full.saved, { a: { q1: 1 }, b: { q1: 1 } });
  // A patch for an unknown run asks for the full history instead of showing a partial run.
  const missing = applyHistoryMessage({}, { partial: true, patched: ['x'], history: { x: { q9: 1 } } });
  assert.deepEqual([missing.saved, missing.resync], [{}, true]);
  // A full message forgets runs it does not list.
  assert.deepEqual(applyHistoryMessage(patch.saved, { history: { d: { q1: 1 } } }).saved, { d: { q1: 1 } });
});
