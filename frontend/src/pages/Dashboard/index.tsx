import { t, useLanguage } from '../../i18n';
import { useLocation } from 'react-router-dom';
import React, { useState, useMemo, useEffect, useRef } from 'react';
import { useRecoilValue, useSetRecoilState } from 'recoil';
import { dashboardResultState } from '../../globals/recoil/atoms';
import { EvaluatorSelection, EvaluatorResults } from './EvaluatorSelection';
import { RunHistory } from './RunHistory';
import { socket } from '../../apis/socket';
import { EvaluationOverview } from './EvaluationOverview';
import { DashboardView } from './DashboardView';
import { DashboardEmptyState } from './DashboardEmptyState';
import * as S from './Dashboard.styled';
import { RefreshCw } from 'lucide-react';
import { declaredUnitDomain } from '../../utils/chartDomain';
import { transformData } from './transformData';
import { CHART_COLORS } from '../../globals/styles/color';
import {
  Aggregation,
  ScoreBin,
  histogram,
  inScoreBin,
  isEvaluatedMetric,
  metricIdentity,
  metricSamples,
  selectedKpis,
  compareModuleRuns,
} from './analysis';
import type { EvaluationRun } from '../../globals/types';
import { applyHistoryMessage, mergeHistoryRuns } from './historyMerge';
import { historyOnly } from '../../utils/dashboardMode';
import { isExperimentalMetric } from './metricGuide';
import { metricDisplayCatalog, runDisplayNames, runKey, moduleDisplayNames } from '../../utils/display';

/** Evaluation results page: keeps the selected run, module and metric, and derives the chart data. */
export const DashboardPage: React.FC = () => {
  const locale = useLanguage();
  const location = useLocation();
  const navigationRequest =
    typeof location.state?.requestId === 'string' && socket.ownsRequest(location.state.requestId)
      ? location.state.requestId
      : undefined;
  const runs = useRecoilValue(dashboardResultState),
    setRuns = useSetRecoilState(dashboardResultState);
  const [selectedTimestamp, setSelectedTimestamp] = useState(''),
    [selectedModule, setSelectedModule] = useState('');
  const [baselineChoice, setBaselineChoice] = useState('auto');
  const [followLatest, setFollowLatest] = useState(historyOnly);
  const [showExperimental, setShowExperimental] = useState(false);
  const initialSelectionMade = useRef(false);
  const [persistenceError, setPersistenceError] = useState('');
  const [aggregation, setAggregation] = useState<Aggregation>('final');
  const [zoomedMetric, setZoomedMetric] = useState<string | null>(null),
    [selectedBin, setSelectedBin] = useState<ScoreBin | null>(null);
  const [error, setError] = useState(''),
    [connection, setConnection] = useState('연결 확인 중'),
    [loaded, setLoaded] = useState(false);
  // Saved states by run, so that a partial history message can be merged into its run.
  const savedStates = useRef<Record<string, Record<string, unknown>>>({});
  useEffect(() => {
    const currentLocalRequest = (id: unknown) => typeof id === 'string' && socket.latestRequest()?.id === id;
    const history = (data: any) => {
      if (!data.history || typeof data.history !== 'object') return;
      setConnection('연결됨');
      const applied = applyHistoryMessage(savedStates.current, data);
      savedStates.current = applied.saved;
      // A change to a run that this page never received in full needs the whole history again.
      if (applied.resync) socket.send({ topic: 'start!' });
      const parsed: EvaluationRun[] = applied.changed.map((ts) =>
        transformData({ ts, states: applied.saved[ts], started_at: data.run_started_at?.[ts] }),
      );
      setRuns((previous) => mergeHistoryRuns(previous, parsed, data.partial === true, applied.removed));
      setLoaded(true);
      setError('');
    };
    const result = (data: any) => {
      if (!currentLocalRequest(data.request_id) || !data.storage?.states) return;
      setConnection('연결됨');
      const run = transformData({ ...data.storage, ts: data.run_id || data.ts, persisted: data.persisted });
      if (data.persisted === false)
        setPersistenceError(t('이 실행을 이력에 저장하지 못했습니다. 현재 결과는 임시 표시입니다.'));
      else setPersistenceError('');
      setRuns((previous) =>
        [...previous.filter((r) => r.runId !== run.runId), run].sort((a, b) => a.date.localeCompare(b.date)),
      );
      setLoaded(true);
    };
    const failure = (data: any) => {
      if (historyOnly && data.module === 'history' && !data.request_id) {
        setError(t('저장된 평가 이력을 읽을 수 없습니다.'));
        return;
      }
      if (!currentLocalRequest(data.request_id)) return;
      setError(data.message || t('실행에 실패했습니다. 저장된 실패 기록을 확인하세요.'));
    };
    const status = (data: any) =>
      setConnection(data.status === 'connected' ? '연결됨' : data.message || '연결 확인 중');
    socket.on('history', history);
    socket.on('rag-result-data', result);
    socket.on('error', failure);
    socket.on('connection-state', status);
    socket.subscribe(['history', 'rag-result-data', 'error']);
    socket.send({ topic: 'start!' });
    return () => {
      socket.off('history', history);
      socket.off('rag-result-data', result);
      socket.off('error', failure);
      socket.off('connection-state', status);
    };
  }, [setRuns]);
  useEffect(() => {
    if (followLatest && runs.length) {
      setSelectedTimestamp(runKey(runs[runs.length - 1]));
      return;
    }
    if (selectedTimestamp || !runs.length) return;
    const preferred = navigationRequest ? socket.getRequest(navigationRequest) : socket.latestRequest();
    const owned = preferred && runs.find((run) => run.requestId === preferred.id);
    if (owned) {
      setSelectedTimestamp(owned.runId || owned.timestamp);
      initialSelectionMade.current = true;
    } else if (!preferred && !initialSelectionMade.current) {
      const latest = runs.at(-1)!;
      setSelectedTimestamp(latest.runId || latest.timestamp);
      initialSelectionMade.current = true;
    }
  }, [runs, selectedTimestamp, navigationRequest, followLatest]);
  const metricCatalog = useRef(metricDisplayCatalog);
  const metricLabels = useMemo(
    () =>
      metricCatalog.current.labelsFor(
        runs.flatMap((run) => run.modules.flatMap((module) => module.queries.flatMap((query) => query.metrics))),
      ),
    [runs, locale],
  );
  const runLabels = useMemo(() => runDisplayNames(runs), [runs, locale]);
  const experimental = useMemo(
    () =>
      new Set(
        runs.flatMap((run) =>
          run.modules.flatMap((m) =>
            m.queries.flatMap((q) => q.metrics.filter(isExperimentalMetric).map(metricIdentity)),
          ),
        ),
      ),
    [runs],
  );
  const selectedRun = runs.find((r) => (r.runId || r.timestamp) === selectedTimestamp);
  const module = selectedRun?.modules.find((m) => m.moduleName === selectedModule) || selectedRun?.modules[0];
  const moduleName = module?.moduleName || '';
  const baselineCandidates = runs.filter((r) => r.runId !== selectedRun?.runId);
  const selectedIndex = selectedRun ? runs.indexOf(selectedRun) : -1;
  const previousRun = selectedIndex > 0 ? runs[selectedIndex - 1] : undefined;
  const pinnedBaseline = baselineCandidates.find((r) => `run:${runKey(r)}` === baselineChoice);
  const usePrevious = baselineChoice === 'auto' || (baselineChoice !== '' && !pinnedBaseline);
  const baselineRun = usePrevious ? previousRun : pinnedBaseline;
  const comparisons = compareModuleRuns(baselineRun, selectedRun, moduleName).filter(
    (row) => showExperimental || !experimental.has(row.identity),
  );
  const allModuleNames = useMemo(
    () => Array.from(new Set(runs.flatMap((r) => r.modules.map((m) => m.moduleName)))),
    [runs],
  );
  const moduleLabels = useMemo(
    () =>
      moduleDisplayNames([
        ...allModuleNames,
        ...runs.flatMap((run) => run.executionTrace.flatMap((event) => [event.moduleId, ...event.nextModules])),
      ]),
    [allModuleNames, runs, locale],
  );
  const modulePerformanceData = useMemo(
    () =>
      runs.map((run) => {
        const entry: any = {
          date: runLabels[runKey(run)]?.split(' · ')[0] || t('실행'),
          timestamp: run.runId || run.timestamp,
        };
        allModuleNames.forEach((name) => {
          const metrics = run.modules.find((m) => m.moduleName === name)?.queries.flatMap((q) => q.metrics) || [];
          entry[name] = metrics.length ? (metrics.filter(isEvaluatedMetric).length / metrics.length) * 100 : null;
        });
        return entry;
      }),
    [runs, allModuleNames, runLabels],
  );
  const metricPerformanceBreakdownData = useMemo(() => {
    const identities = Array.from(
      new Set(runs.flatMap((r) => r.modules.flatMap((m) => m.queries.flatMap((q) => q.metrics.map(metricIdentity))))),
    );
    const output: Record<string, any[]> = {};
    identities
      .filter((id) => showExperimental || !experimental.has(id))
      .forEach((identity) => {
        output[identity] = runs.map((run) => {
          const entry: any = { date: runLabels[runKey(run)]?.split(' · ')[0] || t('실행') };
          allModuleNames.forEach((name) => {
            const samples = metricSamples(
              run.modules.find((m) => m.moduleName === name)?.queries || [],
              identity,
              aggregation,
            );
            entry[name] = samples.length ? samples.reduce((s, x) => s + x.score, 0) / samples.length : null;
          });
          return entry;
        });
      });
    return output;
  }, [runs, allModuleNames, aggregation, runLabels, experimental, showExperimental]);
  const metricChartDomains = useMemo(() => {
    const units = new Map(
      runs.flatMap((run) =>
        run.modules.flatMap((module) =>
          module.queries.flatMap((query) =>
            query.metrics.map((metric) => [metricIdentity(metric), metric.unit] as const),
          ),
        ),
      ),
    );
    return Object.fromEntries(
      Object.entries(metricPerformanceBreakdownData).map(([identity, points]) => [
        identity,
        declaredUnitDomain(
          units.get(identity),
          points.flatMap((point) => allModuleNames.map((name) => point[name])),
        ),
      ]),
    );
  }, [runs, metricPerformanceBreakdownData, allModuleNames]);
  const identities = Array.from(new Set(module?.queries.flatMap((q) => q.metrics.map(metricIdentity)) || []));
  const metricDistributionData = identities
    .filter((id) => showExperimental || !experimental.has(id))
    .map((identity) => {
      const samples = metricSamples(module?.queries || [], identity, aggregation);
      return { metricName: identity, data: histogram(samples.map((s) => s.score)), sampleCount: samples.length };
    });
  const samples = zoomedMetric ? metricSamples(module?.queries || [], zoomedMetric, aggregation) : [];
  const detailedQueryData = samples
    .filter((s) => !selectedBin || inScoreBin(s.score, selectedBin))
    .map((s) => ({ ...s, unit: s.metric.unit }))
    .sort((a, b) => b.score - a.score);
  const notEvaluated =
    module?.queries.flatMap((q) =>
      q.metrics
        .filter((m) => !isEvaluatedMetric(m))
        .map((metric) => ({ query: q.query, queryId: q.queryId, executionIndex: q.executionIndex, metric })),
    ) || [];
  const resetView = () => {
    setZoomedMetric(null);
    setSelectedBin(null);
  };
  return (
    <>
      <S.PageHeader>
        <div>
          <S.Eyebrow>{t('결과 분석')}</S.Eyebrow>
          <h1>{t('평가 결과')}</h1>
          <p>{t('실행 상태와 평가 완료 여부를 먼저 확인하고, 지표별 점수와 질문별 근거를 살펴보세요.')}</p>
        </div>
        <S.Badge>{t('실행 {0}개', runs.length)}</S.Badge>
      </S.PageHeader>
      <S.RunControls aria-label={t('평가 결과 조회 조건')}>
        <label>
          {t('실행 선택')}
          <select
            aria-label={t('실행 선택')}
            disabled={!runs.length}
            value={selectedRun?.runId || selectedRun?.timestamp || ''}
            onChange={(e) => {
              setFollowLatest(false);
              setSelectedTimestamp(e.target.value);
              resetView();
            }}
          >
            <option value="" disabled>
              {runs.length ? t('확인할 실행을 선택하세요') : t('저장된 실행 없음')}
            </option>
            {runs.map((r) => (
              <option key={r.runId || r.timestamp} value={r.runId || r.timestamp}>
                {runLabels[runKey(r)]}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t('비교 기준 실행')}
          <select
            aria-label={t('비교 기준 실행')}
            disabled={!baselineCandidates.length}
            value={usePrevious ? 'auto' : baselineChoice}
            onChange={(e) => setBaselineChoice(e.target.value)}
          >
            <option value="auto">
              {previousRun ? t('직전 실행 자동 선택 · {0}', runLabels[runKey(previousRun)]) : t('이전 실행 없음')}
            </option>
            <option value="">{t('비교 끄기')}</option>
            {baselineCandidates.map((r) => (
              <option key={runKey(r)} value={`run:${runKey(r)}`}>
                {runLabels[runKey(r)]}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t('모듈')}
          <select
            aria-label={t('모듈 선택')}
            disabled={!selectedRun?.modules.length}
            value={moduleName}
            onChange={(e) => {
              setSelectedModule(e.target.value);
              resetView();
            }}
          >
            {!selectedRun?.modules.length && <option value="">{t('평가 기록이 있는 모듈 없음')}</option>}
            {selectedRun?.modules.map((m) => (
              <option key={m.moduleName} value={m.moduleName}>
                {moduleLabels[m.moduleName] || t('모듈')}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t('점수 집계')}
          <select
            aria-label={t('점수 집계')}
            disabled={!module}
            value={aggregation}
            onChange={(e) => {
              setAggregation(e.target.value as Aggregation);
              resetView();
            }}
          >
            <option value="final">{t('질문별 마지막 실행')}</option>
            <option value="query">{t('질문별 실행 평균')}</option>
            <option value="step">{t('모든 실행 단계')}</option>
          </select>
        </label>
        <S.ControlAction>
          {historyOnly && (
            <label>
              <input type="checkbox" checked={followLatest} onChange={(e) => setFollowLatest(e.target.checked)} />
              {t('최근 실행 자동 선택')}
            </label>
          )}
          {experimental.size > 0 && (
            <label>
              <input
                type="checkbox"
                checked={showExperimental}
                onChange={(e) => {
                  setShowExperimental(e.target.checked);
                  resetView();
                }}
              />
              {t('실험 지표 점수 표시')}
            </label>
          )}
          <S.TextButton
            onClick={() => {
              socket.reconnect();
              socket.send({ topic: 'start!' });
            }}
          >
            <RefreshCw size={14} /> {t('새로고침')}
          </S.TextButton>
          <span role="status">{t(connection)}</span>
        </S.ControlAction>
      </S.RunControls>
      <RunHistory
        runs={runs}
        labels={runLabels}
        onDeleted={(keys) => {
          const remaining = runs.filter((run) => !keys.includes(run.timestamp));
          setRuns(remaining);
          if (!selectedRun || !keys.includes(selectedRun.timestamp)) return;
          const latest = remaining.at(-1);
          setSelectedTimestamp(latest ? runKey(latest) : '');
          setSelectedModule('');
          resetView();
        }}
      />
      <EvaluatorSelection
        historyKey={selectedRun?.persisted === false ? undefined : selectedRun?.timestamp}
        onResult={(id) => {
          setFollowLatest(false);
          setSelectedTimestamp(id);
          setSelectedModule('');
        }}
      />
      <EvaluatorResults run={selectedRun} />
      {(persistenceError || selectedRun?.persisted === false) && (
        <S.Alert role="alert">
          {persistenceError ||
            t('이 실행은 이력에 저장되지 않았습니다. 화면을 다시 로드하면 결과가 사라질 수 있습니다.')}
        </S.Alert>
      )}
      {error && (
        <S.Alert role="alert" $danger>
          {t(error)}
        </S.Alert>
      )}
      <EvaluationOverview
        run={selectedRun}
        showExperimental={showExperimental}
        selectModule={(name) => {
          setSelectedModule(name);
          resetView();
          document.getElementById('module-results')?.scrollIntoView({ block: 'start' });
        }}
      />
      <div id="module-results" />
      {!runs.length ? (
        <DashboardEmptyState loaded={loaded} />
      ) : !selectedRun ? (
        <S.ChartBox>
          <S.BoxTitleH3>{t('확인할 실행을 선택하세요')}</S.BoxTitleH3>
          <S.QueryInfoText>
            {t('공유된 저장 이력에는 다른 요청의 결과도 포함됩니다. 위의 실행 선택에서 확인할 기록을 직접 고르세요.')}
          </S.QueryInfoText>
        </S.ChartBox>
      ) : (
        <DashboardView
          metricLabels={metricLabels}
          moduleLabels={moduleLabels}
          selectedRunLabel={selectedRun ? runLabels[runKey(selectedRun)] : ''}
          baselineRunLabel={baselineRun ? runLabels[runKey(baselineRun)] : ''}
          kpiData={selectedKpis(selectedRun)}
          comparisons={comparisons}
          baselineRun={baselineRun}
          selectedRun={selectedRun}
          aggregation={aggregation}
          notEvaluated={notEvaluated}
          zoomedMetric={zoomedMetric}
          selectedDate={selectedRun?.date || ''}
          selectedModule={moduleName}
          zoomedFrequencyData={histogram(samples.map((s) => s.score))}
          modulePerformanceData={modulePerformanceData}
          handleDotClick={(p) => {
            if (p?.payload?.timestamp) {
              setFollowLatest(false);
              setSelectedTimestamp(p.payload.timestamp);
              setSelectedModule(p.dataKey || moduleName);
              resetView();
            }
          }}
          handleFrequencyBarClick={setSelectedBin}
          moduleColors={CHART_COLORS}
          detailedQueryData={detailedQueryData}
          selectedScoreRange={selectedBin ? [selectedBin.start, selectedBin.end] : null}
          metricDistributionData={metricDistributionData}
          experimentalScoresHidden={identities.length > 0 && !metricDistributionData.length}
          metricPerformanceBreakdownData={metricPerformanceBreakdownData}
          metricChartDomains={metricChartDomains}
          handleZoomClick={(m) => {
            setZoomedMetric(m);
            setSelectedBin(null);
          }}
          handleZoomOut={() => setZoomedMetric(null)}
          allModuleNames={allModuleNames}
          evaluatorHealth={selectedRun?.evaluatorHealth}
          diagnosticObservations={selectedRun?.observations || []}
          diagnosticInferences={selectedRun?.inferences || []}
          configFingerprint={selectedRun?.configFingerprint || null}
          executionTrace={selectedRun?.executionTrace || []}
          graphHealth={selectedRun?.graphHealth}
        />
      )}
    </>
  );
};
