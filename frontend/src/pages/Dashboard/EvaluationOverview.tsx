import React, { useEffect, useMemo, useState } from 'react';
import styled from 'styled-components';
import { FileSearch, MessageSquareText, ListChecks } from 'lucide-react';
import { type Copy, localized, t, useLanguage } from '../../i18n';
import { metricIdentity, metricSamples } from './analysis';
import { isExperimentalMetric, metricGuide } from './metricGuide';
import { stageOf, stages, summarizeProfile, type Catalog, type StageCount } from './profileResults';
import { ObservedRequests } from './ObservedRequests';
import type { EvaluationRun } from '../../globals/types';

const Section = styled.section`
  margin: 0 0 24px;
  display: grid;
  gap: 14px;
  h2,
  h3,
  p {
    margin: 0;
  }
  p {
    color: var(--muted);
    line-height: 1.55;
  }
  select {
    max-width: 100%;
    padding: 8px 10px;
    border: 1px solid var(--border);
    border-radius: 8px;
    color: var(--text);
    background: var(--surface);
  }
`;
const Controls = styled.div`
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: 12px;
  label {
    display: grid;
    gap: 5px;
    font-size: 13px;
    max-width: 100%;
  }
`;
const Cards = styled.div`
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  @media (max-width: 900px) {
    grid-template-columns: 1fr;
  }
`;
const Card = styled.article`
  min-width: 0;
  border: 1px solid var(--border);
  border-radius: 14px;
  background: var(--surface);
  padding: 16px;
  display: grid;
  align-content: start;
  gap: 9px;
  h3 {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  h3 svg {
    color: var(--accent);
    flex-shrink: 0;
  }
  details {
    border-top: 1px solid var(--border);
    padding-top: 8px;
  }
  summary,
  button {
    color: var(--accent);
    cursor: pointer;
  }
  button {
    text-align: left;
    padding: 0;
    border: 0;
    background: none;
    font: inherit;
  }
  button:hover {
    text-decoration: underline;
  }
  ul {
    display: grid;
    gap: 9px;
    padding-left: 20px;
    overflow-wrap: anywhere;
  }
`;
const Score = styled.strong`
  font-size: clamp(1.3rem, 3vw, 2rem);
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
`;
const Stack = styled.div`
  height: 8px;
  border-radius: 99px;
  overflow: hidden;
  display: flex;
  background: #e6e6e6;
  span:nth-child(1) {
    background: #087a5b;
  }
  span:nth-child(2) {
    background: #bc3c3c;
  }
`;

const labels: Record<string, { name: Copy; description: Copy }> = {
  retriever: {
    name: { en: 'Retriever', ko: '검색' },
    description: { en: 'Did we find the right sources?', ko: '필요한 자료를 찾았나요?' },
  },
  generator: {
    name: { en: 'Generator', ko: '답변 생성' },
    description: { en: 'Did the answer use the sources well?', ko: '찾은 자료를 답변에 잘 사용했나요?' },
  },
  end_to_end: {
    name: { en: 'End-to-end', ko: '전체 결과' },
    description: { en: 'Did the result meet the task requirements?', ko: '최종 결과가 업무 기준을 충족했나요?' },
  },
};
const icons = [FileSearch, MessageSquareText, ListChecks];

/** Summarises one run by evaluation stage and, when available, by business criteria. */
export function EvaluationOverview({
  run,
  selectModule,
  showExperimental = false,
}: {
  run?: EvaluationRun;
  selectModule: (name: string) => void;
  showExperimental?: boolean;
}) {
  const lang = useLanguage();
  const [catalog, setCatalog] = useState<Catalog>();
  const [catalogFailed, setCatalogFailed] = useState(false);
  const [chosenProfile, setProfileId] = useState<string>();
  const [rubric, setRubric] = useState('');
  useEffect(() => {
    const request = new AbortController();
    fetch('./ragang-profiles.json', { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw Error('Could not load evaluation profiles');
        return response.json() as Promise<Catalog>;
      })
      .then((value) => {
        if (!request.signal.aborted) setCatalog(value);
      })
      .catch(() => {
        if (!request.signal.aborted) setCatalogFailed(true);
      });
    return () => request.abort();
  }, []);
  const rows = useMemo(
    () =>
      (run?.modules ?? []).flatMap((module) =>
        module.queries.flatMap((query) =>
          query.metrics.map((metric) => ({
            module: module.moduleName,
            metric,
            stage: stageOf(metric, module.moduleName),
          })),
        ),
      ),
    [run],
  );
  const recordedProfiles = Array.from(
    new Set(
      rows
        .map((r) => r.metric.scope?.profile_id)
        .filter((id): id is string => typeof id === 'string' && catalog?.profiles.some((p) => p.id === id) === true),
    ),
  );
  const profileId = chosenProfile ?? (recordedProfiles.length === 1 ? recordedProfiles[0] : '');
  const profile = catalog?.profiles.find((p) => p.id === profileId);
  const version = profile?.version ?? catalog?.version;
  const rubrics = Array.from(
    new Set(
      rows
        .filter(({ metric }) => metric.scope?.profile_id === profile?.id && metric.scope?.profile_version === version)
        .map(({ metric }) => metric.scope?.rubric_version)
        .filter((value): value is string => typeof value === 'string' && !!value),
    ),
  ).sort();
  const activeRubric = rubrics.includes(rubric) ? rubric : rubrics.length === 1 ? rubrics[0] : '';
  const result =
    run && profile && version && activeRubric ? summarizeProfile(run, profile, version, activeRubric) : undefined;
  const counts = ({ pass, fail, unknown, error }: StageCount) =>
    t(
      '{0}건 중 {1}건 통과. 기준 미충족 {2}건 · 미평가 {3}건 · 측정 실패 {4}건.',
      pass + fail,
      pass,
      fail,
      unknown,
      error,
    );
  const unknownRows = rows.filter((r) => !r.stage).length;
  const number = new Intl.NumberFormat(lang, { maximumFractionDigits: 4, minimumFractionDigits: 0 });

  return (
    <Section aria-labelledby="stage-overview">
      <h2 id="stage-overview">{t('어느 단계가 잘됐나요?')}</h2>
      <p>{t('통과율은 선택한 업무 기준으로 계산합니다. 단어 겹침과 유사도는 개별 결과를 조사할 때 참고하세요.')}</p>
      <Controls>
        <label>
          {t('업무 프로필')}
          <select
            value={profileId}
            onChange={(e) => {
              setProfileId(e.target.value);
              setRubric('');
            }}
          >
            <option value="">{t('공통 지표')}</option>
            {catalog?.profiles.map((p) => (
              <option key={p.id} value={p.id}>
                {localized(p.name)}
              </option>
            ))}
          </select>
        </label>
        {rubrics.length > 1 && (
          <label>
            {t('업무 기준 버전')}
            <select value={activeRubric} onChange={(e) => setRubric(e.target.value)}>
              <option value="">{t('버전 선택')}</option>
              {rubrics.map((value) => (
                <option key={value}>{value}</option>
              ))}
            </select>
          </label>
        )}
      </Controls>
      {run?.observedRelease && (
        <ObservedRequests
          key={run.runId}
          run={run}
          profile={profile}
          version={version}
          rubric={activeRubric}
          decisions={result?.decisions}
        />
      )}
      {catalogFailed && <p role="status">{t('로컬 서버에서 업무 프로필을 불러오지 못했습니다.')}</p>}
      {profile && !result && (
        <p>
          {t('아래 기준으로 흐름을 설정할 수 있습니다. 이 실행에 해당 프로필의 판정이 기록되면 통과율이 표시됩니다.')}
        </p>
      )}
      {result && (
        <p role="status">
          {t('필수 확인: {0}건 실패, {1}건은 판정이 필요합니다.', result.criticalFailures, result.missingCritical)}
        </p>
      )}
      <Cards>
        {stages.map((stage, index) => {
          const Icon = icons[index];
          const data = result?.totals[stage];
          const checked = data ? data.pass + data.fail : 0;
          const criteria = profile?.criteria.filter((c) => c.stage === stage) ?? [];
          const distinct = new Map(
            rows
              .filter(
                (r) =>
                  r.stage === stage &&
                  !r.metric.scope?.profile_id &&
                  (showExperimental || !isExperimentalMetric(r.metric)),
              )
              .map((row) => [JSON.stringify([row.module, metricIdentity(row.metric)]), row]),
          );
          return (
            <Card key={stage}>
              <h3>
                <Icon size={17} aria-hidden="true" />
                {localized(labels[stage].name)}
              </h3>
              <p>{localized(labels[stage].description)}</p>
              <Score>{checked && data ? `${number.format((100 * data.pass) / checked)}%` : t('통과율 없음')}</Score>
              {data && (
                <>
                  <p>{counts(data)}</p>
                  <Stack aria-hidden="true">
                    <span style={{ width: `${result.questions ? (100 * data.pass) / result.questions : 0}%` }} />
                    <span style={{ width: `${result.questions ? (100 * data.fail) / result.questions : 0}%` }} />
                  </Stack>
                </>
              )}
              {(distinct.size > 0 || criteria.length > 0) && (
                <details>
                  <summary>{t('기준과 세부 지표')}</summary>
                  {criteria.length > 0 && (
                    <ul>
                      {criteria.map((c) => (
                        <li key={c.id}>
                          <strong>{localized(c.label)}</strong>
                          {c.critical && <span> ({t('필수')})</span>}
                          {result && <p>{counts(result.criteria[c.id])}</p>}
                        </li>
                      ))}
                    </ul>
                  )}
                  {distinct.size > 0 && (
                    <ul>
                      {Array.from(distinct.values()).map(({ module, metric }) => {
                        const info = metricGuide(metric);
                        const identity = metricIdentity(metric);
                        const queries = run?.modules.find((m) => m.moduleName === module)?.queries ?? [];
                        const samples = metricSamples(queries, identity, 'final');
                        const scale = samples.reduce((max, sample) => Math.max(max, Math.abs(sample.score)), 0);
                        const score = scale
                          ? samples.reduce((sum, sample) => sum + sample.score / scale / samples.length, 0) * scale
                          : 0;
                        return (
                          <li key={JSON.stringify([module, identity])}>
                            <button type="button" onClick={() => selectModule(module)}>
                              {info ? localized(info.name) : metric.name}
                            </button>
                            <p>
                              {samples.length && Number.isFinite(score)
                                ? t('{0} {1} ({2}문항)', number.format(score), metric.unit, samples.length)
                                : t('점수가 있는 질문 없음')}
                            </p>
                            {info && <p>{localized(info.summary)}</p>}
                            {info?.direction && (
                              <p>
                                {info.direction === 'higher'
                                  ? t('이 지표는 높을수록 좋습니다.')
                                  : t('이 지표는 낮을수록 좋습니다.')}
                              </p>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </details>
              )}
            </Card>
          );
        })}
      </Cards>
      {unknownRows > 0 && <p>{t('단계가 기록되지 않은 지표는 아래 모듈 결과에서 확인할 수 있습니다.')}</p>}
    </Section>
  );
}
