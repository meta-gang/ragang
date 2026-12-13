const assert = require('node:assert/strict');
const test = require('node:test');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { loadTS } = require('./load-ts.cjs');
const { appendExecutionStatus, queryExecutionDetail } = loadTS('src/pages/TestQuery/liveData.ts');
const { SettingsView } = loadTS('src/pages/Settings/SettingsView.tsx');
const renderSettings = (overrides = {}) =>
  renderToStaticMarkup(
    React.createElement(SettingsView, {
      step: 2,
      isRunning: false,
      progress: 0,
      progressMessage: '',
      totalQueries: 0,
      inputMode: 'custom',
      setInputMode() {},
      serverFiles: [],
      fileStatus: 'ready',
      error: '',
      selectedFileName: '',
      setSelectedFileName() {},
      handleNextStep() {},
      handlePrevStep() {},
      handleRefresh() {},
      ...overrides,
    }),
  );

test('execution status pairs count one step and preserve repetitions and failure text', () => {
  let detail = appendExecutionStatus(undefined, { module: '검색', execution_id: 'exec-1', statu: 'running' });
  detail = appendExecutionStatus(detail, { module: '검색', execution_id: 'exec-1', statu: 'completed' });
  detail = appendExecutionStatus(detail, { module: '검색', execution_id: 'exec-2', statu: 'running' });
  detail = appendExecutionStatus(detail, { module: '검색', execution_id: 'exec-2', statu: 'failed' });
  assert.equal(detail.executions.length, 2);
  assert.deepEqual(
    detail.executions.map((event) => [event.repetition, event.status]),
    [
      [1, 'completed'],
      [2, 'failed'],
    ],
  );
  assert.equal(
    appendExecutionStatus(detail, { module: 'legacy', statu: 'start' }).executions.length,
    2,
    'legacy status without IDs cannot fabricate step counts',
  );
});

test('saved execution detail respects incomplete legacy states and actual selected successors', () => {
  assert.equal(queryExecutionDetail({}).outcome, undefined);
  assert.equal(queryExecutionDetail({ gen: '   ' }).outcome, undefined);
  assert.equal(
    queryExecutionDetail({ gen: 'draft', execution_summary: { termination_reason: 'max_steps' } }).outcome,
    undefined,
  );
  assert.equal(queryExecutionDetail({ gen: 'answer' }).outcome, 'completed');
  assert.equal(queryExecutionDetail({ execution_summary: { success: false } }).outcome, 'failed');
  const detail = queryExecutionDetail({
    query: '반복 질문',
    execution_summary: { terminated: true },
    execution_trace: [
      { execution_id: 'e1', module_id: 'ret', execution_index: 1, status: 'completed', next_modules: ['ret'] },
      { execution_id: 'e2', module_id: 'ret', execution_index: 2, status: 'failed', next_modules: [] },
    ],
  });
  assert.equal(detail.outcome, 'failed');
  assert.deepEqual(
    detail.executions.map((event) => event.repetition),
    [1, 2],
  );
  assert.deepEqual(detail.executions[0].nextModules, ['ret']);
});

test('batch source controls have real radio labels and distinguish generation from existing files', () => {
  const html = renderSettings({ step: 1 });
  assert.match(html, /질문 파일 소스/);
  assert.match(html, /직접 준비한 질문/);
  assert.match(html, /미리 생성한 질문/);
  assert.match(html, /query-gen/);
  assert.match(html, /name="input-mode"/);
  assert.match(html, /이 화면에서 새 질문을 생성하거나 파일을 업로드하지는 않습니다/);
});

test('batch file selection distinguishes loading, empty, failure and valid selection', () => {
  assert.match(renderSettings({ fileStatus: 'loading' }), /role="status"/);
  assert.match(renderSettings({ fileStatus: 'loading' }), /파일 목록을 불러오고 있습니다/);
  assert.match(renderSettings(), /아직 질문 파일이 없습니다/);
  assert.match(renderSettings(), /datas\/queries\/custom/);
  assert.match(renderSettings({ fileStatus: 'error', error: '합성 서버 오류' }), /role="alert"/);
  assert.match(renderSettings({ fileStatus: 'error' }), /파일 목록을 불러오지 못했습니다/);
  assert.match(renderSettings({ serverFiles: ['한글 질문.txt'], selectedFileName: '없음.txt' }), /disabled=""/);
  const selected = renderSettings({ serverFiles: ['한글 질문.txt'], selectedFileName: '한글 질문.txt' });
  assert.doesNotMatch(selected, /disabled=""/);
  assert.match(selected, /name="query-file"/);
  assert.match(selected, /checked=""/);
  assert.match(selected, /완료 후 대시보드로 이동/);
});

test('batch pending does not fabricate a percentage and running keeps bounded real progress', () => {
  const pending = renderSettings({ isRunning: true });
  assert.match(pending, /실행을 요청했습니다/);
  assert.doesNotMatch(pending, /aria-valuenow/);
  const running = renderSettings({ isRunning: true, totalQueries: 4, progress: 50, progressMessage: '2\/4건 종료' });
  assert.match(running, /aria-valuenow="50"/);
  assert.match(running, /50%/);
});

test('a file radio retains its accessible name after selection', () => {
  const before = renderSettings({ serverFiles: ['디자인검증.txt'] });
  const after = renderSettings({ serverFiles: ['디자인검증.txt'], selectedFileName: '디자인검증.txt' });
  for (const html of [before, after]) assert.match(html, /aria-label="디자인검증.txt"/);
  assert.match(after, /checked=""/);
  assert.match(after, /<small[^>]*aria-hidden="true"[^>]*>선택됨<\/small>/);
});

test('module nodes expose failure and long Korean labels without changing graph bounds', () => {
  const oldCss = require.extensions['.css'];
  require.extensions['.css'] = () => {};
  try {
    const { ModuleNode, moduleStatusText } = loadTS('src/pages/TestQuery/TestQueryView.tsx');
    const { ReactFlowProvider } = require('reactflow');
    const label = '검색과 답변을 연결하는 긴 한글 모듈 이름'.repeat(5);
    const html = renderToStaticMarkup(
      React.createElement(
        ReactFlowProvider,
        null,
        React.createElement(ModuleNode, { data: { label, status: 'failed', repetitions: 3 } }),
      ),
    );
    assert.match(html, /실패/);
    assert.match(html, /3회 실행/);
    assert.ok(html.includes(label));
    assert.match(html, /overflow-wrap:anywhere/);
    assert.match(html, /overflow-y:auto/);
    assert.match(html, /pointer-events:all/);
    assert.match(html, /class="nowheel nodrag nopan"/);
    assert.match(html, /height:80px/);
    assert.match(html, /font-size:16px/);
    assert.match(html, /line-height:18px/);
    assert.equal(moduleStatusText('loading'), '실행 중');
    assert.equal(moduleStatusText('pending'), '대기');
  } finally {
    require.extensions['.css'] = oldCss;
  }
});

test('batch recovery never claims completion or retries the evaluation automatically', () => {
  const html = renderSettings({ recoveryNeeded: true, error: '연결 복구 중', selectedFileName: '질문.txt' });
  assert.match(html, /실행 완료 여부를 다시 확인/);
  assert.match(html, /자동으로 다시 보내지는 않습니다/);
  assert.match(html, /결과 다시 불러오기/);
  assert.match(html, /저장된 결과 확인/);
  assert.doesNotMatch(html, /선택한 파일로 평가 실행/);
});

test('waiting for a new question does not present previous metrics as the selected result', () => {
  const oldCss = require.extensions['.css'];
  require.extensions['.css'] = () => {};
  try {
    const { TestQueryView } = loadTS('src/pages/TestQuery/TestQueryView.tsx');
    const html = renderToStaticMarkup(
      React.createElement(TestQueryView, {
        nodes: [],
        edges: [],
        graphBounds: { x: 0, y: 0, width: 320, height: 240 },
        moduleLabels: {},
        onNodesChange() {},
        onEdgesChange() {},
        messages: [],
        activeQuery: '',
        liveMetricsHistory: [],
        metrics: [
          {
            moduleName: 'old',
            queryId: 'previous',
            metrics: [{ name: 'previous error metric', didEval: false, score: null }],
          },
        ],
        handleSendMessage() {},
        handleReset() {},
      }),
    );
    assert.match(html, /아직 평가 지표가 없습니다/);
    assert.doesNotMatch(html, /previous error metric/);
    assert.match(html, /실제로 실행된 순서 · 기록 미수신/);
  } finally {
    require.extensions['.css'] = oldCss;
  }
});
