const { test } = require('node:test');
const assert = require('node:assert/strict');
const { loadTS } = require('./load-ts.cjs');
const { stageOf, summarizeProfile } = loadTS('src/pages/Dashboard/profileResults.ts');
const { metricGuide } = loadTS('src/pages/Dashboard/metricGuide.ts');

const profile = {
  id: 'it',
  criteria: [
    { id: 'right_source', stage: 'retriever', critical: false },
    { id: 'steps', stage: 'generator', critical: false },
    { id: 'handoff', stage: 'end_to_end', critical: true },
  ],
};
const check = (name, score, rule = 'r1') => ({
  name,
  score,
  unit: 'binary',
  didEval: score !== null,
  scope: { profile_id: 'it', criterion_id: name, profile_version: '1', rubric_version: rule },
});
const row = (queryId, executionIndex, ...metrics) => ({ queryId, executionIndex, metrics });

test('profile results preserve zero, final retries, missing checks and rule versions', () => {
  const run = {
    queryOutcomes: ['a', 'b', 'c'].map((queryId) => ({ queryId })),
    modules: [
      {
        moduleName: 'ret',
        queries: [
          row('a', 1, check('right_source', 0)),
          row('a', 2, check('right_source', 1)),
          row('b', 1, check('right_source', 0)),
          row('b', 2, check('right_source', 1, 'r2')),
        ],
      },
      {
        moduleName: 'output',
        queries: [row('a', 1, check('steps', 1)), row('a', 2, check('steps', null)), row('b', 1, check('steps', 0))],
      },
      { moduleName: 'E2E-Metrics', queries: [row('a', 1, check('handoff', 1)), row('b', 1, check('handoff', 0))] },
    ],
  };
  const summary = summarizeProfile(run, profile, '1', 'r1');
  assert.deepEqual(summary.totals, {
    retriever: { pass: 1, fail: 1, unknown: 1, error: 0 },
    generator: { pass: 0, fail: 1, unknown: 2, error: 0 },
    end_to_end: { pass: 1, fail: 1, unknown: 1, error: 0 },
  });
  assert.equal(summary.criticalFailures, 1);
  assert.equal(summary.missingCritical, 1);
});

test('ambiguous producers and invalid binary outputs stay unknown', () => {
  const run = {
    modules: [
      {
        moduleName: 'a',
        queries: [
          row('q', 1, check('right_source', 1)),
          row('x', 1, check('right_source', 0.5)),
          row('z', 1, check('right_source', 1), check('right_source', 0)),
        ],
      },
      { moduleName: 'b', queries: [row('q', 1, check('right_source', 1))] },
    ],
  };
  assert.deepEqual(summarizeProfile(run, profile, '1', 'r1').totals.retriever, {
    pass: 0,
    fail: 0,
    unknown: 3,
    error: 0,
  });
});
test('catalog names explain the original metric rather than reinterpret its score', () => {
  const metric = {
    name: 'Cosine Similarity Metric',
    evaluator: {
      implementation: 'ragang.metrics.builtin.retriever.non_llm_based.CosineSimilarityMetric',
    },
  };
  assert.equal(stageOf(metric, 'unfamiliar'), 'retriever');
  assert.equal(stageOf({ name: 'Custom' }, 'unfamiliar'), undefined);
  assert.match(metricGuide(metric).summary.en, /every returned document/);
  assert.match(metricGuide(metric).summary.ko, /모든 문서/);
});
test('language switch retains saved preference and leaves unknown text literal', () => {
  const saved = new Map();
  const i18n = loadTS('src/i18n/index.ts', {
    window: {
      navigator: { language: 'en-US' },
      localStorage: {
        getItem: (key) => saved.get(key),
        setItem: (key, value) => saved.set(key, value),
      },
    },
  });
  assert.equal(i18n.t('평가 결과'), 'Evaluation results');
  i18n.setLanguage('ko');
  assert.equal(i18n.t('평가 결과'), '평가 결과');
  assert.equal(saved.get('ragang.locale'), 'ko');
  assert.equal(i18n.t('사용자가 입력한 질문'), '사용자가 입력한 질문');
});

test('a failed measurement has no binary decision and cannot count as a scored zero', () => {
  const error = { ...check('right_source', null), failure: { type: 'invalid_judge_output' } };
  const run = {
    modules: [
      {
        moduleName: 'ret',
        queries: [row('error', 1, error), row('zero', 1, check('right_source', 0)), row('missing', 1)],
      },
    ],
  };
  const summary = summarizeProfile(run, profile, '1', 'r1');
  assert.deepEqual(summary.totals.retriever, { pass: 0, fail: 1, unknown: 1, error: 1 });
});

test('the default stage overview omits experimental values and preserves diagnostics', () => {
  const React = require('react');
  const { renderToStaticMarkup } = require('react-dom/server');
  const { EvaluationOverview } = loadTS('src/pages/Dashboard/EvaluationOverview.tsx');
  const metric = (name) => ({
    name,
    score: 1,
    didEval: true,
    unit: '0 to 1',
    scope: { evaluation_stage: 'generator' },
    evaluator: { implementation: 'ragang.metrics.builtin.generator.non_llm_based.' + name },
  });
  const run = {
    modules: [
      {
        moduleName: 'gen',
        queries: [
          row(
            'q',
            1,
            metric('AnswerContextSimilarity'),
            metric('RetrievalDeviationfromAnswer'),
            metric('OtherDiagnostic'),
          ),
        ],
      },
    ],
  };
  const render = (showExperimental) =>
    renderToStaticMarkup(
      React.createElement(EvaluationOverview, {
        run,
        selectModule() {},
        showExperimental,
      }),
    );
  assert.match(render(false), /OtherDiagnostic/);
  assert.doesNotMatch(render(false), /답변과 근거의 유사도|근거 문서 벡터의 분산/);
  assert.match(render(true), /답변과 근거의 유사도/);
  assert.match(render(true), /근거 문서 벡터의 분산/);
});

test('coverage guides distinguish addressing a question from supporting the answer', () => {
  const metric = { evaluator: { implementation: 'ragang.metrics.builtin.e2e.coverage.SubquestionCoverageMetric' } };
  metric.evaluator.settings = { target: 'answer' };
  assert.match(metricGuide(metric).summary.ko, /틀린 내용도/);
  metric.evaluator.settings.target = 'documents';
  assert.match(metricGuide(metric).summary.ko, /검색 자료/);
});
