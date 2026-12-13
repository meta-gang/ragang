const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const test = require('node:test');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { StaticRouter } = require('react-router-dom/server');
const { ServerStyleSheet } = require('styled-components');
const { loadTS } = require('./load-ts.cjs');

const { AppLayout } = loadTS('src/components/Header/index.tsx');
function shell(location) {
  const styles = new ServerStyleSheet();
  try {
    const html = renderToStaticMarkup(
      styles.collectStyles(
        React.createElement(
          StaticRouter,
          { location },
          React.createElement(AppLayout, null, React.createElement('h1', null, '선택한 평가를 확인하세요')),
        ),
      ),
    );
    return { html, css: styles.getStyleTags() };
  } finally {
    styles.seal();
  }
}

test('application shell has one main landmark, a skip link and active workspace navigation', () => {
  for (const [route, name] of [
    ['/dashboard', '평가 결과'],
    ['/test', '실시간 검증'],
    ['/run-queries', '일괄 평가'],
  ]) {
    const { html } = shell(route);
    assert.equal((html.match(/<main\b/g) || []).length, 1);
    assert.match(html, /href="#main-content"[^>]*>본문으로 바로가기/);
    assert.match(html, /<main[^>]*id="main-content"[^>]*tabindex="-1"/);
    assert.match(html, /<nav[^>]*aria-label="주요 메뉴"/);
    const current = html.match(/<a(?=[^>]*aria-current="page")(?=[^>]*href="([^"]+)")[^>]*>([\s\S]*?)<\/a>/g) || [];
    // On the dashboard route the brand and the dashboard entry are both active links.
    assert.ok(current.some((link) => link.includes(name)));
    assert.match(html, /RAGANG 홈/);
    assert.doesNotMatch(html, /RAG Evaluation Platform|On-Premise Document AI/);
  }
});

test('skip link moves focus to main without replacing the HashRouter route', () => {
  const skipLink = AppLayout({ children: null }).props.children[0];
  const location = { hash: '#/dashboard' };
  let defaultPrevented = false;
  const calls = [];
  skipLink.props.onClick({
    preventDefault() {
      defaultPrevented = true;
    },
    currentTarget: {
      ownerDocument: {
        getElementById(id) {
          assert.equal(id, 'main-content');
          return {
            focus() {
              calls.push('focus');
            },
            scrollIntoView(options) {
              calls.push(options);
            },
          };
        },
      },
    },
  });
  // Simulate the browser's default anchor navigation only when it was not canceled.
  if (!defaultPrevented) location.hash = skipLink.props.href;
  assert.equal(defaultPrevented, true);
  assert.equal(location.hash, '#/dashboard');
  assert.deepEqual(calls, ['focus', { block: 'start' }]);
});

test('workspace shell switches to a compact header without a fixed desktop width on smaller viewports', () => {
  const { css } = shell('/dashboard');
  assert.match(css, /grid-template-columns:208px minmax\(0, 1fr\)/);
  assert.match(css, /max-width:\s*960px/);
  assert.match(css, /grid-template-columns:minmax\(0, 1fr\)/);
  assert.match(css, /max-width:\s*640px/);
  assert.match(css, /grid-template-columns:repeat\(3, minmax\(0, 1fr\)\)/);
  assert.match(css, /min-width:0/);
});

test('technical information stays collapsed and retains complete raw identifiers', () => {
  const { TechnicalDetails } = loadTS('src/components/TechnicalDetails.tsx');
  const html = renderToStaticMarkup(
    React.createElement(TechnicalDetails, {
      entries: [
        ['실행 ID', 'complete-recorded-run-id'],
        ['없는 값', null],
        ['구성', { judge: 'local-model' }],
      ],
    }),
  );
  assert.match(html, /data-technical-details/);
  assert.doesNotMatch(html, /<details[^>]*open/);
  assert.match(html, /complete-recorded-run-id/);
  assert.match(html, /local-model/);
  assert.doesNotMatch(html, /없는 값/);
});

test('progress exposes the actual known amount and never invents a percentage while preparing', () => {
  const { ProgressBar } = loadTS('src/components/ProgressBar/index.tsx');
  const preparing = renderToStaticMarkup(React.createElement(ProgressBar, { message: '질문을 준비합니다' }));
  assert.match(preparing, /role="progressbar"/);
  assert.match(preparing, /aria-valuetext="준비 중"/);
  assert.doesNotMatch(preparing, /aria-valuenow|NaN|0%/);
  const running = renderToStaticMarkup(React.createElement(ProgressBar, { progress: 50, message: '평가 중' }));
  assert.match(running, /aria-valuenow="50"/);
  assert.match(running, /50%/);
  const bounded = renderToStaticMarkup(React.createElement(ProgressBar, { progress: 120, message: '완료' }));
  assert.match(bounded, /aria-valuenow="100"/);
});

test('shared action and accordion keep native keyboard controls and visible labels', () => {
  const { IconButton } = loadTS('src/components/Button/index.tsx');
  const action = renderToStaticMarkup(
    React.createElement(IconButton, { label: '실행하기', onClick() {}, disabled: true }),
  );
  assert.match(action, /type="button"/);
  assert.match(action, /disabled=""/);
  assert.match(action, /실행하기/);
  assert.doesNotMatch(action, /tintcolor|borderradius/);
  const { Accordion } = loadTS('src/components/Accordion/index.tsx');
  const accordion = renderToStaticMarkup(React.createElement(Accordion, { title: '평가한 질문' }, '실제 결과'));
  assert.match(accordion, /type="button"/);
  assert.match(accordion, /aria-expanded="false"/);
  assert.match(accordion, /aria-controls=/);
});

test('the inspected Korean font and complete OFL license are bundled locally', () => {
  const assets = path.join(__dirname, '..', 'src/assets/fonts');
  const metadata = JSON.parse(fs.readFileSync(path.join(assets, 'Pretendard-metadata.json'), 'utf8'));
  const font = fs.readFileSync(path.join(assets, metadata.file));
  assert.equal(font.subarray(0, 4).toString(), 'wOF2');
  assert.equal(crypto.createHash('sha256').update(font).digest('hex'), metadata.sha256);
  assert.equal(metadata.modern_hangul_syllables, 11172);
  assert.equal(metadata.unicode_cmap_entries, 14336);
  assert.ok(metadata.axes.wght.minimum <= 400 && metadata.axes.wght.maximum >= 700);
  assert.equal(metadata.modified, false);
  const license = fs.readFileSync(path.join(assets, metadata.license_file), 'utf8');
  assert.match(license, /Copyright \(c\) 2021, Kil Hyung-jin/);
  assert.match(license, /SIL OPEN FONT LICENSE Version 1\.1/);
  const style = fs.readFileSync(path.join(__dirname, '..', 'src/globals/styles/GlobalStyle.ts'), 'utf8');
  assert.match(style, /format\('woff2'\)/);
  assert.match(style, /font-weight: 400 700/);
  assert.doesNotMatch(style, /format\('truetype'\)|https?:\/\/|@import/);
  const { html } = shell('/dashboard');
  assert.match(html, /글꼴 라이선스/);
  assert.match(html, /Pretendard-LICENSE\.txt/);
});
