const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { loadTS } = require('./load-ts.cjs');
const { transport } = require('./request-harness.cjs');

const browser = (language, saved) => ({
  window: { navigator: { language }, localStorage: { getItem: () => saved ?? null, setItem() {} } },
});
const sources = (dir = path.resolve(__dirname, '../src')) =>
  fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const file = path.join(dir, entry.name);
    if (entry.isDirectory()) return sources(file);
    return /\.tsx?$/.test(file) && !file.endsWith('messages.ts') ? [[file, fs.readFileSync(file, 'utf8')]] : [];
  });

test('the browser language picks the dashboard language, unknown ones fall back to English, and a saved choice wins', () => {
  for (const [language, saved, expected] of [
    ['ko-KR', null, 'ko'],
    ['ko', null, 'ko'],
    ['en-US', null, 'en'],
    ['fr-FR', null, 'fr'],
    ['de-AT', null, 'de'],
    ['pt-PT', null, 'pt'],
    ['zh-CN', null, 'zh'],
    ['zh-Hans-SG', null, 'zh'],
    ['zh-TW', null, 'zh-TW'],
    ['zh-Hant-HK', null, 'zh-TW'],
    ['in-ID', null, 'id'],
    ['ar-SA', null, 'en'],
    ['fr-FR', 'ko', 'ko'],
    ['ko-KR', 'en', 'en'],
    ['ko-KR', 'ja', 'ja'],
    ['ko-KR', 'constructor', 'ko'],
  ])
    assert.equal(loadTS('src/i18n/index.ts', browser(language, saved)).getLanguage(), expected, `${language} ${saved}`);
  const ordered = { window: { navigator: { languages: ['ar', 'vi-VN', 'en'], language: 'ar' }, localStorage: { getItem: () => null } } };
  assert.equal(loadTS('src/i18n/index.ts', ordered).getLanguage(), 'vi');
});

test('every language in the selector has a flag, its own name and a complete table', () => {
  const i18n = loadTS('src/i18n/index.ts', browser('ko'));
  const { english } = loadTS('src/i18n/messages.ts');
  const slots = (text) => [...new Set([...text.matchAll(/\{(\d+)/g)].map((m) => m[1]))].sort().join();
  const ids = i18n.locales.map((l) => l.id);
  assert.deepEqual(ids, ['ko', 'en', 'zh', 'zh-TW', 'ja', 'es', 'fr', 'de', 'pt', 'ru', 'vi', 'id']);
  for (const { flag, name } of i18n.locales) {
    assert.match(flag, /^\p{Regional_Indicator}{2}$/u, name);
    assert.ok(name.trim(), flag);
  }
  const header = fs.readFileSync(path.resolve(__dirname, '../src/components/Header/index.tsx'), 'utf8');
  assert.match(header, /\{flag\} \{name\}/);
  const catalog = JSON.parse(
    fs.readFileSync(path.resolve(__dirname, '../../ragang/metrics/profile_data/catalog.json'), 'utf8'),
  );
  const profileCopy = catalog.profiles.flatMap((p) => [p.name.ko, ...p.criteria.map((c) => c.label.ko)]);
  const judge = fs.readFileSync(path.resolve(__dirname, '../src/utils/judge.ts'), 'utf8');
  const notice = judge.match(/ko: '([^']+)'/)[1];
  for (const id of ids.slice(2)) {
    const file = fs.readdirSync(path.resolve(__dirname, '../src/i18n/locales')).find((f) => f === `${id}.ts`);
    assert.ok(file, id);
    const [table] = Object.values(loadTS(`src/i18n/locales/${file}`));
    for (const [ko, text] of Object.entries(table)) {
      assert.ok(text.trim(), `${id}: ${ko}`);
      assert.equal(slots(text), slots(ko), `${id}: ${ko}`);
      assert.notEqual(text, ko, `${id} left Korean copy untranslated: ${ko}`);
    }
    for (const ko of [...Object.keys(english), ...profileCopy, notice])
      assert.ok(Object.hasOwn(table, ko), `${id} is missing: ${ko}`);
  }
});

test('plural words follow each language, and copy from the server falls back to English', () => {
  const fr = loadTS('src/i18n/index.ts', browser('fr'));
  assert.deepEqual(
    [0, 1, 2].map((n) => fr.t('{0}건', n)),
    ['0 échantillon', '1 échantillon', '2 échantillons'],
  );
  const ja = loadTS('src/i18n/index.ts', browser('ja'));
  assert.equal(ja.t('{0}건', 3), '3 サンプル');
  assert.equal(ja.localized({ en: 'General knowledge', ko: '공통 지식 검색' }), '一般的な知識');
  assert.equal(ja.localized({ en: 'My own profile', ko: '내 프로필' }), 'My own profile');
  assert.equal(ja.localized({ en: 'Mine', ko: '내 것', ja: '私の' }), '私の');
  const copy = ja.inEveryLanguage('상위 {0}개 문서의 순위 품질', 'Ranking quality in the top {0}', 5);
  assert.equal(copy.ja, '上位 5 件の順位品質');
  assert.equal(copy.en, 'Ranking quality in the top 5');
  assert.equal(copy.ko, '상위 5개 문서의 순위 품질');
});

test('counts are separated from their words and follow singular and plural', () => {
  const en = loadTS('src/i18n/index.ts', browser('en'));
  const ko = loadTS('src/i18n/index.ts', browser('ko'));
  assert.deepEqual(
    [0, 1, 2].map((n) => en.t('{0}건', n)),
    ['0 samples', '1 sample', '2 samples'],
  );
  assert.deepEqual(
    [0, 1].map((n) => en.t('기록 {0}건', n)),
    ['0 records', '1 record'],
  );
  assert.equal(en.t('실행 {0}개', 1), '1 run');
  assert.equal(ko.t('{0}건', 1), '1건');
  assert.equal(ko.t('기록 {0}건', 0), '기록 0건');
});

test('every translated message has English copy with the same values, and no unit is glued to a number', () => {
  const { english } = loadTS('src/i18n/messages.ts');
  const slots = (text) => [...new Set([...text.matchAll(/\{(\d+)/g)].map((m) => m[1]))].sort().join();
  for (const [ko, en] of Object.entries(english)) {
    assert.ok(en.trim(), ko);
    assert.equal(slots(en), slots(ko), ko);
    // The optional heading before a question ends with its own line break.
    if (ko !== '{0}질문: {1}\n{2}') assert.doesNotMatch(en, /\{\d+\}[A-Za-z]/, ko);
  }
  for (const [file, source] of sources()) {
    for (const [, key] of source.matchAll(/\bt\(\s*'((?:[^'\\]|\\.)+)'/g))
      assert.ok(Object.hasOwn(english, Function(`return '${key}'`)()), `${path.basename(file)}: ${key}`);
    assert.doesNotMatch(source, /\}\s*\n\s*\{t\('(?:개|건|회|자|초|회차|단계)/, path.basename(file));
  }
});

test('an API key is sent once on an open connection and never waits in the queue', () => {
  const link = transport();
  assert.equal(link.socket.send({ topic: 'set-judge-key', provider: 'openai', api_key: 'fake' }), false);
  link.open();
  assert.ok(!link.sent().some((m) => m.topic === 'set-judge-key'));
  assert.equal(link.socket.send({ topic: 'set-judge-key', provider: 'openai', api_key: 'fake' }), true);
  assert.equal(link.sent().filter((m) => m.topic === 'set-judge-key').length, 1);
});

test('changing the judge provider never carries a local model or address to a cloud API', () => {
  const { chooseProvider } = loadTS('src/pages/Dashboard/EvaluatorSelection.tsx');
  const local = { metrics: ['ragas.faithfulness'], model: 'qwen', endpoint: 'http://127.0.0.1:9/v1' };
  const cloud = chooseProvider(local, local, { key: 'anthropic', suggested_model: 'suggested' });
  assert.deepEqual(cloud, { metrics: local.metrics, model: 'suggested', provider: 'anthropic' });
  assert.deepEqual(chooseProvider(cloud, local, { key: 'local', suggested_model: '' }), local);
  const saved = { metrics: [], model: 'mine', provider: 'openai', endpoint: 'https://api.openai.com/v1' };
  assert.equal(chooseProvider(local, saved, { key: 'openai', suggested_model: '' }).model, 'mine');
  assert.equal(
    chooseProvider(saved, saved, { key: 'local', suggested_model: '' }).endpoint,
    'http://127.0.0.1:11434/v1',
  );
});

const metric = (key, model, extra = {}) => ({
  name: key,
  score: 1,
  didEval: true,
  unit: 'ratio',
  scope: { toolkit_metric: key },
  evaluator: { implementation: 'ragang.toolkits.scoring.ToolkitMetric', settings: model ? { model } : {} },
  ...extra,
});

test('only results decided by a model are recognised as judged', () => {
  const { isJudgeMetric } = loadTS('src/utils/judge.ts');
  const builtin = (implementation) => ({ name: 'm', score: 1, didEval: true, unit: '', evaluator: { implementation } });
  assert.equal(isJudgeMetric(metric('ragas.faithfulness', 'qwen')), true);
  assert.equal(isJudgeMetric(metric('ragas.exact_match')), false);
  assert.equal(isJudgeMetric(builtin('ragang.metrics.builtin.generator.llm_based.Faithfulness')), true);
  assert.equal(isJudgeMetric(builtin('ragang.metrics.builtin.retriever.non_llm_based.JaccardSimilarityMetric')), false);
});

test('the judge notice accompanies judged scores and their evidence, and not calculated scores', () => {
  const korean = /모델이 판정한 결과라 정확하지 않을 수 있어요/;
  const { EvaluatorResults } = loadTS('src/pages/Dashboard/EvaluatorSelection.tsx');
  const { MetricDetails } = loadTS('src/components/MetricDetails.tsx');
  const results = (m) =>
    renderToStaticMarkup(
      React.createElement(EvaluatorResults, {
        run: { modules: [{ queries: [{ queryId: 'q', query: 'q', metrics: [m] }] }] },
      }),
    );
  assert.match(results(metric('ragas.faithfulness', 'qwen')).split('<table>')[0], korean);
  assert.doesNotMatch(results(metric('ragas.exact_match')), korean);
  const details = (m) => renderToStaticMarkup(React.createElement(MetricDetails, { metric: m }));
  assert.match(
    details(metric('ragchecker.faithfulness', 'qwen', { evidence: [{ claim: 'c', grounded: true }] })),
    korean,
  );
  assert.match(
    details(
      metric('ragas.exact_match', undefined, { scope: { toolkit_metric: 'ragas.exact_match', carried_from_run: 'r' } }),
    ),
    /이전 평가에서 가져온 결과입니다/,
  );
});

test('the notice uses the wording sent by the backend and ignores malformed values', () => {
  const { getJudgeNotice, receiveJudgeNotice } = loadTS('src/utils/judge.ts');
  receiveJudgeNotice(undefined);
  receiveJudgeNotice({ ko: 3 });
  assert.match(getJudgeNotice().ko, /정확하지 않을 수 있어요/);
  receiveJudgeNotice({ ko: '새 안내', en: 'New notice' });
  assert.deepEqual(getJudgeNotice(), { ko: '새 안내', en: 'New notice' });
});
