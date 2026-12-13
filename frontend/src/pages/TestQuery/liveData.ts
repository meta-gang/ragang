import { t } from '../../i18n';
import { normalizeMetric } from '../Dashboard/transformData';
import { metricIdentity } from '../Dashboard/analysis';
import type { TestQueryState } from '../../globals/recoil/atoms';

/** Every query in a batched result is consumed once, including failed and metric-free queries. */
export function appendLiveResult(
  previous: TestQueryState,
  states: Record<string, any>,
  source: 'live' | 'history' = 'live',
): TestQueryState {
  const result: TestQueryState = {
    ...previous,
    messages: [...previous.messages],
    metrics: previous.metrics.map((g) => ({ ...g, metrics: [...g.metrics] })),
    liveMetricsHistory: [...previous.liveMetricsHistory],
    processedQueryIds: [...(previous.processedQueryIds || [])],
  };
  for (const [queryId, state] of Object.entries(states || {})) {
    if (!state || typeof state !== 'object' || result.processedQueryIds!.includes(queryId)) continue;
    result.processedQueryIds!.push(queryId);
    const failed = state.execution_summary?.terminated === true;
    const query = typeof state.query === 'string' ? state.query : t('질문 정보 없음');
    result.messages.push({
      sender: 'bot',
      text: t(
        '{0}질문: {1}\n{2}',
        source === 'history' ? t('저장된 결과\n') : '',
        query,
        failed
          ? t(
              '실행 실패 ({0}). 저장된 진단을 확인하세요.',
              state.execution_summary?.termination_reason || t('원인 미기록'),
            )
          : state.gen || t('답변이 기록되지 않았습니다.'),
      ),
    });
    const groups: { moduleName: string; metrics: ReturnType<typeof normalizeMetric>[] }[] = [];
    Object.entries(state.snapshots || {}).forEach(([moduleName, snapshots]) => {
      if (!Array.isArray(snapshots)) return;
      snapshots.forEach((snapshot, index) => {
        const metrics = Array.isArray(snapshot?.performances)
          ? snapshot.performances.map((p: any) => normalizeMetric(p))
          : [];
        if (metrics.length) groups.push({ moduleName: `${moduleName}#${index + 1}`, metrics });
      });
    });
    if (Array.isArray(state.performances) && state.performances.length)
      groups.push({
        moduleName: 'E2E-Metrics',
        metrics: state.performances.map((p: any) => normalizeMetric(p, 'Unknown E2E')),
      });
    const chart: any = { queryNumber: result.liveMetricsHistory.length + 1, query, queryId };
    groups.forEach((group) => {
      const existing = result.metrics.find((g) => g.moduleName === group.moduleName && g.queryId === queryId);
      if (existing) existing.metrics.push(...group.metrics);
      else result.metrics.push({ ...group, queryId, query });
      group.metrics.forEach((metric) => {
        if (metric.didEval && metric.score !== null)
          chart[`${group.moduleName} · ${metricIdentity(metric)}`] = metric.score;
      });
    });
    result.liveMetricsHistory.push(chart);
  }
  return result;
}
/** Key of a module status, scoped to the question when one is known. */
export function statusKey(moduleId: string, queryId?: string) {
  return queryId ? `${queryId}::${moduleId}` : moduleId;
}
/**
 * Maps current and legacy module events to one status name.
 *
 * @param message Module event. Older backends send `statu` instead of `status`.
 * @returns `failed`, `completed`, `loading` or `pending`.
 */
export function normalizedStatus(message: any): string {
  if (message.status === 'failed' || message.statu === 'failed') return 'failed';
  if (message.status === 'completed' || message.statu === 'completed' || message.statu === 'end') return 'completed';
  if (message.statu === 'start' || message.statu === 'running' || message.status === 'running') return 'loading';
  return 'pending';
}

export interface LiveExecution {
  id: string;
  moduleId: string;
  status: string;
  repetition: number;
  nextModules: string[];
}
export interface LiveQueryDetail {
  query: string;
  executions: LiveExecution[];
  outcome?: 'completed' | 'failed';
}

/** Count correlated execution IDs once; a start/end pair is one step, not two. */
export function appendExecutionStatus(previous: LiveQueryDetail | undefined, message: any): LiveQueryDetail {
  const detail: LiveQueryDetail = previous || { query: '', executions: [] };
  if (typeof message.execution_id !== 'string' || !message.execution_id || typeof message.module !== 'string')
    return detail;
  const existing = detail.executions.find((execution) => execution.id === message.execution_id);
  const execution: LiveExecution = {
    id: message.execution_id,
    moduleId: message.module,
    status: normalizedStatus(message),
    repetition: existing?.repetition || detail.executions.filter((item) => item.moduleId === message.module).length + 1,
    nextModules: existing?.nextModules || [],
  };
  return {
    ...detail,
    executions: existing
      ? detail.executions.map((item) => (item.id === execution.id ? execution : item))
      : [...detail.executions, execution],
  };
}

/** Persisted trace is the authority for completed steps and actually selected successors. */
export function queryExecutionDetail(state: any): LiveQueryDetail {
  const executions: LiveExecution[] = [];
  for (const event of Array.isArray(state?.execution_trace) ? state.execution_trace : []) {
    if (typeof event?.execution_id !== 'string' || typeof event?.module_id !== 'string') continue;
    executions.push({
      id: event.execution_id,
      moduleId: event.module_id,
      status: ['running', 'completed', 'failed'].includes(event.status)
        ? normalizedStatus({ status: event.status })
        : 'unknown',
      repetition:
        Number.isInteger(event.execution_index) && event.execution_index > 0
          ? event.execution_index
          : executions.filter((item) => item.moduleId === event.module_id).length + 1,
      nextModules: Array.isArray(event.next_modules)
        ? event.next_modules.filter((id: any) => typeof id === 'string')
        : [],
    });
  }
  return {
    query: typeof state?.query === 'string' ? state.query : '',
    executions,
    outcome:
      state?.execution_summary?.terminated === true || state?.execution_summary?.success === false
        ? 'failed'
        : state?.execution_summary?.success === true ||
            state?.execution_summary?.termination_reason === 'answer' ||
            (typeof state?.gen === 'string' &&
              state.gen.trim().length > 0 &&
              !state?.execution_summary?.termination_reason)
          ? 'completed'
          : undefined,
  };
}
