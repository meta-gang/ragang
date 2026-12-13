const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { loadTS } = require('./load-ts.cjs');
const { dashboardFixture } = require('./dashboard-fixture.cjs');

const read = (...parts) => fs.readFileSync(path.join(__dirname, '..', ...parts), 'utf8');

test('dashboard does not publish a heterogeneous overall score or module ranking', () => {
  const view = read('src', 'pages', 'Dashboard', 'DashboardView.tsx');
  const page = read('src', 'pages', 'Dashboard', 'index.tsx');

  assert.doesNotMatch(view, /Overall Score|Perf\. Change|Lowest Module/);
  assert.doesNotMatch(page, /overallScore|worstModule|performanceChange/);
  const { DashboardView } = loadTS('src/pages/Dashboard/DashboardView.tsx');
  const html = renderToStaticMarkup(React.createElement(DashboardView, dashboardFixture()));
  assert.match(html, /모듈별 평가 완료 비율/);
  assert.match(html, /계산이 완료된 비율\(%\)/);
  assert.match(html, /Groundedness \[0 to 1\]/);
  assert.match(html, /Distance \[cosine distance\]/);
  assert.doesNotMatch(html, /Overall Score|Lowest Module/);
});

test('live score presentation keeps declared units and every repeated snapshot', () => {
  const livePage = read('src', 'pages', 'TestQuery', 'index.tsx');
  const dashboardTransform = read('src', 'pages', 'Dashboard', 'transformData.ts');

  assert.doesNotMatch(livePage, /score\s*<=\s*1/);
  assert.doesNotMatch(livePage, /snapshots\[0\]/);
  assert.doesNotMatch(dashboardTransform, /moduleSnapshots\[0\]/);
  const { appendLiveResult } = loadTS('src/pages/TestQuery/liveData.ts');
  const previous = { messages: [], metrics: [], moduleStatuses: {}, liveMetricsHistory: [] };
  const result = appendLiveResult(previous, {
    one: {
      query: 'units',
      snapshots: {
        generation: [
          { performances: [{ metric: 'distance', unit: 'cosine distance', score: 0, did_eval: true }] },
          { performances: [{ metric: 'distance', unit: 'cosine distance', score: 12.5, did_eval: true }] },
        ],
      },
    },
  });
  assert.deepEqual(
    result.metrics.map((group) => group.moduleName),
    ['generation#1', 'generation#2'],
  );
  assert.deepEqual(
    result.metrics.map((group) => [group.metrics[0].score, group.metrics[0].unit]),
    [
      [0, 'cosine distance'],
      [12.5, 'cosine distance'],
    ],
  );
  const points = Object.entries(result.liveMetricsHistory[0]).filter(([key]) => key.startsWith('generation#'));
  assert.deepEqual(
    points.map(([, value]) => value),
    [0, 12.5],
  );
});
