const { test } = require('node:test');
const assert = require('node:assert/strict');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { loadTS } = require('./load-ts.cjs');
const { summarizeProfile, businessOutcome } = loadTS('src/pages/Dashboard/profileResults.ts');
const { transformData } = loadTS('src/pages/Dashboard/transformData.ts');
const profile = {
  id: 'refund',
  name: { ko: '환불 정책', en: 'Refund policy' },
  version: '2',
  criteria: [
    {
      id: 'window',
      stage: 'generator',
      critical: true,
      label: { ko: '정책에 맞는 환불 기한', en: 'Correct refund period' },
    },
    {
      id: 'resolve',
      stage: 'end_to_end',
      critical: false,
      label: { ko: '올바른 처리 또는 이관', en: 'Correct resolution or handoff' },
    },
  ],
};
const check = (id, score, extra = {}) => ({
  name: id,
  score,
  unit: 'binary',
  didEval: score !== null,
  scope: { profile_id: 'refund', profile_version: '2', rubric_version: 'r4', criterion_id: id },
  ...extra,
});
const answerSignal = (abstained) => ({
  name: 'Answer Abstention',
  unit: 'binary',
  score: Number(abstained),
  didEval: true,
  scope: { signal: 'answer_abstention' },
  evidence: [{ abstained }],
});
const fixture = (metrics, status = 'succeeded') => ({
  observedRelease: 'v2',
  modules: [{ moduleName: 'observed', queries: [{ queryId: 'q1', metrics }] }],
  queryOutcomes: [{ queryId: 'q1', query: 'Refund request', answer: 'Recorded answer', status }],
});
const outcome = (run, p = profile) => businessOutcome(p, summarizeProfile(run, p, '2', 'r4').decisions.get('q1'));

test('request success follows the final action and critical business rules, including an appropriate refusal', () => {
  for (const abstained of [true, false]) {
    assert.equal(outcome(fixture([check('window', 1), check('resolve', 1), answerSignal(abstained)])), 'pass');
    assert.equal(outcome(fixture([check('window', 0), check('resolve', 1), answerSignal(abstained)])), 'fail');
    assert.equal(outcome(fixture([check('window', 1), check('resolve', 0), answerSignal(abstained)])), 'fail');
  }
  assert.equal(outcome(fixture([check('resolve', 1)])), 'unknown');
  assert.equal(outcome(fixture([check('window', 1)])), 'unknown');
  assert.equal(
    outcome(fixture([answerSignal(false), { name: 'Grounding', unit: 'binary', score: 1, didEval: true }])),
    'unknown',
  );
  assert.equal(
    outcome(fixture([check('window', 1)]), { ...profile, criteria: profile.criteria.slice(0, 1) }),
    'unknown',
  );
});

test('conflicting or duplicate decisions, wrong versions and invalid binary scores cannot create success', () => {
  for (const records of [
    [check('resolve', 1), check('resolve', 0)],
    [check('resolve', 1), check('resolve', 1)],
    [check('resolve', 0.6)],
    [check('resolve', 1, { unit: '%' })],
    [check('resolve', 1, { scope: { ...check('resolve', 1).scope, rubric_version: 'previous' } })],
    [check('resolve', 1, { scope: { ...check('resolve', 1).scope, evaluation_stage: 'retriever' } })],
    [check('resolve', null, { failure: { type: 'insufficient_input' } })],
  ])
    assert.equal(outcome(fixture([check('window', 1), ...records])), 'unknown');
  assert.equal(outcome(fixture([check('resolve', null, { failure: { type: 'external_check_error' } })])), 'error');
});

test('request summaries distinguish business results and execution failures in both languages', () => {
  for (const locale of ['ko', 'en']) {
    const { ObservedRequests } = loadTS('src/pages/Dashboard/ObservedRequests.tsx', {
      window: { navigator: { language: locale } },
    });
    const cases = [
      [
        [check('window', 1), check('resolve', 1), answerSignal(true)],
        'unknown',
        '업무 기준상 성공',
        'Succeeded under the business rules',
      ],
      [
        [check('window', 0), check('resolve', 1), answerSignal(false)],
        'succeeded',
        '업무 기준상 실패',
        'Failed under the business rules',
      ],
      [[answerSignal(false)], 'succeeded', '성공 여부 미확인', 'Success unconfirmed'],
      [
        [check('resolve', null, { failure: { type: 'external_check_error' } })],
        'succeeded',
        '성공 여부 판정 오류',
        'Could not evaluate success',
      ],
      [[check('window', 1), check('resolve', 1)], 'failed', '서비스 요청 실패', 'Service request failed'],
    ];
    for (const [metrics, status, ko, en] of cases) {
      const run = fixture(metrics, status);
      const { decisions } = summarizeProfile(run, profile, '2', 'r4');
      const render = (properties) =>
        renderToStaticMarkup(React.createElement(ObservedRequests, { run, ...properties }));
      const html = render({ profile, version: '2', rubric: 'r4', decisions });
      assert.ok(html.includes('<summary><strong>' + (locale === 'ko' ? ko : en) + '</strong>'));
      assert.ok(html.includes(profile.name[locale]));
      assert.ok(html.includes(profile.criteria[0].label[locale]));
      if (metrics.some((m) => m.name === 'Answer Abstention')) {
        assert.ok(
          html.includes(
            '<details><summary>' + (locale === 'ko' ? '모델이 답변했는지 보기' : 'See whether the model answered'),
          ),
        );
      }
      if (status !== 'failed')
        assert.ok(render({}).includes(locale === 'ko' ? '성공 여부 미확인' : 'Success unconfirmed'));
    }
  }
});

test('recorded answer text alone cannot establish transport success for an observed request', () => {
  const run = transformData({
    states: { q: { query: 'Refund', gen: 'Answer', run_metadata: { source: 'external_observation' } } },
  });
  assert.equal(run.queryOutcomes[0].status, 'unknown');
  assert.equal(run.pipelineHealth.unknown, 1);
});
