const assert = require('node:assert/strict');
const test = require('node:test');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { loadTS } = require('./load-ts.cjs');

test('selected evaluator results keep measured zero, absent labels and failed calls visible on the same question', () => {
  const { EvaluatorResults } = loadTS('src/pages/Dashboard/EvaluatorSelection.tsx');
  const sample = (key, name, score, failure) => ({
    name,
    score,
    didEval: score !== null,
    failure: failure
      ? { type: failure, message: failure, reasonCode: failure === 'insufficient_input' ? 'reference_ids' : undefined }
      : undefined,
    scope: { toolkit_metric: key },
    unit: 'ratio',
  });
  const metrics = [
    sample('ragas.exact_match', 'Ragas · Exact Match', 0),
    sample('ragas.id_recall', 'Ragas · ID Context Recall', null, 'insufficient_input'),
    sample('ragchecker.precision', 'RAGChecker · Claim Precision', null, 'judge_adapter_error'),
  ];
  const run = { modules: [{ queries: [{ queryId: 'q1', query: '비용은?', metrics }] }] };
  const markup = renderToStaticMarkup(React.createElement(EvaluatorResults, { run }));
  const rows = markup.match(/<tbody>([\s\S]+?)<\/tbody>/)[1].split('</tr>');
  assert.match(rows[0], /측정 완료<\/td><td>0<\/td>/);
  assert.match(rows[1], /미평가<\/td><td>—<\/td>/);
  assert.match(rows[1], /정답 문서 ID가 필요합니다/);
  assert.match(rows[2], /모델 이름과 로컬 주소/);
  assert.match(rows[2], /측정 실패<\/td><td>—<\/td>/);
  assert.equal(renderToStaticMarkup(React.createElement(EvaluatorResults, {})), '');
});
