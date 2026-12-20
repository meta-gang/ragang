import { localized, t, useLanguage } from '../i18n';
import React from 'react';
import styled from 'styled-components';
import { directionDisplayName } from '../utils/display';
import { TechnicalDetails } from './TechnicalDetails';
import { JudgeNotice } from './JudgeNotice';
import { isJudgeMetric, judgeFailures, judgeModel, serverReply } from '../utils/judge';
import type { MetricScore } from '../globals/types';
import { metricGuide } from '../pages/Dashboard/metricGuide';
import { isEvaluatedMetric, measurementStatus } from '../pages/Dashboard/analysis';

const Details = styled.div`
  display: flex;
  flex-direction: column;
  gap: 12px;
  color: var(--text);
  font-size: 13px;
  line-height: 1.75;
  min-width: 0;
  overflow-wrap: anywhere;
  p,
  h4 {
    margin: 0;
  }
  h4 {
    font-size: 13px;
    font-weight: 650;
    color: var(--text);
  }
  summary {
    cursor: pointer;
    color: var(--accent);
    font-weight: 500;
    line-height: 1.7;
  }
`;
const Note = styled.div<{ $failure?: boolean }>`
  border-radius: 8px;
  padding: 10px 12px;
  background: ${(p) => (p.$failure ? 'var(--danger-soft, #fff0f2)' : 'var(--surface-soft)')};
  color: ${(p) => (p.$failure ? 'var(--danger)' : 'var(--muted)')};
`;
const Scope = styled.div`
  display: flex;
  flex-direction: column;
  gap: 5px;
  border-left: 3px solid var(--border);
  padding-left: 12px;
  color: var(--muted);
`;
const Claim = styled.section`
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
`;
const ClaimHeader = styled.div`
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
`;
const Verdict = styled.span<{ $grounded?: boolean }>`
  font-size: 12px;
  font-weight: 600;
  color: ${(p) => (p.$grounded === true ? 'var(--success)' : p.$grounded === false ? 'var(--danger)' : 'var(--muted)')};
`;
const DocumentText = styled.div`
  margin-top: 8px;
  padding: 12px;
  border-radius: 8px;
  background: var(--surface-soft);
  white-space: pre-wrap;
  color: var(--text);
  max-height: 300px;
  overflow-y: auto;
`;

const judgeSignals = {
  context_sufficiency: {
    title: '확인한 자료로 답할 수 있나요?',
    field: 'sufficient',
    yes: '답변에 필요한 근거가 충분함',
    no: '답변에 필요한 근거가 부족함',
  },
  answer_abstention: {
    title: '실제로 답변했나요?',
    field: 'abstained',
    yes: '답변을 보류했어요',
    no: '답변을 시도했어요',
  },
} as const;

/**
 * Finds the yes/no wording for a recorded judge signal.
 *
 * @param metric Metric result, including results saved before signals were recorded in the scope.
 * @returns The matching wording, or undefined when the metric is not such a signal.
 */
export function recordedSignal(metric: MetricScore) {
  const signal = metric.scope?.signal;
  if (signal === 'context_sufficiency' || signal === 'answer_abstention') return judgeSignals[signal];
  if (signal === undefined && metric.unit === 'binary') {
    if (metric.name === 'Context Sufficiency') return judgeSignals.context_sufficiency;
    if (metric.name === 'Answer Abstention') return judgeSignals.answer_abstention;
  }
}

function isClaim(e: NonNullable<MetricScore['evidence']>[number]) {
  return !!(
    e.claim ||
    e.claim_id ||
    e.grounded !== undefined ||
    e.source_attribution_verified !== undefined ||
    e.source_document_indices?.length
  );
}

const toolkitFailureKorean: Record<string, string> = {
  document_ids: '검색한 각 문서에 문서 ID를 넣어 주세요.',
  reference_ids: '이 질문에서 찾아야 할 정답 문서 ID가 필요합니다.',
  empty_retrieval: '검색 결과가 비어 있어 찾은 문서 중 몇 개가 맞았는지 계산할 수 없습니다.',
  documents: '이 지표에는 실제로 검색한 문서의 본문이 필요합니다.',
  reference: '실제 답변과 대조할 기준 답변이 필요합니다.',
  answer: '평가할 답변이 기록되지 않았습니다.',
  query: '평가할 질문이 기록되지 않았습니다.',
  standalone_query: '앞선 대화를 포함해 단독으로 이해할 수 있는 질문을 넣어 주세요.',
  no_claims: '주어진 글에서 사실 여부를 확인할 주장을 찾지 못했습니다.',
  no_recalled_claims: '검색 문서에 기준 답변의 주장이 없어, 찾은 내용을 얼마나 활용했는지 계산할 수 없습니다.',
  judge_adapter_error:
    '판정 모델에 연결하거나 응답을 받을 수 없었습니다. 모델 이름과 로컬 주소를 확인하세요. 외부 API를 쓴다면 API 계정 상태도 확인하세요.',
  evaluator_dependency_missing: '평가 서버에 필요한 패키지가 없습니다. 지표 선택 화면에서 설치 명령을 확인하세요.',
};

/** Shows how one result was obtained: failure reason, judged claims, cited documents and settings. */
export function MetricDetails({ metric }: { metric: MetricScore }) {
  const locale = useLanguage();
  const guide = metricGuide(metric);
  const scope = metric.scope;
  const evaluated = isEvaluatedMetric(metric);
  const reply = serverReply(metric.failure?.httpStatus, metric.failure?.serverMessage);
  const signal = recordedSignal(metric);
  const evidence = metric.evidence || [];
  const claims = signal ? [] : evidence.filter(isClaim);
  const reasons = (signal ? evidence : evidence.filter((e) => !isClaim(e))).flatMap((e) =>
    e.reason ? [e.reason] : [],
  );
  const binaryVerdict =
    signal &&
    evaluated &&
    metric.unit === 'binary' &&
    (metric.score === 0 || metric.score === 1) &&
    evidence.every((e) => e[signal.field] === undefined || e[signal.field] === (metric.score === 1));
  return (
    <Details>
      {isJudgeMetric(metric) && evaluated && <JudgeNotice models={[judgeModel(metric)]} />}
      {guide && <p>{localized(guide.summary)}</p>}
      {typeof scope?.carried_from_run === 'string' && (
        <p>{t('이전 평가에서 가져온 결과입니다. 이번에 다시 채점하지 않았습니다.')}</p>
      )}
      {(!evaluated || metric.failure) && (
        <Note $failure={measurementStatus(metric) === 'failed'} role="status">
          <strong>{measurementStatus(metric) === 'failed' ? t('측정 실패 사유') : t('미평가 사유')}</strong>
          <p>
            {(judgeFailures[metric.failure?.type ?? ''] && t(judgeFailures[metric.failure?.type ?? ''])) ||
              (locale === 'ko' &&
                metric.scope?.toolkit_metric &&
                toolkitFailureKorean[metric.failure?.reasonCode || metric.failure?.type || '']) ||
              metric.failure?.message ||
              t('평가 결과가 생성되지 않았습니다. 이 이력에는 구체적인 사유가 기록되지 않았습니다.')}
          </p>
          {reply && (
            <p>
              {t('판정 서버 응답:')} {reply}
            </p>
          )}
        </Note>
      )}
      <Note>
        {evaluated
          ? t('이 값은 해당 지표의 계산 결과입니다. 정답 확률이나 종합 품질 점수를 뜻하지 않습니다.')
          : t('이 기록에는 유효한 평가 점수가 없습니다. 평균·분포에서 제외됩니다.')}
      </Note>
      {typeof scope?.lexical_analyzer === 'string' && scope.lexical_analyzer.trim() && (
        <p>{t('겹치는 단어를 셉니다. “가능”과 “가능하지 않음”처럼 뜻이 다른 문장도 높은 점수를 받을 수 있습니다.')}</p>
      )}
      {metric.direction && (
        <p>
          {t('점수 방향:')} {directionDisplayName(metric.direction)}
        </p>
      )}
      {scope && (
        <Scope>
          <h4>{t('평가 범위')}</h4>
          {typeof scope.documents_total !== 'number' &&
            typeof scope.answer_chars_total !== 'number' &&
            typeof scope.claims_evaluated !== 'number' && (
              <p>{t('평가 범위의 수치가 기록되지 않았습니다. 입력 연결은 기술 정보에서 확인할 수 있습니다.')}</p>
            )}
          {typeof scope.documents_total === 'number' && (
            <p>
              {t(
                '평가한 문서 {0} / 검색된 전체 문서 {1}개',
                typeof scope.documents_evaluated === 'number' ? scope.documents_evaluated : t('미기록'),
                scope.documents_total,
              )}
            </p>
          )}
          {typeof scope.answer_chars_total === 'number' && (
            <p>
              {t(
                '평가한 답변 {0} / 전체 {1}자',
                typeof scope.answer_chars_evaluated === 'number' ? scope.answer_chars_evaluated : t('미기록'),
                scope.answer_chars_total,
              )}
            </p>
          )}
          {(scope.documents_truncated === true || scope.answer_truncated === true) && (
            <p>{t('일부 입력만 평가했습니다. 전체 답변·전체 문서의 평가로 해석하지 마세요.')}</p>
          )}
          {typeof scope.claims_evaluated === 'number' && (
            <p>
              {t('평가 주장 수:')} {scope.claims_evaluated}
            </p>
          )}
        </Scope>
      )}
      {signal && (
        <section>
          <h4>{t(signal.title)}</h4>
          {evaluated && (
            <p>
              {binaryVerdict
                ? t(metric.score === 1 ? signal.yes : signal.no)
                : t('저장된 값으로 판정을 확인할 수 없습니다.')}
            </p>
          )}
          {evaluated && !reasons.length && <p>{t('판정 이유가 기록되지 않았습니다.')}</p>}
        </section>
      )}
      {(!signal || evaluated) &&
        reasons.map((reason, i) => (
          <p key={i}>
            {t('판정 이유:')} {reason}
          </p>
        ))}
      {!!claims.length && <h4>{t('판정자가 남긴 주장별 평가')}</h4>}
      {claims.map((e, index) => (
        <Claim key={`${e.claim_id || index}`} aria-label={t('주장 {0}의 근거', index + 1)}>
          <ClaimHeader>
            <strong>
              {t('주장')} {index + 1}
            </strong>
            <Verdict $grounded={e.grounded}>
              {e.grounded === true
                ? t('근거 있음 (판정)')
                : e.grounded === false
                  ? t('근거 부족 (판정)')
                  : t('판정 정보 없음')}
            </Verdict>
          </ClaimHeader>
          {e.claim && <p>{e.claim}</p>}
          {e.reason && (
            <p>
              {t('판정 이유:')} {e.reason}
            </p>
          )}
          <p style={{ color: 'var(--muted)', fontSize: 12 }}>
            {e.source_attribution_verified === false
              ? t('문서 인용 정확성은 검증하지 않음. 판정자가 제시한 인용을 실제 문서와 대조하세요.')
              : e.source_attribution_verified === true
                ? t('인용 검증 완료로 기록되었습니다. 아래 실제 문서와 판정 내용을 함께 확인하세요.')
                : t(
                    '이 이력에는 문서 인용의 검증 여부가 기록되지 않았습니다. 판정 내용과 실제 문서를 함께 확인하세요.',
                  )}
          </p>
          {e.source_document_indices?.map((i) => (
            <details key={i}>
              <summary>
                {t('근거 문서')} {i + 1} {t('· 판정자가 인용한 문서')}
                {metric.sourceReferences?.[i]?.sourceId && ` · ${metric.sourceReferences[i].sourceId}`}
                {metric.sourceReferences?.[i]?.version && ` · ${t('버전 {0}', metric.sourceReferences[i].version)}`}
              </summary>
              <DocumentText>
                {metric.sourceDocuments?.[i] || t('이 이력에는 해당 문서 내용이 연결되어 있지 않습니다.')}
              </DocumentText>
            </details>
          ))}
          <TechnicalDetails
            entries={[
              [t('주장 ID'), e.claim_id],
              [t('인용 검증 여부 원본'), e.source_attribution_verified],
            ]}
          />
        </Claim>
      ))}
      {metric.sourceDocuments?.length ? (
        <details>
          <summary>{t('검색된 전체 문서 {0}개 확인', metric.sourceDocuments.length)}</summary>
          {metric.sourceDocuments.map((d, i) => (
            <DocumentText key={i}>
              <strong>
                {t('문서')} {i + 1}
              </strong>
              <p>{d}</p>
            </DocumentText>
          ))}
        </details>
      ) : null}
      <TechnicalDetails
        entries={[
          [t('평가자 원본 정보'), metric.evaluator],
          [t('평가 입력 범위 원본'), metric.scope],
          [t('실패 원본 정보'), metric.failure],
          [t('지표 버전'), metric.metricVersion],
          [t('원본 방향'), metric.direction],
        ]}
      />
    </Details>
  );
}
