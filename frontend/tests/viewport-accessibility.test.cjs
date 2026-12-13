const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');

test('the Korean application document allows users to zoom on small screens', () => {
  const html = fs.readFileSync(path.join(__dirname, '../public/index.html'), 'utf8');
  assert.match(html, /<html[^>]*lang="ko"/);
  const viewport = html.match(/<meta[^>]*name="viewport"[^>]*content="([^"]+)"/);
  assert.ok(viewport, 'A device viewport is needed for responsive controls');
  assert.match(viewport[1], /width=device-width/);
  assert.doesNotMatch(viewport[1], /user-scalable\s*=\s*(?:no|0)|maximum-scale\s*=\s*1(?:\D|$)/i);
});

test('phone question selection owns a full row and three execution statistics share the following row', () => {
  const React = require('react');
  const { renderToStaticMarkup } = require('react-dom/server');
  const { ServerStyleSheet } = require('styled-components');
  const { loadTS } = require('./load-ts.cjs');
  const { SelectionBar, Stats } = loadTS('src/pages/TestQuery/TestQuery.styled.ts');
  const sheet = new ServerStyleSheet();
  const question = '질문 12 · 한글 질문 제목이 길어도 선택란의 전체 너비를 사용할 수 있어야 합니다';
  try {
    const html = renderToStaticMarkup(
      sheet.collectStyles(
        React.createElement(
          SelectionBar,
          {},
          React.createElement(
            'label',
            {},
            '상태를 볼 질문',
            React.createElement(
              'select',
              { defaultValue: 'selected', 'aria-label': '상태를 볼 질문' },
              React.createElement('option', { value: 'selected' }, question),
            ),
          ),
          React.createElement(
            Stats,
            {},
            ...['선언된 모듈', '관측된 실행 단계', '추가 반복 실행'].map((label) =>
              React.createElement('div', { key: label }, React.createElement('strong', {}, '12'), label),
            ),
          ),
        ),
      ),
    );
    const css = sheet.getStyleTags();
    assert.ok(html.includes(question));
    assert.match(css, /@media \(max-width:\s*640px\)/);
    assert.match(css, />label\{width:100%;flex:0 0 100%;/);
    assert.match(css, /width:100%;flex:0 0 100%;display:grid;grid-template-columns:repeat\(3, minmax\(0, 1fr\)\)/);
    assert.match(css, /select\{min-width:0;/);
  } finally {
    sheet.seal();
  }
});
