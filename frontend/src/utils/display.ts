import { getLanguage, localized, t } from '../i18n';
import type { EvaluationRun, ExecutionTraceEvent, MetricScore } from '../globals/types';
import { metricIdentity } from '../pages/Dashboard/analysis';
import { isExperimentalMetric } from '../pages/Dashboard/metricGuide';

/** Metric name with its unit, marked when the metric is experimental. */
export const metricTitle = (metric: MetricScore): string => {
  const en = metric.scope?.profile_label_en;
  const ko = metric.scope?.profile_label_ko;
  const label =
    typeof en === 'string' && typeof ko === 'string' ? localized({ en, ko }) : metric.scope?.[`profile_label_${getLanguage()}`];
  const name = typeof label === 'string' && label.trim() ? label : metric.name;
  const title = `${name}${metric.unit ? ` [${metric.unit}]` : t(' [단위 없음]')}`;
  return isExperimentalMetric(metric) ? t('{0} (실험 지표)', title) : title;
};
/** Display names are independent of the identity used for calculation and pairing. */
export class MetricDisplayNames {
  private settings = new Map<string, Map<string, number>>();
  /**
   * Names metrics, numbering the evaluator settings when several share a title.
   *
   * @param metrics Metrics shown together.
   * @returns Display names keyed by metric identity. Numbers stay stable for the session.
   */
  labelsFor(metrics: MetricScore[]): Record<string, string> {
    const unique = new Map(metrics.map((metric) => [metricIdentity(metric), metric]));
    // Sorting makes the first assignment independent of source property order.
    Array.from(unique.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .forEach(([identity, metric]) => {
        const title = metricTitle(metric);
        if (!this.settings.has(title)) this.settings.set(title, new Map());
        const variants = this.settings.get(title)!;
        if (!variants.has(identity)) variants.set(identity, variants.size + 1);
      });
    return Object.fromEntries(
      Array.from(unique.entries()).map(([identity, metric]) => {
        const title = metricTitle(metric),
          variants = this.settings.get(title)!;
        return [identity, variants.size > 1 ? t('{0} · 평가 설정 {1}', title, variants.get(identity)) : title];
      }),
    );
  }
}

export const metricDisplayCatalog = new MetricDisplayNames();

/** Stable key of a run. Runs saved without an ID use their timestamp. */
export const runKey = (run: EvaluationRun): string => run.runId || run.timestamp;
/** Display names for runs, numbered from oldest to newest and keyed by `runKey`. */
export function runDisplayNames(runs: EvaluationRun[]): Record<string, string> {
  return Object.fromEntries(
    [...runs]
      .sort((a, b) => a.date.localeCompare(b.date) || a.timestamp.localeCompare(b.timestamp))
      .map((run, index) => [
        runKey(run),
        run.observedRelease
          ? t('배포 {0} · 실행 {1}', run.observedRelease, index + 1)
          : t('실행 {0} · {1}', index + 1, /^\d{4}-\d{2}-\d{2}/.test(run.date) ? run.date : '시각 미기록'),
      ]),
  );
}
/** Numbered question label, with the question text when it was recorded. */
export function questionDisplayName(query: string | undefined, number: number): string {
  return t('질문 {0}{1}', number, typeof query === 'string' && query.trim() ? ` · ${query}` : '');
}

/** Known stage names explain purpose; opaque source identifiers stay in technical details. */
export function moduleDisplayName(id: string, number = 1): string {
  const [base, repetition] = id.split('#');
  const known: Record<string, string> = {
    observed: t('서비스 응답'),
    starter: t('질문 입력'),
    input: t('질문 입력'),
    ret: t('검색'),
    retriever: t('검색'),
    retrieval: t('검색'),
    generation: t('답변 생성'),
    generator: t('답변 생성'),
    gen: t('답변 생성'),
    output: t('답변 출력'),
    final: t('답변 출력'),
    rewrite: t('질문 재작성'),
    critic: t('답변 검증'),
    'E2E-Metrics': t('전체 흐름'),
  };
  const opaque = /^[\da-f-]{16,}$/i.test(base) || base.length > 48 || base.includes('://');
  const title = known[base] || (opaque ? t('모듈 {0}', number) : base.replace(/_/g, ' '));
  return repetition && /^\d+$/.test(repetition) ? t('{0} · {1}회차', title, repetition) : title;
}
/**
 * Names modules, adding a number when different modules would share a title.
 *
 * @param ids Module IDs, optionally with a `#repetition` suffix.
 * @returns Display names keyed by module ID.
 */
export function moduleDisplayNames(ids: string[]): Record<string, string> {
  const unique = Array.from(new Set(ids)),
    bases = Array.from(new Set(unique.map((id) => id.split('#')[0])));
  const titles = bases.map((base, index) => moduleDisplayName(base, index + 1));
  return Object.fromEntries(
    unique.map((id) => {
      const [base, repetition] = id.split('#'),
        index = bases.indexOf(base),
        title = titles[index];
      const matching = bases.filter((_, i) => titles[i] === title);
      const distinct = matching.length > 1 ? `${title} ${matching.indexOf(base) + 1}` : title;
      return [id, repetition && /^\d+$/.test(repetition) ? t('{0} · {1}회차', distinct, repetition) : distinct];
    }),
  );
}
/** Translated label for an execution status. */
export function statusDisplayName(status: string): string {
  return (
    (
      {
        completed: t('완료'),
        failed: t('실패'),
        running: t('실행 중'),
        pending: t('대기'),
        unknown: t('상태 미기록'),
      } as Record<string, string>
    )[status] || t('상태 확인 필요')
  );
}
/** Translated label for the reason an execution ended. */
export function terminationDisplayName(reason: string): string {
  return (
    (
      {
        answer: t('답변 완료'),
        module_error: t('모듈 실행 실패'),
        service_error: t('서비스 요청 실패'),
        scheduler_error: t('다음 단계 연결 실패'),
        max_steps: t('최대 실행 단계 도달'),
        missing_output: t('최종 답변 없음'),
      } as Record<string, string>
    )[reason] || t('종료 상세 확인 필요')
  );
}
/**
 * Prepares the execution trace for display.
 *
 * @param trace Recorded execution steps.
 * @param modules Module display names keyed by module ID.
 * @param queryOrder Query IDs in the order used elsewhere on the page.
 * @returns One row per step with readable labels for its question, parents and successors.
 */
export function traceDisplayRows(trace: ExecutionTraceEvent[], modules: Record<string, string>, queryOrder?: string[]) {
  const queries = Array.from(new Set([...(queryOrder || []), ...trace.map((event) => event.queryId)]));
  return trace.map((event) => {
    const sameQuery = trace.filter((other) => other.queryId === event.queryId);
    const step = (id: string) => {
      const index = sameQuery.findIndex((other) => other.executionId === id);
      return index < 0
        ? t('이전 단계 미기록')
        : t(
            '단계 {0} ({1})',
            index + 1,
            modules[sameQuery[index].moduleId] || moduleDisplayName(sameQuery[index].moduleId),
          );
    };
    return {
      event,
      questionLabel: questionDisplayName(event.query, queries.indexOf(event.queryId) + 1),
      stepLabel: step(event.executionId),
      moduleLabel: t(
        '{0} · {1}회차',
        modules[event.moduleId] || moduleDisplayName(event.moduleId),
        event.executionIndex,
      ),
      parentLabels: event.parentExecutionIds.map(step),
      nextLabels: event.nextModules.map((id) => modules[id] || moduleDisplayName(id)),
      statusLabel: statusDisplayName(event.status),
    };
  });
}

/**
 * Names the series of the live score chart.
 *
 * @param groups Metrics grouped by module.
 * @param metricLabels Display names keyed by metric identity.
 * @param moduleLabels Display names keyed by module ID.
 * @returns Series names keyed by the data key used in the chart.
 */
export function liveSeriesDisplayNames(
  groups: { moduleName: string; metrics: MetricScore[] }[],
  metricLabels: Record<string, string>,
  moduleLabels: Record<string, string>,
): Record<string, string> {
  return Object.fromEntries(
    groups.flatMap((group) =>
      group.metrics.map((metric) => [
        `${group.moduleName} · ${metricIdentity(metric)}`,
        `${moduleLabels[group.moduleName] || moduleDisplayName(group.moduleName)} · ${metricLabels[metricIdentity(metric)] || metricTitle(metric)}`,
      ]),
    ),
  );
}
/** Translated hint on whether higher or lower values are better. */
export function directionDisplayName(direction: string | null | undefined): string {
  return (
    (
      {
        higher: t('높을수록 좋음'),
        lower: t('낮을수록 좋음'),
        higher_is_better: t('높을수록 좋음'),
        lower_is_better: t('낮을수록 좋음'),
      } as Record<string, string>
    )[direction || ''] || t('지표 설명 확인')
  );
}
