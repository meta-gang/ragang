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
