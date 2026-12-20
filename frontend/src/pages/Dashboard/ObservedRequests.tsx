import React, { useState } from 'react';
import type { EvaluationRun } from '../../globals/types';
import { localized, t, useLanguage } from '../../i18n';
import { MetricDetails, recordedSignal } from '../../components/MetricDetails';
import { measurementStatus } from './analysis';
import { businessOutcome, type CheckStatus, type Profile } from './profileResults';
import * as S from './Dashboard.styled';

const resultLabels = {
  pass: '업무 기준상 성공',
  fail: '업무 기준상 실패',
  unknown: '성공 여부 미확인',
  error: '성공 여부 판정 오류',
};
const checkLabels = { pass: '충족', fail: '미충족', unknown: '미확인', error: '측정 실패' };

/** Lists requests captured from a live service with their business outcome and documents. */
export function ObservedRequests({
  run,
  profile,
  version,
  rubric,
  decisions,
}: {
  run: EvaluationRun;
  profile?: Profile;
  version?: string;
  rubric?: string;
  decisions?: Map<string, Map<string, CheckStatus>>;
}) {
  const locale = useLanguage();
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(0);
  const query = search.trim().toLowerCase();
  const byRequest = new Map(run.modules.find((m) => m.moduleName === 'observed')?.queries.map((q) => [q.queryId, q]));
  const rows = (run.queryOutcomes || [])
    .filter((q) => !query || q.queryId.toLowerCase().includes(query) || q.query.toLowerCase().includes(query))
    .map((request) => {
      const metrics = byRequest.get(request.queryId)?.metrics || [];
      const checks = decisions?.get(request.queryId);
      const outcome = businessOutcome(profile, checks);
      const failedChecks = Array.from(checks?.values() ?? []).filter((status) => status === 'fail').length;
      const errors = metrics.filter((m) => measurementStatus(m) === 'failed').length;
      const missing = metrics.filter((m) => measurementStatus(m) === 'unmeasured').length;
      const priority =
        outcome === 'fail' || request.status === 'failed' ? 0 : errors ? 1 : outcome === 'unknown' ? 2 : 3;
      const answerSignals = metrics.filter((metric) => recordedSignal(metric)?.field === 'abstained');
      return { request, outcome, checks, failedChecks, errors, missing, answerSignals, priority };
    })
    .sort((a, b) => a.priority - b.priority);
  const pageSize = 50;
  const lastPage = Math.max(0, Math.ceil(rows.length / pageSize) - 1);
  const currentPage = Math.min(page, lastPage);
  const start = currentPage * pageSize;
  return (
    <S.ChartBox>
      <S.BoxTitleH3>{t('서비스 요청과 검색 근거')}</S.BoxTitleH3>
      <S.QueryInfoText>
        {t('요청을 열어 어떤 업무 기준을 충족했는지, 고객에게 어떻게 답했는지 확인하세요.')}
      </S.QueryInfoText>
      <S.ControlAction>
        <label>
          {t('질문 또는 요청 ID 찾기')}{' '}
          <input
            type="search"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(0);
            }}
          />
        </label>
        {(lastPage > 0 || search) && (
          <span role="status">
            {rows.length
              ? t('{0}–{1} / {2}건', start + 1, Math.min(start + pageSize, rows.length), rows.length)
              : t('일치하는 요청 없음')}
          </span>
        )}
        {lastPage > 0 && (
          <>
            <S.TextButton disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>
              {t('이전 요청 페이지')}
            </S.TextButton>
            <S.TextButton disabled={currentPage === lastPage} onClick={() => setPage(currentPage + 1)}>
              {t('다음 요청 페이지')}
            </S.TextButton>
          </>
        )}
      </S.ControlAction>
      <S.ScrollableContent>
        {rows
          .slice(start, start + pageSize)
          .map(({ request, outcome, checks, failedChecks, errors, missing, answerSignals }) => (
            <details key={request.queryId}>
              <summary>
                <strong>{t(request.status === 'failed' ? '서비스 요청 실패' : resultLabels[outcome])}</strong> ·{' '}
                {request.query}
                {!!failedChecks && ` · ${t('기준 미충족 {0}건', failedChecks)}`}
                {!!errors && ` · ${t('측정 실패 {0}건', errors)}`}
                {!!missing && ` · ${t('미평가 {0}건', missing)}`}
              </summary>
              <S.QueryItem>
                {request.status === 'failed' && <p>{t('서비스가 이 요청의 실행 실패를 기록했습니다.')}</p>}
                {profile && rubric && checks ? (
                  <>
                    <p>
                      <strong>{localized(profile.name)}</strong> · {t('업무 기준 버전 {0}', rubric)}
                    </p>
                    <p>{t('성공하려면 필수 기준과 최종 처리 기준을 모두 충족해야 합니다.')}</p>
                    <ul>
                      {profile.criteria.map((c) => (
                        <li key={c.id}>
                          {localized(c.label)} · <strong>{t(checkLabels[checks.get(c.id) ?? 'unknown'])}</strong>
                          {c.stage === 'end_to_end' ? ` (${t('최종 처리')})` : c.critical ? ` (${t('필수')})` : ''}
                        </li>
                      ))}
                    </ul>
                    {!profile.criteria.some((c) => c.stage === 'end_to_end') && (
                      <p>{t('이 업무에는 최종 처리 기준이 없습니다.')}</p>
                    )}
                  </>
                ) : (
                  <p>{t('이 요청에 적용할 업무 기준과 판정 기록을 확인할 수 없습니다.')}</p>
                )}
                {!!request.conversation?.length && (
                  <details>
                    <summary>{t('앞선 대화 보기')}</summary>
                    {request.conversation.map((turn, index) => (
                      <p key={index} style={{ whiteSpace: 'pre-wrap' }}>
                        <strong>{turn.role === 'user' ? t('사용자') : t('이전 답변')}</strong> {turn.content}
                      </p>
                    ))}
                  </details>
                )}
                <p>
                  <strong>{t('RAG 응답')}</strong>
                </p>
                <p style={{ whiteSpace: 'pre-wrap' }}>{request.answer || t('답변 없음')}</p>
                <p>
                  {t('요청 ID')} <code>{request.queryId}</code>
                </p>
                {!!answerSignals.length && (
                  <details>
                    <summary>{t('모델이 답변했는지 보기')}</summary>
                    {answerSignals.map((metric, index) => (
                      <MetricDetails key={index} metric={metric} />
                    ))}
                  </details>
                )}
                {request.documents === undefined ? (
                  <p>{t('검색 문서 미기록')}</p>
                ) : !request.documents.length ? (
                  <p>{t('검색 결과 0건')}</p>
                ) : (
                  request.documents.map((doc, index) => (
                    <details key={index}>
                      <summary>
                        {t('근거 문서')} {index + 1}
                        {doc.sourceId && ` · ${doc.sourceId}`}
                        {doc.version && ` · ${t('버전 {0}', doc.version)}`}
                      </summary>
                      <p style={{ whiteSpace: 'pre-wrap' }}>{doc.text}</p>
                    </details>
                  ))
                )}
                {(request.observedAt || (profile && version)) && (
                  <details>
                    <summary>{t('요청 기록 정보')}</summary>
                    {request.observedAt && <p>{request.observedAt}</p>}
                    {profile && version && (
                      <p>
                        {t('업무 프로필')}{' '}
                        <code>
                          {profile.id} · {version}
                        </code>
                      </p>
                    )}
                  </details>
                )}
              </S.QueryItem>
            </details>
          ))}
      </S.ScrollableContent>
    </S.ChartBox>
  );
}
