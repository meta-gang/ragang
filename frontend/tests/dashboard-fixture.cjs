const { loadTS } = require('./load-ts.cjs');
const { metricIdentity, compareModuleRuns, selectedKpis, histogram } = loadTS('src/pages/Dashboard/analysis.ts');
const { MetricDisplayNames, moduleDisplayNames } = loadTS('src/utils/display.ts');
function dashboardFixture(overrides = {}) {
  const score = {
    name: 'Groundedness',
    unit: '0 to 1',
    score: 0,
    didEval: true,
    evaluator: { implementation: 'opaque-judge', fingerprint: 'opaque-config' },
  };
  const failure = {
    ...score,
    score: null,
    didEval: false,
    failure: { type: 'missing_input', message: '평가에 필요한 문서가 없습니다.' },
  };
  const distance = {
    name: 'Distance',
    unit: 'cosine distance',
    score: 12.5,
    didEval: true,
    evaluator: { implementation: 'opaque-distance' },
  };
  const queries = [
    { query: '첫 번째 질문', queryId: 'opaque-q1', answer: '첫 답변', executionIndex: 1, metrics: [score, distance] },
    { query: '둘째 질문', queryId: 'opaque-q2', answer: '', executionIndex: 1, metrics: [failure] },
  ];
  const run = {
    date: '2026-10-25 12:00:00 KST',
    timestamp: 'opaque-ts',
    runId: 'opaque-run',
    modules: [{ moduleName: 'generation', queries }],
    queryOutcomes: [
      { queryId: 'opaque-q1', query: queries[0].query, answer: queries[0].answer, status: 'succeeded', reason: '' },
      { queryId: 'opaque-q2', query: queries[1].query, answer: '', status: 'failed', reason: 'module_error' },
    ],
    pipelineHealth: { attempted: 2, succeeded: 1, failed: 1, unknown: 0 },
    evaluatorHealth: { evaluated: 2, notEvaluated: 1, coverage: 2 / 3 },
    graphHealth: {
      totalExecutions: 2,
      failedExecutions: 1,
      moduleRevisits: 0,
      terminatedQueries: 1,
      totalLatencySeconds: 0.01,
    },
    observations: [],
    inferences: [],
    executionTrace: [],
    configFingerprint: 'opaque-config',
  };
  const baseline = { ...run, runId: 'opaque-baseline' };
  const identity = metricIdentity(score),
    distanceIdentity = metricIdentity(distance);
  return {
    metricLabels: new MetricDisplayNames().labelsFor([score, distance]),
    moduleLabels: moduleDisplayNames(['generation']),
    selectedRunLabel: '실행 2 · 2026-10-25 12:00:00 KST',
    baselineRunLabel: '실행 1 · 2026-10-25 11:00:00 KST',
    selectedRun: run,
    baselineRun: baseline,
    comparisons: compareModuleRuns(baseline, run, 'generation'),
    aggregation: 'final',
    kpiData: selectedKpis(run),
    notEvaluated: [{ query: queries[1].query, queryId: queries[1].queryId, metric: failure }],
    zoomedMetric: null,
    selectedDate: run.date,
    selectedModule: 'generation',
    zoomedFrequencyData: histogram([0]),
    modulePerformanceData: [],
    handleDotClick() {},
    handleFrequencyBarClick() {},
    moduleColors: ['#4f46e5', '#087f70'],
    detailedQueryData: [
      {
        query: queries[0].query,
        queryId: queries[0].queryId,
        answer: queries[0].answer,
        score: 0,
        unit: score.unit,
        metric: score,
      },
    ],
    selectedScoreRange: null,
    metricDistributionData: [
      { metricName: identity, data: histogram([0]), sampleCount: 1 },
      { metricName: distanceIdentity, data: histogram([12.5]), sampleCount: 1 },
    ],
    metricPerformanceBreakdownData: {},
    handleZoomClick() {},
    handleZoomOut() {},
    allModuleNames: ['generation'],
    evaluatorHealth: run.evaluatorHealth,
    diagnosticObservations: [],
    diagnosticInferences: [],
    configFingerprint: run.configFingerprint,
    executionTrace: [],
    graphHealth: run.graphHealth,
    ...overrides,
  };
}
module.exports = { dashboardFixture };
