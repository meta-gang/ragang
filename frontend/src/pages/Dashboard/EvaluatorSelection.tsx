import React, { useEffect, useRef, useState } from 'react';
import styled from 'styled-components';
import { MetricDetails } from '../../components/MetricDetails';
import type { EvaluationRun } from '../../globals/types';
import { measurementLabel } from './analysis';
import { socket } from '../../apis/socket';
import { t, useLanguage } from '../../i18n';
import { JudgeNotice } from '../../components/JudgeNotice';
import { isJudgeMetric, judgeFailures, judgeModel, receiveJudgeNotice, serverReply } from '../../utils/judge';
import { isEvaluatedMetric } from './analysis';

type Selection = { metrics: string[]; model: string; endpoint?: string; provider?: string };
type Metric = {
  key: string;
  library: string;
  name: string;
  inputs: string[];
  judge: boolean;
  installed: boolean;
  extra?: string;
};
type Provider = { key: string; label: string; remote: boolean; suggested_model: string; key_env: string[] };
type Credentials = Record<string, { configured: boolean; source: string; env: string[] }>;
type Install = { extra: string; command: string; download_gb: number; installed: boolean };
type Settings = {
  selection: Selection;
  catalog: Metric[];
  providers?: Provider[];
  credentials?: Credentials;
  install?: Install[];
  judge_notice?: unknown;
};

const localEndpoint = 'http://127.0.0.1:11434/v1';
const empty: Selection = { metrics: [], model: '', endpoint: localEndpoint };
const providerOf = (selection: Selection) => selection.provider || 'local';
const same = (a: Selection, b: Selection) =>
  providerOf(a) === providerOf(b) &&
  a.model === b.model &&
  // Cloud providers always use their official address, which the server fills in.
  (providerOf(a) !== 'local' || a.endpoint === b.endpoint) &&
  a.metrics.join('|') === b.metrics.join('|');

/** The provider's saved model, or its suggested one. A local model name never carries over to a cloud API. */
export function chooseProvider(
  draft: Selection,
  saved: Selection,
  provider: Pick<Provider, 'key' | 'suggested_model'>,
) {
  const known = providerOf(saved) === provider.key ? saved : undefined;
  const next: Selection = { metrics: draft.metrics, model: known?.model || provider.suggested_model };
  return provider.key === 'local'
    ? { ...next, endpoint: known?.endpoint || localEndpoint }
    : { ...next, provider: provider.key };
}

const providerNames: Record<string, string> = {
  local: '로컬 모델 (OpenAI 호환 서버)',
};

/** A judge problem that the server reported, or the result of a connection check. */
type JudgeReport = {
  code?: string;
  error?: string;
  http_status?: number;
  server_message?: string;
};
type JudgeCheck = JudgeReport & {
  ok: boolean;
  seconds?: number;
  structured_output?: string;
  model_listed?: boolean | null;
};

const problemText = (report: JudgeReport) => {
  const reply = serverReply(report.http_status, report.server_message);
  const cause = judgeFailures[report.code ?? ''];
  return [
    cause ? t(cause) : report.error || t('연결을 확인하지 못했습니다.'),
    reply && t('판정 서버 응답:') + ' ' + reply,
  ]
    .filter(Boolean)
    .join(' ');
};

const descriptions: Record<string, string> = {
  'ragas.id_recall': '찾아야 할 문서 중 몇 개를 찾았나요?',
  'ragas.id_precision': '찾은 문서 중 몇 개가 정답 문서인가요?',
  'ragas.exact_match': '답변이 기준 답변과 글자까지 같나요?',
  'ragas.string_presence': '답변에 기준 문구가 들어 있나요?',
  'ragas.faithfulness': '답변의 주장을 검색 문서가 뒷받침하나요?',
  'ragas.context_recall': '기준 답변에 필요한 내용을 검색했나요?',
  'ragchecker.faithfulness': '답변의 각 주장을 어느 문서가 뒷받침하나요?',
  'ragchecker.precision': '답변의 주장 중 기준 답변과 맞는 비율은?',
  'ragchecker.recall': '기준 답변의 주장을 얼마나 답했나요?',
  'ragchecker.f1': '주장의 정확도와 빠짐없는 정도를 함께 봅니다.',
  'ragchecker.claim_recall': '기준 답변의 주장을 문서에서 얼마나 찾았나요?',
  'ragchecker.context_precision': '찾은 문서 중 기준 주장에 도움이 된 비율은?',
  'ragchecker.context_utilization': '검색으로 찾은 기준 주장을 답변에 얼마나 썼나요?',
  'ragchecker.hallucination': '문서와 기준 답변 어디에도 근거가 없는 주장의 비율은?',
  'ragchecker.self_knowledge': '검색 문서에는 없지만 기준 답변과 맞는 주장의 비율은?',
  'ragchecker.noise_sensitivity_in_relevant': '관련 문서에서 잘못 가져온 주장의 비율은?',
  'ragchecker.noise_sensitivity_in_irrelevant': '무관한 문서에서 잘못 가져온 주장의 비율은?',
};
const fields: Record<string, string> = {
  query: '질문',
  answer: '답변',
  documents: '검색 문서',
  reference: '기준 답변',
  reference_ids: '정답 문서 ID',
  document_ids: '검색 문서 ID',
};

const Panel = styled.details`
  margin: 16px 0;
  padding: 14px 18px;
  color: var(--text);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  summary {
    cursor: pointer;
    font-weight: 700;
  }
  p,
  small {
    color: var(--muted);
    line-height: 1.5;
  }
  fieldset {
    min-width: 0;
    border: 0;
    margin: 18px 0;
    padding: 0;
  }
  legend {
    font-weight: 700;
    margin-bottom: 6px;
  }
  .options {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr));
    gap: 6px;
  }
  .option {
    display: flex;
    gap: 7px;
    padding: 8px;
    cursor: pointer;
    border: 1px solid var(--border);
    border-radius: 6px;
  }
  .option input {
    flex-shrink: 0;
    align-self: flex-start;
    margin-top: 3px;
  }
  .option span,
  small {
    display: block;
  }
  .model,
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 12px;
  }
  .model label {
    min-width: 0;
    max-width: 100%;
  }
  .model input,
  .model select {
    width: min(32ch, 100%);
    box-sizing: border-box;
    display: block;
    margin-top: 4px;
    max-width: 100%;
    padding: 6px;
  }
  .key {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 10px;
    margin-bottom: 8px;
  }
  code {
    overflow-wrap: anywhere;
  }
  button {
    padding: 7px 12px;
    border: 1px solid var(--border);
    border-radius: 6px;
    color: var(--text);
    background: var(--surface);
    cursor: pointer;
  }
  button:disabled {
    cursor: default;
    opacity: 0.55;
  }
`;

/**
 * Lets the user choose metrics and a judge provider, then evaluate a saved run.
 *
 * @param props.historyKey Run to evaluate.
 * @param props.onResult Called with the run ID once new results are available.
 */
export function EvaluatorSelection({ historyKey, onResult }: { historyKey?: string; onResult: (id: string) => void }) {
  useLanguage();
  const [catalog, setCatalog] = useState<Metric[]>([]);
  const [saved, setSaved] = useState<Selection>(empty);
  const [draft, setDraft] = useState<Selection>(empty);
  const [busy, setBusy] = useState('');
  const [notice, setNotice] = useState('');
  const [connected, setConnected] = useState(false);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [credentials, setCredentials] = useState<Credentials>({});
  const [install, setInstall] = useState<Install[]>([]);
  const [keyNotice, setKeyNotice] = useState('');
  const [outage, setOutage] = useState<(JudgeReport & { skipped?: number }) | null>(null);
  const [check, setCheck] = useState<JudgeCheck | null>(null);
  // The key lives only in this uncontrolled input until it is sent. It is never put in state or storage.
  const keyInput = useRef<HTMLInputElement>(null);
  const resultHandler = useRef(onResult);
  resultHandler.current = onResult;
  useEffect(() => {
    const load = () => socket.send({ topic: 'get-evaluator-selection' });
    const settings = (m: Settings) => {
      setSaved(m.selection);
      setDraft(m.selection);
      setCatalog(m.catalog);
      setProviders(m.providers ?? []);
      setCredentials(m.credentials ?? {});
      setInstall(m.install ?? []);
      receiveJudgeNotice(m.judge_notice);
      setConnected(true);
    };
    const save = (m: { ok: boolean; selection: Selection; error?: string }) => {
      setBusy('');
      if (m.ok) {
        setSaved(m.selection);
        setDraft(m.selection);
      }
      setNotice(m.ok ? 'saved' : m.error || 'error');
    };
    const key = (m: { ok: boolean; credentials?: Credentials }) => {
      if (m.ok && m.credentials) setCredentials(m.credentials);
      setKeyNotice(m.ok ? 'ok' : 'error');
    };
    const replay = (
      m: {
        ok: boolean;
        run_id: string;
        requests: number;
        skipped?: number;
        judge_notice?: unknown;
      } & JudgeReport,
    ) => {
      setBusy('');
      receiveJudgeNotice(m.judge_notice);
      if (m.ok) resultHandler.current(m.run_id);
      setOutage(m.code && judgeFailures[m.code] ? m : null);
      setNotice(m.ok ? 'done:' + m.requests : m.error || 'error');
    };
    const checked = (m: JudgeCheck) => {
      setBusy('');
      setCheck(m);
    };
    const connection = (m: { status: string }) => {
      if (m.status === 'connected') {
        load();
        return;
      }
      setConnected(false);
      setBusy('');
      setNotice('connection');
    };
    socket.on('evaluator-selection', settings);
    socket.on('evaluator-save', save);
    socket.on('evaluator-replay', replay);
    socket.on('judge-key', key);
    socket.on('judge-check', checked);
    socket.on('connection-state', connection);
    load();
    return () => {
      socket.off('evaluator-selection', settings);
      socket.off('evaluator-save', save);
      socket.off('evaluator-replay', replay);
      socket.off('judge-key', key);
      socket.off('judge-check', checked);
      socket.off('connection-state', connection);
    };
  }, []);
  const judges = catalog.some((m) => m.judge && draft.metrics.includes(m.key));
  const changed = !same(saved, draft);
  const providerKey = providerOf(draft);
  const provider = providers.find((p) => p.key === providerKey);
  const remote = providerKey !== 'local';
  const credential = credentials[providerKey];
  const sdk = providerKey === 'anthropic' ? install.find((option) => option.extra === 'api') : undefined;
  const providerLabel = (p: Provider) => (providerNames[p.key] ? t(providerNames[p.key]) : p.label);
  const sendKey = (apiKey: string) => {
    if (keyInput.current) keyInput.current.value = '';
    setKeyNotice(socket.send({ topic: 'set-judge-key', provider: providerKey, api_key: apiKey }) ? '' : 'connection');
  };
  const submitKey = () => {
    const value = keyInput.current?.value.trim();
    if (value) sendKey(value);
  };
  const toggle = (key: string) => {
    setNotice('');
    setDraft((d) => ({
      ...d,
      metrics: d.metrics.includes(key) ? d.metrics.filter((k) => k !== key) : [...d.metrics, key].sort(),
    }));
  };
  const send = (action: string) => {
    const message =
      action === 'save'
        ? { topic: 'save-evaluator-selection', selection: draft }
        : action === 'check'
          ? { topic: 'check-judge', selection: draft }
          : { topic: 'evaluate-saved-run', selection: saved, history_key: historyKey };
    setCheck(null);
    setOutage(null);
    if (socket.send(message)) {
      setBusy(action);
      setNotice('');
    } else {
      setNotice('connection');
    }
  };
  const savedProvider = providers.find((p) => p.key === providerOf(saved));
  // The Anthropic SDK can also use a login that the server cannot see. The server checks that case.
  const keyMissing =
    catalog.some((m) => m.judge && saved.metrics.includes(m.key)) &&
    !!savedProvider?.remote &&
    savedProvider.key !== 'anthropic' &&
    !credentials[savedProvider.key]?.configured;
  const message =
    busy === 'evaluate'
      ? t('저장된 답변을 평가하고 있습니다…')
      : busy === 'save'
        ? t('저장 중…')
        : notice === 'saved'
          ? t('저장했습니다. 다음 요청부터 적용됩니다.')
          : outage
            ? problemText(outage) +
              ' ' +
              (outage.skipped
                ? t('평가하지 못한 요청 {0}건은 기록하지 않았습니다. 다시 평가하면 이어서 진행합니다.', outage.skipped)
                : t('평가 기록은 만들지 않았습니다.'))
            : notice.startsWith('done:')
              ? t('평가 결과를 열었습니다. 요청 {0}건', notice.slice(5))
              : notice === 'connection'
                ? t('연결을 확인하고 다시 시도하세요.')
                : notice;
  return (
    <Panel>
      <summary>
        {t('Ragas · RAGChecker 지표 선택')} ({saved.metrics.length})
      </summary>
      <p>{t('흐름별로 지표를 저장하면 새 요청을 자동 평가합니다. 이미 저장한 답변도 아래에서 평가할 수 있습니다.')}</p>
      {!catalog.length && <p>{t('평가 서버의 설정을 기다리는 중입니다.')}</p>}
      {['ragas', 'ragchecker'].map((lib) => {
        const metrics = catalog.filter((m) => m.library === lib);
        if (!metrics.length) return null;
        return (
          <fieldset key={lib} disabled={!!busy}>
            <legend>{lib === 'ragas' ? 'Ragas' : 'RAGChecker'}</legend>
            {!metrics[0].installed && (
              <InstallHint library={metrics[0].extra ?? lib} option={install.find((o) => o.extra === lib)} />
            )}
            <div className="options">
              {metrics.map((m) => (
                <label key={m.key} className="option">
                  <input
                    type="checkbox"
                    value={m.key}
                    checked={draft.metrics.includes(m.key)}
                    onChange={() => toggle(m.key)}
                  />
                  <span>
                    <strong>{m.name.split(' · ')[1]}</strong>
                    <small>{t(descriptions[m.key] ?? '')}</small>
                    <small>
                      {m.inputs.map((i) => t(fields[i] ?? i)).join(' · ')}
                      {m.judge && t(' · 판정 모델')}
                    </small>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
        );
      })}
      {judges && (
        <>
          <div className="model">
            {providers.length > 0 && (
              <label>
                {t('판정 모델 제공자')}
                <select
                  disabled={!!busy}
                  value={providerKey}
                  onChange={(e) => {
                    const next = providers.find((p) => p.key === e.target.value);
                    if (!next) return;
                    if (keyInput.current) keyInput.current.value = '';
                    setNotice('');
                    setKeyNotice('');
                    setCheck(null);
                    setDraft(chooseProvider(draft, saved, next));
                  }}
                >
                  {providers.map((p) => (
                    <option key={p.key} value={p.key}>
                      {providerLabel(p)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label>
              {remote ? t('판정 모델 이름') : t('로컬 판정 모델 이름')}
              <input
                disabled={!!busy}
                value={draft.model}
                placeholder={provider?.suggested_model}
                onChange={(e) => {
                  setCheck(null);
                  setDraft({ ...draft, model: e.target.value });
                }}
              />
            </label>
            {!remote && (
              <label>
                {t('로컬 모델 주소')}
                <input
                  size={32}
                  disabled={!!busy}
                  value={draft.endpoint ?? ''}
                  onChange={(e) => {
                    setCheck(null);
                    setDraft({ ...draft, endpoint: e.target.value });
                  }}
                />
              </label>
            )}
          </div>
          {remote && (
            <>
              <div className="model key">
                <label>
                  {t('API 키')}
                  <input
                    key={providerKey}
                    ref={keyInput}
                    type="password"
                    autoComplete="off"
                    spellCheck={false}
                    disabled={!connected}
                    onKeyDown={(e) => {
                      if (e.key !== 'Enter') return;
                      e.preventDefault();
                      submitKey();
                    }}
                  />
                </label>
                <button type="button" disabled={!connected} onClick={submitKey}>
                  {t('키 적용')}
                </button>
                {credential?.configured && credential.source === 'session' && (
                  <button type="button" disabled={!connected} onClick={() => sendKey('')}>
                    {t('입력한 키 지우기')}
                  </button>
                )}
              </div>
              <p role="status">
                {keyNotice === 'connection'
                  ? t('연결을 확인하고 다시 시도하세요.')
                  : keyNotice === 'error'
                    ? t('이 키를 사용할 수 없습니다. 공백 없이 다시 입력하세요.')
                    : credential?.configured
                      ? credential.source === 'session'
                        ? t('API 키 설정됨 · 이 화면에서 입력한 키')
                        : t('API 키 설정됨 · 서버 환경 변수')
                      : t(
                          'API 키가 아직 없습니다. 위에 입력하거나 서버 환경 변수 {0}에 설정하세요.',
                          (credential?.env ?? provider?.key_env ?? []).join(' / '),
                        )}
              </p>
              <p>
                {t(
                  '질문·답변·문서가 이 업체의 API로 전송되며, 사용 요금은 내 API 계정에 청구됩니다. 입력한 키는 대시보드 서버가 켜져 있는 동안만 메모리에 두고 파일에 저장하지 않습니다.',
                )}
              </p>
              {sdk && !sdk.installed && <InstallHint library="api" option={sdk} />}
            </>
          )}
        </>
      )}
      {judges && (
        <>
          <div className="actions">
            <button disabled={!connected || !!busy || !draft.model.trim()} onClick={() => send('check')}>
              {t('연결 확인')}
            </button>
          </div>
          <p role="status">
            {busy === 'check'
              ? t('판정 모델에 짧은 요청을 보내고 있습니다…')
              : !check
                ? t('짧은 요청 한 번으로 서버, 모델 이름, 응답 형식을 확인합니다.')
                : check.ok
                  ? [
                      t(
                        '연결되었습니다. 응답 시간 {0}초, 응답 형식 {1}',
                        check.seconds ?? '',
                        check.structured_output ?? '',
                      ),
                      check.model_listed === false &&
                        t('서버의 모델 목록에 이 이름이 없습니다. 서버가 이미 올린 다른 모델로 답했을 수 있습니다.'),
                    ]
                      .filter(Boolean)
                      .join(' · ')
                  : problemText(check)}
          </p>
        </>
      )}
      <div className="actions">
        <button
          disabled={!connected || !!busy || !changed || (judges && !draft.model.trim())}
          onClick={() => send('save')}
        >
          {t('새 요청에 적용')}
        </button>
        <button
          disabled={!connected || !!busy || changed || !historyKey || !saved.metrics.length || keyMissing}
          onClick={() => send('evaluate')}
        >
          {t('선택한 실행 평가')}
        </button>
      </div>
      {keyMissing && !busy && (
        <p>
          {t('저장된 지표는 {0} 키가 있어야 평가할 수 있습니다.', savedProvider ? providerLabel(savedProvider) : '')}
        </p>
      )}
      {message && <p role="status">{message}</p>}
    </Panel>
  );
}

function InstallHint({ library, option }: { library: string; option?: Install }) {
  return (
    <p>
      {t('평가 서버에 설치가 필요합니다.')} <code>{option?.command ?? `python -m pip install -e ".[${library}]"`}</code>
      {!!option?.download_gb && ` · ${t('약 {0} GB 다운로드 (Linux 기준)', option.download_gb)}`}
    </p>
  );
}

const Results = styled.section`
  margin: 16px 0;
  padding: 14px 18px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--surface);
  color: var(--text);
  h2 {
    font-size: 18px;
    margin: 0 0 12px;
  }
  select {
    padding: 5px;
    max-width: 100%;
  }
  table {
    width: 100%;
    margin-top: 10px;
    border-collapse: collapse;
  }
  th,
  td {
    padding: 8px;
    text-align: left;
    border-top: 1px solid var(--border);
  }
  th {
    font-size: 13px;
    color: var(--muted);
  }
  td:last-child {
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  summary {
    cursor: pointer;
  }
`;

/** Lists toolkit metric results of a run, one question at a time. */
export function EvaluatorResults({ run }: { run?: EvaluationRun }) {
  useLanguage();
  const [qid, choose] = useState('');
  const questions = (run?.modules || [])
    .flatMap((module) => module.queries)
    .map((q) => ({ ...q, metrics: q.metrics.filter((m) => typeof m.scope?.toolkit_metric === 'string') }))
    .filter((q) => q.metrics.length);
  const selected = questions.find((q) => q.queryId === qid) || questions[0];
  if (!selected) return null;
  const judged = selected.metrics.some((metric) => isEvaluatedMetric(metric) && isJudgeMetric(metric));
  return (
    <Results aria-label={t('Ragas · RAGChecker 평가 결과')}>
      <h2>{t('Ragas · RAGChecker 평가 결과')}</h2>
      <label>
        {t('질문 선택')}{' '}
        <select value={selected.queryId} onChange={(e) => choose(e.target.value)}>
          {questions.map((q) => (
            <option value={q.queryId} key={q.queryId}>
              {q.query} ({q.queryId})
            </option>
          ))}
        </select>
      </label>
      {judged && <JudgeNotice models={selected.metrics.filter(isEvaluatedMetric).map(judgeModel)} />}
      <table>
        <thead>
          <tr>
            <th>{t('지표와 판정 근거')}</th>
            <th>{t('평가 상태')}</th>
            <th>{t('점수 (0~1)')}</th>
          </tr>
        </thead>
        <tbody>
          {selected.metrics.map((metric) => (
            <tr key={metric.name}>
              <td>
                <details>
                  <summary>{metric.name}</summary>
                  <p>{t(descriptions[String(metric.scope?.toolkit_metric)] ?? '')}</p>
                  <MetricDetails metric={metric} />
                </details>
              </td>
              <td>{measurementLabel(metric)}</td>
              <td>{metric.didEval && metric.score !== null ? Number(metric.score.toFixed(4)) : '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Results>
  );
}
