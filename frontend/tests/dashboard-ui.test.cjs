const assert = require('node:assert/strict');
const test = require('node:test');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { loadTS } = require('./load-ts.cjs');
const { dashboardFixture } = require('./dashboard-fixture.cjs');
const { DashboardView } = loadTS('src/pages/Dashboard/DashboardView.tsx');
const { MetricDialog, activateDialog } = loadTS('src/pages/Dashboard/MetricDialog.tsx');
const { metricIdentity } = loadTS('src/pages/Dashboard/analysis.ts');
const withoutTechnical = (html) => html.replace(/<details[^>]*data-technical-details[^>]*>[\s\S]*?<\/details>/g, '');

const findElement = (element, predicate) => {
  if (!element || typeof element !== 'object') return null;
  if (predicate(element)) return element;
  return React.Children.toArray(element.props?.children)
    .map((child) => findElement(child, predicate))
    .find(Boolean);
};

test('dashboard separates question outcomes from evaluator completion without losing zero or units', () => {
  const props = dashboardFixture(),
    html = renderToStaticMarkup(React.createElement(DashboardView, props));
  assert.match(html, /질문 실행 성공<\/h3><p[^>]*>1<\/p>/);
  assert.match(html, /질문 실행 실패<\/h3><p[^>]*>1<\/p>/);
  assert.match(html, /평가 완료<\/h3><p[^>]*>2<\/p>/);
  assert.match(html, /미평가<\/h3><p[^>]*>1<\/p>/);
  assert.match(html, /66.7%/);
  assert.match(html, /Groundedness \[0 to 1\]/);
  assert.match(html, /Distance \[cosine distance\]/);
  assert.match(html, /0.000/);
  assert.match(html, /평가에 필요한 문서가 없습니다/);
  assert.match(html, /관측된 근거/);
  assert.match(html, /추정 원인과 다음 확인/);
  assert.doesNotMatch(withoutTechnical(html), /opaque-|종합 점수|전체 품질 점수|Overall Score|Lowest Module/);
});

test('keyboard score selector returns the exact histogram bin and supports clearing its filter', () => {
  const bin = { range: '0–1', start: 0, end: 1, count: 1, includeEnd: false },
    selected = [];
  const props = dashboardFixture({
    zoomedMetric: metricIdentity(dashboardFixture().detailedQueryData[0].metric),
    zoomedFrequencyData: [bin],
    selectedScoreRange: [0, 1],
    handleFrequencyBarClick: (value) => selected.push(value),
  });
  const tree = DashboardView(props),
    control = findElement(tree, (el) => el.props?.['aria-label'] === '점수 구간 선택');
  assert.ok(control);
  assert.equal(control.props.value, '0');
  control.props.onChange({ target: { value: '0' } });
  assert.strictEqual(selected[0], bin);
  control.props.onChange({ target: { value: '' } });
  assert.equal(selected[1], null);
  const html = renderToStaticMarkup(React.createElement(DashboardView, props));
  assert.match(html, /role="dialog"/);
  assert.match(html, /aria-modal="true"/);
  assert.match(html, /0.000/);
  assert.doesNotMatch(withoutTechnical(html), /opaque-/);
});

test('metric dialog names its title and description for assistive technology', () => {
  const html = renderToStaticMarkup(
    React.createElement(
      MetricDialog,
      { title: 'Groundedness [0 to 1]', description: '실행 2 · 답변 생성', onClose() {} },
      React.createElement('p', {}, '평가 근거'),
    ),
  );
  const label = /aria-labelledby="([^"]+)"/.exec(html)[1],
    description = /aria-describedby="([^"]+)"/.exec(html)[1];
  assert.ok(html.includes(`id="${label}"`));
  assert.match(html, />Groundedness \[0 to 1\]<\/h2>/);
  assert.ok(html.includes(`id="${description}"`));
  assert.match(html, />실행 2 · 답변 생성<\/p>/);
  assert.match(html, /aria-label="상세 닫기"/);
});

function dialogFixture() {
  const listeners = new Map(),
    doc = {
      activeElement: null,
      body: { style: { overflow: 'auto' }, children: [] },
      addEventListener(type, fn) {
        listeners.set(type, fn);
      },
      removeEventListener(type, fn) {
        if (listeners.get(type) === fn) listeners.delete(type);
      },
    };
  const node = (parent = null, extra = {}) => ({
    parentElement: parent,
    tagName: 'BUTTON',
    isConnected: true,
    hidden: false,
    attrs: new Map(),
    contains(target) {
      for (let current = target; current; current = current.parentElement) if (current === this) return true;
      return false;
    },
    getAttribute(name) {
      return this.attrs.get(name) ?? null;
    },
    hasAttribute(name) {
      return this.attrs.has(name);
    },
    setAttribute(name, value) {
      this.attrs.set(name, value);
    },
    removeAttribute(name) {
      this.attrs.delete(name);
    },
    focus() {
      doc.activeElement = this;
    },
    ...extra,
  });
  const app = node(),
    trigger = node(app),
    overlay = node(),
    dialog = node(overlay),
    first = node(dialog),
    last = node(dialog),
    closed = node(dialog, { tagName: 'DETAILS', open: false }),
    summary = node(closed, { tagName: 'SUMMARY' }),
    hidden = node(closed);
  closed.firstElementChild = summary;
  dialog.querySelectorAll = () => [first, last, summary, hidden];
  const alreadyInert = node();
  alreadyInert.setAttribute('inert', '');
  doc.body.children = [app, overlay, alreadyInert];
  doc.activeElement = trigger;
  const key = (key, shiftKey = false) => {
    const event = {
      key,
      shiftKey,
      prevented: false,
      stopped: false,
      preventDefault() {
        this.prevented = true;
      },
      stopPropagation() {
        this.stopped = true;
      },
    };
    listeners.get('keydown')(event);
    return event;
  };
  return { doc, listeners, app, dialog, trigger, first, last, summary, hidden, alreadyInert, key };
}

test('dialog traps keyboard focus, skips closed evidence, handles Escape, and restores the invoking control', () => {
  const f = dialogFixture();
  let closes = 0;
  const cleanup = activateDialog(f.dialog, () => closes++, f.doc);
  assert.strictEqual(f.doc.activeElement, f.first);
  assert.equal(f.doc.body.style.overflow, 'hidden');
  assert.equal(f.app.hasAttribute('inert'), true);
  f.first.focus();
  assert.equal(f.key('Tab', true).prevented, true);
  assert.strictEqual(f.doc.activeElement, f.summary);
  f.summary.focus();
  assert.equal(f.key('Tab').prevented, true);
  assert.strictEqual(f.doc.activeElement, f.first);
  f.trigger.focus();
  f.listeners.get('focusin')({ target: f.trigger });
  assert.strictEqual(f.doc.activeElement, f.first);
  const escape = f.key('Escape');
  assert.equal(closes, 1);
  assert.equal(escape.prevented, true);
  assert.equal(escape.stopped, true);
  cleanup();
  assert.equal(f.doc.body.style.overflow, 'auto');
  assert.strictEqual(f.doc.activeElement, f.trigger);
  assert.equal(f.app.hasAttribute('inert'), false);
  assert.equal(f.alreadyInert.hasAttribute('inert'), true);
  assert.equal(f.listeners.size, 0);
});

test('an empty dialog keeps focus on its dialog container without leaking to the page', () => {
  const f = dialogFixture();
  f.dialog.querySelectorAll = () => [];
  const cleanup = activateDialog(f.dialog, () => {}, f.doc);
  assert.strictEqual(f.doc.activeElement, f.dialog);
  assert.equal(f.key('Tab').prevented, true);
  assert.strictEqual(f.doc.activeElement, f.dialog);
  cleanup();
});

test('an unavailable comparison remains explicit rather than appearing as a zero difference', () => {
  const props = dashboardFixture();
  props.comparisons = props.comparisons.map((row) => ({
    ...row,
    baselineMean: null,
    candidateMean: null,
    delta: null,
    evaluatorVerified: false,
    evaluatedPairs: 0,
  }));
  const html = renderToStaticMarkup(React.createElement(DashboardView, props));
  assert.match(html, /판정자 동일성 미확인 · 비교 불가/);
  assert.match(html, /미평가<\/td>/);
  assert.match(html, /비교 불가<\/td>/);
});

test('averaged question scores label the boundary of their retained evidence', () => {
  const props = dashboardFixture({ aggregation: 'query' });
  props.zoomedMetric = metricIdentity(props.detailedQueryData[0].metric);
  const html = renderToStaticMarkup(React.createElement(DashboardView, props));
  assert.match(html, /표시 점수는 질문별 실행 평균/);
  assert.match(html, /답변·근거·범위는 집계에서 마지막으로 사용된 평가 기록/);
});

test('a legacy unevaluated record without a failure message does not imply a numeric score', () => {
  const { MetricDetails } = loadTS('src/components/MetricDetails.tsx');
  const html = renderToStaticMarkup(
    React.createElement(MetricDetails, { metric: { name: 'Legacy', unit: '', score: null, didEval: false } }),
  );
  assert.match(html, /미평가 사유/);
  assert.match(html, /구체적인 사유가 기록되지 않았습니다/);
  assert.match(html, /유효한 평가 점수가 없습니다/);
  assert.doesNotMatch(html, /이 값은 해당 지표의 계산 결과/);
});

test('empty dashboard provides working next-action routes using the same workspace names', () => {
  const { StaticRouter } = require('react-router-dom/server');
  const { DashboardEmptyState } = loadTS('src/pages/Dashboard/DashboardEmptyState.tsx');
  const html = renderToStaticMarkup(
    React.createElement(
      StaticRouter,
      { location: '/dashboard' },
      React.createElement(DashboardEmptyState, { loaded: true }),
    ),
  );
  assert.match(html, /첫 평가 실행을 시작하세요/);
  assert.match(html, /href="\/test"[^>]*>[\s\S]*?실시간 검증 열기/);
  assert.match(html, /href="\/run-queries"[^>]*>[\s\S]*?질문 파일 평가/);
  assert.doesNotMatch(html, /질문 테스트|Test Query|Run Queries/);
});

test('unverified judge source attribution remains explicit through normalization and evidence rendering', () => {
  const { normalizeMetric } = loadTS('src/pages/Dashboard/transformData.ts');
  const { MetricDetails } = loadTS('src/components/MetricDetails.tsx');
  const metric = normalizeMetric({
    metric: 'Groundedness',
    unit: '0 to 1',
    score: 0,
    did_eval: true,
    evidence: [{ claim: '주장', grounded: true, source_attribution_verified: false, source_document_indices: [0] }],
  });
  assert.equal(metric.evidence[0].source_attribution_verified, false);
  assert.equal(metric.didEval, true);
  assert.equal(metric.score, 0);
  const html = renderToStaticMarkup(React.createElement(MetricDetails, { metric }));
  assert.match(html, /판정자가 남긴 주장별 평가/);
  assert.match(html, /근거 있음 \(판정\)/);
  assert.match(html, /인용 정확성은 검증하지 않음/);
  const malformed = normalizeMetric({
    metric: 'm',
    unit: '',
    did_eval: true,
    score: 0,
    evidence: [{ source_attribution_verified: 'true' }],
  });
  assert.equal(malformed.evidence[0].source_attribution_verified, undefined);
});

test('context and abstention verdicts use their own titles and neutral language in both locales', () => {
  const { normalizeMetric } = loadTS('src/pages/Dashboard/transformData.ts');
  const rows = [
    [
      'context_sufficiency',
      'sufficient',
      false,
      '확인한 자료로 답할 수 있나요?',
      '근거가 부족함',
      'Do the reviewed sources answer the question?',
      'insufficient evidence',
    ],
    [
      'context_sufficiency',
      'sufficient',
      true,
      '확인한 자료로 답할 수 있나요?',
      '근거가 충분함',
      'Do the reviewed sources answer the question?',
      'enough evidence',
    ],
    [
      'answer_abstention',
      'abstained',
      false,
      '실제로 답변했나요?',
      '답변을 시도했어요',
      'Did the system answer?',
      'tried to answer',
    ],
    [
      'answer_abstention',
      'abstained',
      true,
      '실제로 답변했나요?',
      '답변을 보류했어요',
      'Did the system answer?',
      'declined to answer',
    ],
  ];
  for (const locale of ['ko', 'en']) {
    const { MetricDetails } = loadTS('src/components/MetricDetails.tsx', {
      window: { navigator: { language: locale } },
    });
    for (const [signal, field, flag, koTitle, koVerdict, enTitle, enVerdict] of rows) {
      const metric = normalizeMetric({
        metric: 'custom',
        unit: 'binary',
        score: Number(flag),
        did_eval: true,
        scope: { signal, documents_truncated: true, documents_total: 6, documents_evaluated: 3 },
        evidence: [{ [field]: flag, reason: 'recorded reason' }],
      });
      assert.equal(metric.evidence[0][field], flag);
      const html = renderToStaticMarkup(React.createElement(MetricDetails, { metric }));
      for (const label of locale === 'ko' ? [koTitle, koVerdict] : [enTitle, enVerdict])
        assert.ok(html.includes(label));
      assert.match(html, /recorded reason/);
      assert.match(html, locale === 'ko' ? /일부 입력만 평가/ : /[Pp]art|subset/i);
      assert.doesNotMatch(html, /주장 1|Claim 1|판정자가 남긴 주장별 평가|Judge verdicts by claim/);
    }
  }
});

test('legacy judge records, absent reasons, inconsistent and failed verdicts stay distinguishable', () => {
  const { MetricDetails } = loadTS('src/components/MetricDetails.tsx');
  const render = (values) =>
    renderToStaticMarkup(
      React.createElement(MetricDetails, {
        metric: {
          name: 'Answer Abstention',
          unit: 'binary',
          score: 0,
          didEval: true,
          ...values,
        },
      }),
    );
  assert.match(render({}), /답변을 시도했어요[\s\S]*판정 이유가 기록되지 않았습니다/);
  for (const evidence of [[], [{ sufficient: false, judge_assertion: true }]]) {
    const html = render({ name: 'Context Sufficiency', scope: { signal: 'context_sufficiency' }, evidence });
    assert.match(html, /확인한 자료로 답할 수 있나요\?[\s\S]*근거가 부족함[\s\S]*판정 이유가 기록되지 않았습니다/);
    assert.doesNotMatch(html, /주장 1/);
  }
  assert.doesNotMatch(
    render({ evidence: [{ abstained: true, reason: 'conflict' }] }),
    /답변을 시도했어요|답변을 보류했어요/,
  );
  const failed = render({
    didEval: false,
    score: null,
    failure: { type: 'invalid_judge_output', message: 'invalid reply' },
  });
  assert.match(failed, /측정 실패 사유[\s\S]*invalid reply/);
  assert.doesNotMatch(failed, /답변을 시도했어요|답변을 보류했어요|판정 이유가 기록되지 않았습니다/);
  const unknown = render({ name: 'Legacy metric', evidence: [{ reason: 'legacy note' }] });
  assert.match(unknown, /legacy note/);
  assert.doesNotMatch(unknown, /판정자가 남긴 주장별 평가|실제로 답변했나요\?/);
});

test('lexical scores explain word overlap and negation only for a recorded analyzer', () => {
  const { normalizeMetric } = loadTS('src/pages/Dashboard/transformData.ts');
  for (const locale of ['ko', 'en']) {
    const { MetricDetails } = loadTS('src/components/MetricDetails.tsx', {
      window: { navigator: { language: locale } },
    });
    const render = (scope) =>
      renderToStaticMarkup(
        React.createElement(MetricDetails, {
          metric: normalizeMetric({
            metric: 'Lexical score',
            unit: 'score',
            did_eval: true,
            score: 1,
            scope,
          }),
        }),
      );
    const explanation = locale === 'ko' ? /겹치는 단어를 셉니다.*가능하지 않음/ : /counts shared words.*not allowed/;
    assert.match(render({ lexical_analyzer: 'regex/default-stopwords/v1' }), explanation);
    assert.doesNotMatch(render({}), explanation);
    assert.doesNotMatch(render({ lexical_analyzer: ' ' }), explanation);
  }
});
