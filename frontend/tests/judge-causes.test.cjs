const assert = require('node:assert/strict');
const test = require('node:test');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { loadTS } = require('./load-ts.cjs');

const failed = (failure, extra = {}) => ({
  name: 'Context Sufficiency',
  score: null,
  didEval: false,
  unit: 'binary',
  failure,
  ...extra,
});
const render = (metric) => {
  const { MetricDetails } = loadTS('src/components/MetricDetails.tsx');
  return renderToStaticMarkup(React.createElement(MetricDetails, { metric }));
};

test('a judge failure names its cause and shows the server reply as plain text', () => {
  const markup = render(
    failed({
      type: 'judge_format_unsupported',
      message: 'internal text',
      httpStatus: 500,
      serverMessage: 'Input should be <b>text</b><script>x</script>',
    }),
  );
  assert.match(markup, /구조화 출력\(response_format\)을 지원하지 않습니다/);
  assert.match(markup, /판정 서버 응답: HTTP 500: Input should be &lt;b&gt;text/);
  assert.doesNotMatch(markup, /<script>/);
});

test('the server reply survives the history transformation', () => {
  const { judgeFailures, serverReply } = loadTS('src/utils/judge.ts');
  assert.equal(serverReply(404, "model 'm' not found"), "HTTP 404: model 'm' not found");
  assert.equal(serverReply(undefined, undefined), '');
  assert.equal(serverReply(undefined, 'x'.repeat(5000)).length, 200);
  const { english } = loadTS('src/i18n/messages.ts');
  for (const text of Object.values(judgeFailures)) assert.ok(english[text], text);
  const { normalizeMetric } = loadTS('src/pages/Dashboard/transformData.ts');
  const { failure } = normalizeMetric({
    _Performance__metric: 'm',
    _Performance__did_eval: false,
    _Performance__failure: { type: 'judge_server_error', message: 'm', http_status: 500, server_message: 'boom' },
  });
  assert.deepEqual([failure.httpStatus, failure.serverMessage], [500, 'boom']);
});

test('the judge model is named for toolkit metrics and for adapters', () => {
  const { judgeModel } = loadTS('src/utils/judge.ts');
  assert.equal(judgeModel(failed(null, { evaluator: { settings: { model: 'a' } } })), 'a');
  assert.equal(judgeModel(failed(null, { evaluator: { adapters: [{ role: 'llm', settings: { model: 'b' } }] } })), 'b');
  assert.equal(judgeModel(failed(null, { evaluator: { adapters: [{ role: 'embedding', model: 'e' }] } })), undefined);
  assert.equal(judgeModel(failed(null)), undefined);
  const { JudgeNotice } = loadTS('src/components/JudgeNotice.tsx');
  const markup = renderToStaticMarkup(React.createElement(JudgeNotice, { models: ['a', 'b', 'a', undefined] }));
  assert.match(markup, /한 번 확인해 주세요\. 정확도는 판정 모델의 성능에 따라 달라져요\./);
  assert.match(markup, /판정 모델: <strong>a, b<\/strong>/);
});
