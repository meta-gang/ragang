const assert = require('node:assert/strict');
const test = require('node:test');
const { loadTS } = require('./load-ts.cjs');
const { liveSeriesDomain } = loadTS('src/pages/TestQuery/chartDomain.ts');
const { metricIdentity } = loadTS('src/pages/Dashboard/analysis.ts');
const metric = {
  name: 'Faithfulness',
  unit: '0 to 1',
  didEval: true,
  score: 1,
  evaluator: { fingerprint: 'first setting' },
};
const group = { moduleName: 'generation#1', metrics: [metric] };
const key = `${group.moduleName} · ${metricIdentity(metric)}`;
const history = (scores) => scores.map((score, index) => ({ query: '질문', queryNumber: index + 1, [key]: score }));

test('a declared 0 to 1 series fixed at one retains its declared full scale', () => {
  const rows = history([1, 1, 1]);
  assert.deepEqual(liveSeriesDomain(key, [group], rows), [0, 1]);
  assert.deepEqual(
    rows.map((row) => row[key]),
    [1, 1, 1],
  );
});

test('a valid constant zero remains visible on the same declared full scale', () => {
  const rows = history([0, 0]);
  assert.deepEqual(liveSeriesDomain(key, [group], rows), [0, 1]);
  assert.deepEqual(
    rows.map((row) => row[key]),
    [0, 0],
  );
});

test('mixed bounded observations preserve both endpoints and their original values', () => {
  const rows = history([0, 0.25, 0.73, 1]);
  assert.deepEqual(liveSeriesDomain(key, [group], rows), [0, 1]);
  assert.deepEqual(
    rows.map((row) => row[key]),
    [0, 0.25, 0.73, 1],
  );
});

test('out of range observations extend the declared axis instead of clipping or normalizing scores', () => {
  const rows = history([-0.25, 0, 1, 1.4]);
  assert.deepEqual(liveSeriesDomain(key, [group], rows), [-0.25, 1.4]);
  assert.deepEqual(
    rows.map((row) => row[key]),
    [-0.25, 0, 1, 1.4],
  );
});

test('other units and unknown module or evaluator identities keep automatic axes even for scores below one', () => {
  for (const unit of ['', 'cosine distance', 'ms', '%', '0-1']) {
    const other = { ...metric, unit },
      otherKey = `${group.moduleName} · ${metricIdentity(other)}`;
    assert.deepEqual(
      liveSeriesDomain(otherKey, [{ ...group, metrics: [other] }], [{ query: 'q', queryNumber: 1, [otherKey]: 0.5 }]),
      ['auto', 'auto'],
    );
  }
  const otherSetting = { ...metric, evaluator: { fingerprint: 'different setting' } };
  assert.deepEqual(liveSeriesDomain(`${group.moduleName} · ${metricIdentity(otherSetting)}`, [group], history([1])), [
    'auto',
    'auto',
  ]);
  assert.deepEqual(liveSeriesDomain(`different module · ${metricIdentity(metric)}`, [group], history([1])), [
    'auto',
    'auto',
  ]);
});

test('dashboard renders declared bounds from raw metric metadata, keeps unknown units automatic and leaves coverage unchanged', () => {
  const React = require('react');
  const { LineChart, YAxis } = require('recharts');
  const { DashboardView } = loadTS('src/pages/Dashboard/DashboardView.tsx');
  const { pageHarness, transport } = require('./request-harness.cjs');
  const link = transport();
  link.open();
  const page = pageHarness('Dashboard', link, []);
  page.render();
  link.receive({
    topic: 'history',
    history: {
      run: {
        q: {
          query: '질문',
          gen: '답변',
          execution_summary: { success: true, terminated: false },
          run_metadata: { run_id: 'run', started_at: '2026-10-25T10:00:00Z' },
          snapshots: {
            generator: [
              {
                performances: [
                  { metric: 'Faithfulness', unit: '0 to 1', did_eval: true, score: 1 },
                  { metric: 'Faithfulness', unit: 'cosine distance', did_eval: true, score: 0.5 },
                ],
              },
            ],
          },
        },
      },
    },
  });
  const props = page.render(),
    bounded = metricIdentity({ name: 'Faithfulness', unit: '0 to 1' }),
    unknown = metricIdentity({ name: 'Faithfulness', unit: 'cosine distance' });
  assert.deepEqual(props.metricChartDomains[bounded], [0, 1]);
  assert.deepEqual(props.metricChartDomains[unknown], ['auto', 'auto']);
  const tree = DashboardView(props);
  const collect = (element, type) =>
    !element || typeof element !== 'object'
      ? []
      : [
          ...(element.type === type ? [element] : []),
          ...React.Children.toArray(element.props?.children).flatMap((child) => collect(child, type)),
        ];
  const charts = collect(tree, LineChart),
    axisFor = (data) =>
      collect(
        charts.find((chart) => chart.props.data === data),
        YAxis,
      )[0].props;
  assert.deepEqual(axisFor(props.metricPerformanceBreakdownData[bounded]).domain, [0, 1]);
  assert.equal(axisFor(props.metricPerformanceBreakdownData[bounded]).allowDataOverflow, false);
  assert.deepEqual(axisFor(props.metricPerformanceBreakdownData[unknown]).domain, ['auto', 'auto']);
  assert.deepEqual(axisFor(props.modulePerformanceData).domain, [0, 100]);
});
