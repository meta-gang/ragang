const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const React = require('react');
const { loadTS } = require('./load-ts.cjs');
let sequence = 0;
function transport() {
  const connections = [],
    timers = [];
  class WS {
    static OPEN = 1;
    static CONNECTING = 0;
    constructor(url) {
      this.url = url;
      this.readyState = 0;
      this.sent = [];
      connections.push(this);
    }
    send(value) {
      this.sent.push(JSON.parse(value));
    }
    close() {
      this.readyState = 3;
      this.onclose?.();
    }
  }
  const { SocketClient } = loadTS('src/apis/socket.ts', {
    WebSocket: WS,
    window: undefined,
    document: undefined,
    crypto: { randomUUID: () => `00000000-0000-4000-8000-${String(++sequence).padStart(12, '0')}` },
    setTimeout: (callback) => {
      timers.push(callback);
      return timers.length;
    },
    clearTimeout() {},
  });
  const socket = new SocketClient('ws://127.0.0.1:8081');
  const open = () => {
    socket.connect();
    const ws = connections.at(-1);
    ws.readyState = WS.OPEN;
    ws.onopen();
    return ws;
  };
  const receive = (data) => connections.at(-1).onmessage({ data: JSON.stringify(data) });
  const sent = () => connections.flatMap((ws) => ws.sent);
  return { socket, open, receive, sent, connections, timers, WS };
}
function pageHarness(page = 'TestQuery', link = transport(), recoilInitial, locationState, historyOnly = false) {
  let cursor = 0,
    version = 0;
  const slots = [],
    effects = [],
    navigations = [];
  const hooks = {
    ...React,
    useState(initial) {
      const index = cursor++;
      if (!slots[index]) {
        const slot = { value: typeof initial === 'function' ? initial() : initial };
        slot.set = (value) => {
          const next = typeof value === 'function' ? value(slot.value) : value;
          if (!Object.is(next, slot.value)) {
            slot.value = next;
            version++;
          }
        };
        slots[index] = slot;
      }
      return [slots[index].value, slots[index].set];
    },
    useRef(initial) {
      return hooks.useState(() => ({ current: initial }))[0];
    },
    useMemo(callback) {
      return callback();
    },
    useCallback(callback, dependencies) {
      const index = cursor++,
        previous = slots[index];
      if (!previous || dependencies.some((value, i) => value !== previous.dependencies[i]))
        slots[index] = { dependencies, callback };
      return slots[index].callback;
    },
    useEffect(callback, dependencies) {
      const index = cursor++,
        previous = slots[index];
      if (!previous || !dependencies || dependencies.some((value, i) => value !== previous.dependencies?.[i])) {
        slots[index] = { dependencies, cleanup: previous?.cleanup };
        effects.push(() => {
          slots[index].cleanup?.();
          slots[index].cleanup = callback();
        });
      }
    },
  };
  const initial = recoilInitial || {
    messages: [],
    metrics: [],
    moduleStatuses: {},
    liveMetricsHistory: [],
    processedQueryIds: [],
  };
  let recoilValue = recoilInitial || [];
  const setRecoil = (value) => {
    const next = typeof value === 'function' ? value(recoilValue) : value;
    if (next !== recoilValue) {
      recoilValue = next;
      version++;
    }
  };
  const View = () => null;
  const mocks = {
    react: hooks,
    recoil: {
      useRecoilState: () => hooks.useState(initial),
      useRecoilValue: () => recoilValue,
      useSetRecoilState: () => setRecoil,
    },
    'react-router-dom': { useNavigate: () => navigate, useLocation: () => ({ state: locationState }) },
    reactflow: { MarkerType: { ArrowClosed: 'arrow' } },
    '../../globals/recoil/atoms': { testQueryState: {}, dashboardResultState: {} },
    '../../apis/socket': { socket: link.socket },
    [`./${page}View`]: { [`${page}View`]: View },
    [`./${page}.styled`]: new Proxy({}, { get: (_, key) => key }),
    '../../components/TechnicalDetails': { TechnicalDetails: () => null },
    '../../apis/executionRequests': loadTS('src/apis/executionRequests.ts'),
    './analysis': loadTS('src/pages/Dashboard/analysis.ts'),
    './metricGuide': loadTS('src/pages/Dashboard/metricGuide.ts'),
    '../../utils/dashboardMode': { historyOnly },
    './transformData': loadTS('src/pages/Dashboard/transformData.ts'),
    '../../globals/styles/color': loadTS('src/globals/styles/color.ts'),
    './DashboardEmptyState': { DashboardEmptyState: () => null },
    './RunHistory': { RunHistory: () => null },
    './EvaluatorSelection': { EvaluatorSelection: () => null, EvaluatorResults: () => null },
    './EvaluationOverview': { EvaluationOverview: () => null },
    '../../i18n': { ...loadTS('src/i18n/index.ts'), useLanguage: () => 'ko' },
    './graph': loadTS('src/pages/TestQuery/graph.ts'),
    './liveData': loadTS('src/pages/TestQuery/liveData.ts'),
    '../../utils/display': loadTS('src/utils/display.ts'),
    '../../utils/chartDomain': loadTS('src/utils/chartDomain.ts'),
    './historyMerge': loadTS('src/pages/Dashboard/historyMerge.ts'),
  };
  const navigate = (route) => navigations.push(route);
  function compile(file, extra = {}) {
    const full = path.resolve(__dirname, '..', file);
    const code = ts.transpileModule(fs.readFileSync(full, 'utf8'), {
      compilerOptions: {
        module: ts.ModuleKind.CommonJS,
        target: ts.ScriptTarget.ES2022,
        jsx: ts.JsxEmit.ReactJSX,
        esModuleInterop: true,
      },
    }).outputText;
    const module = { exports: {} };
    Function(
      'module',
      'exports',
      'require',
      'setTimeout',
      'clearTimeout',
      code,
    )(
      module,
      module.exports,
      (id) => extra[id] || mocks[id] || require(id),
      () => 0,
      () => {},
    );
    return module.exports;
  }
  mocks['../../apis/useExecutionRequest'] = compile('src/apis/useExecutionRequest.ts', {
    './socket': { socket: link.socket },
  });
  const Page = compile(`src/pages/${page}/index.tsx`)[`${page}Page`];
  const find = (element, predicate) => {
    if (!element || typeof element !== 'object') return null;
    if (predicate(element)) return element;
    return React.Children.toArray(element.props?.children)
      .map((child) => find(child, predicate))
      .find(Boolean);
  };
  let tree;
  const render = () => {
    for (let i = 0; i < 25; i++) {
      const before = version;
      cursor = 0;
      tree = Page();
      effects.splice(0).forEach((effect) => effect());
      if (before === version) break;
      if (i === 24) throw Error('page did not settle');
    }
    return find(tree, (el) => el.type === View)?.props;
  };
  const send = (query = '새 질문') => {
    const input = { value: query };
    render().handleSendMessage({ preventDefault() {}, currentTarget: { queryInput: input } });
    return input;
  };
  const select = (id) => {
    render();
    find(tree, (el) => el.props?.['aria-label'] === '상태를 볼 질문').props.onChange({ target: { value: id } });
  };
  return {
    link,
    render,
    send,
    select,
    navigations,
    tree: () => tree,
    control: (label) => {
      render();
      return find(tree, (element) => element.props?.['aria-label'] === label);
    },
    unmount: () => slots.forEach((slot) => slot.cleanup?.()),
  };
}
module.exports = { transport, pageHarness };
