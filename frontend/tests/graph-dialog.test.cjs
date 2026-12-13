const assert = require('node:assert/strict');
const test = require('node:test');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { ServerStyleSheet } = require('styled-components');
const { loadTS } = require('./load-ts.cjs');
const { GraphDialog, activateGraphDialog } = loadTS('src/pages/TestQuery/GraphDialog.tsx');
const { GraphCanvas } = loadTS('src/pages/TestQuery/TestQuery.styled.ts');

const canvasCSS = (expanded) => {
  const sheet = new ServerStyleSheet();
  try {
    renderToStaticMarkup(sheet.collectStyles(React.createElement(GraphCanvas, { $expanded: expanded })));
    return sheet.getStyleTags();
  } finally {
    sheet.seal();
  }
};

test('normal graph reserves its real desktop/mobile height instead of shrinking in an auto-sized flex panel', () => {
  const normal = canvasCSS(false),
    expanded = canvasCSS(true);
  assert.match(normal, /height:560px;min-height:320px;flex:0 0 auto;/);
  assert.match(normal, /@media\s*\(max-width:\s*640px\)[\s\S]*height:440px;/);
  assert.match(expanded, /height:auto;min-height:180px;flex:1 1 0;/);
});

test('expanded graph names its modal dialog and description for assistive technology', () => {
  const html = renderToStaticMarkup(
    React.createElement(
      GraphDialog,
      {
        id: 'graph',
        titleId: 'graph-title',
        descriptionId: 'graph-description',
        onClose() {},
        returnFocusRef: { current: null },
      },
      React.createElement('h2', { id: 'graph-title' }, '모듈 흐름'),
      React.createElement('p', { id: 'graph-description' }, '선언된 연결'),
    ),
  );
  assert.match(html, /role="dialog"/);
  assert.match(html, /aria-modal="true"/);
  assert.match(html, /aria-labelledby="graph-title"/);
  assert.match(html, /aria-describedby="graph-description"/);
  assert.match(html, /tabindex="-1"/);
});

test('expanded graph traps Tab, closes on Escape and restores the newly mounted normal-view trigger', () => {
  const listeners = new Map();
  const doc = {
    activeElement: null,
    body: { style: { overflow: 'auto' }, children: [] },
    addEventListener(type, callback) {
      listeners.set(type, callback);
    },
    removeEventListener(type, callback) {
      if (listeners.get(type) === callback) listeners.delete(type);
    },
  };
  const node = (parent = null) => ({
    parentElement: parent,
    tagName: 'BUTTON',
    hidden: false,
    isConnected: true,
    attrs: new Map(),
    contains(target) {
      for (let current = target; current; current = current.parentElement) if (current === this) return true;
      return false;
    },
    hasAttribute(key) {
      return this.attrs.has(key);
    },
    getAttribute(key) {
      return this.attrs.get(key) ?? null;
    },
    setAttribute(key, value) {
      this.attrs.set(key, value);
    },
    removeAttribute(key) {
      this.attrs.delete(key);
    },
    focus() {
      doc.activeElement = this;
    },
  });
  const app = node(),
    overlay = node(),
    dialog = node(overlay),
    first = node(dialog),
    last = node(dialog),
    oldTrigger = node(app),
    newTrigger = node(app);
  dialog.querySelectorAll = () => [first, last];
  doc.body.children = [app, overlay];
  doc.activeElement = oldTrigger;
  let closes = 0;
  const cleanup = activateGraphDialog(
    dialog,
    () => closes++,
    () => newTrigger,
    doc,
  );
  assert.equal(app.hasAttribute('inert'), true);
  assert.strictEqual(doc.activeElement, first);
  assert.equal(doc.body.style.overflow, 'hidden');
  const key = (key, shiftKey = false) =>
    listeners.get('keydown')({ key, shiftKey, preventDefault() {}, stopPropagation() {} });
  first.focus();
  key('Tab', true);
  assert.strictEqual(doc.activeElement, last);
  key('Tab');
  assert.strictEqual(doc.activeElement, first);
  key('Escape');
  assert.equal(closes, 1);
  oldTrigger.isConnected = false;
  cleanup();
  assert.strictEqual(doc.activeElement, newTrigger);
  assert.equal(doc.body.style.overflow, 'auto');
  assert.equal(app.hasAttribute('inert'), false);
  assert.equal(listeners.size, 0);
});
