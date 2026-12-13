import { t } from '../../i18n';
import type { EvaluationRun, MetricScore, QueryEvaluation } from '../../globals/types';

/** Whether the metric holds a real, finite score. A measured zero counts. */
export const isEvaluatedMetric = (metric: MetricScore): metric is MetricScore & { score: number } =>
  metric.didEval && metric.score !== null && Number.isFinite(metric.score);

/** Missing prerequisites can prevent a measurement without an evaluator malfunction. */
export function measurementStatus(metric: MetricScore): 'measured' | 'unmeasured' | 'failed' {
  if (isEvaluatedMetric(metric)) return 'measured';
  const reason = metric.failure?.type;
  if (!reason || ['not_evaluated', 'insufficient_input', 'missing_input', 'degenerate_samples'].includes(reason))
    return 'unmeasured';
  return 'failed';
}

/** Translated label for `measurementStatus`. */
export function measurementLabel(metric: MetricScore): string {
  const status = measurementStatus(metric);
  return status === 'failed' ? t('측정 실패') : status === 'unmeasured' ? t('미평가') : t('측정 완료');
}

/** Keep evaluator/version changes as separate chart series even when names match. */
export function metricIdentity(metric: MetricScore): string {
  // Keys preserve the full canonical evaluator. Human labels are supplied by
  // the display catalog, so no lossy hash is needed for calculation identity.
  return JSON.stringify([
    metric.name,
    metric.unit,
    metric.metricVersion ?? null,
    metric.direction ?? null,
    evaluatorIdentity(metric.evaluator),
  ]);
}
/** Serialises evaluator settings with sorted keys, so equal settings always compare equal. */
export function evaluatorIdentity(evaluator?: Record<string, any>): string | null {
  const canonical = (value: any): any =>
    Array.isArray(value)
      ? value.map(canonical)
      : value && typeof value === 'object'
        ? Object.fromEntries(
            Object.keys(value)
              .sort()
              .map((key) => [key, canonical(value[key])]),
          )
        : value;
  return evaluator ? JSON.stringify(canonical(evaluator)) : null;
}
export type Aggregation = 'step' | 'query' | 'final';
export type MetricSample = {
  query: string;
  queryId: string;
  answer: string;
  score: number;
  metric: MetricScore;
  executionIndex?: number;
};
/**
 * Collects the scores of one metric, one sample per execution or per question.
 *
 * @param queries Question results of one module.
 * @param identity Metric identity from `metricIdentity`.
 * @param aggregation `step` keeps every execution, `final` the last one, `query` the mean per question.
 * @returns Evaluated samples only. Failed and missing measurements are left out.
 */
export function metricSamples(queries: QueryEvaluation[], identity: string, aggregation: Aggregation): MetricSample[] {
  const grouped = new Map<string, QueryEvaluation[]>();
  queries.forEach((q) => {
    const key = q.queryId || `legacy:${q.query}`;
    grouped.set(key, [...(grouped.get(key) || []), q]);
  });
  if (aggregation === 'step')
    return queries.flatMap((q) =>
      q.metrics
        .filter((m) => metricIdentity(m) === identity && isEvaluatedMetric(m))
        .map((m) => ({
          query: q.query,
          queryId: q.queryId || q.query,
          answer: q.answer,
          score: m.score!,
          metric: m,
          executionIndex: q.executionIndex,
        })),
    );
  return Array.from(grouped.entries()).flatMap(([queryId, qs]) => {
    if (aggregation === 'final') {
      const last = [...qs].sort((a, b) => (a.executionIndex || 1) - (b.executionIndex || 1)).at(-1)!;
      const metric = last.metrics.find((m) => metricIdentity(m) === identity);
      return metric && isEvaluatedMetric(metric)
        ? [
            {
              query: last.query,
              queryId,
              answer: last.answer,
              score: metric.score,
              metric,
              executionIndex: last.executionIndex,
            },
          ]
        : [];
    }
    const samples = qs.flatMap((q) =>
      q.metrics.filter((m) => metricIdentity(m) === identity && isEvaluatedMetric(m)).map((m) => ({ q, m })),
    );
    if (!samples.length) return [];
    const last = samples.at(-1)!;
    return [
      {
        query: last.q.query,
        queryId,
        answer: last.q.answer,
        score: samples.reduce((sum, s) => sum + s.m.score!, 0) / samples.length,
        metric: last.m,
      },
    ];
  });
}
export type ScoreBin = { range: string; start: number; end: number; includeEnd: boolean; count: number };
/** Whether a score belongs to a bin. Only the last bin includes its upper bound. */
export function inScoreBin(score: number, bin: Pick<ScoreBin, 'start' | 'end' | 'includeEnd'>): boolean {
  return score >= bin.start && (bin.includeEnd ? score <= bin.end : score < bin.end);
}
/**
 * Splits scores into ten equal-width bins over the observed range.
 *
 * @param scores Raw scores. Non-finite values are ignored.
 * @returns The bins, or a single one when all scores are equal.
 */
export function histogram(scores: number[]): ScoreBin[] {
  const finite = scores.filter(Number.isFinite);
  if (!finite.length) return [];
  const min = Math.min(...finite),
    max = Math.max(...finite);
  if (min === max) return [{ range: min.toPrecision(4), start: min, end: max, includeEnd: true, count: finite.length }];
  return Array.from({ length: 10 }, (_, i) => {
    const start = min + ((max - min) * i) / 10,
      end = i === 9 ? max : min + ((max - min) * (i + 1)) / 10;
    const bin = { start, end, includeEnd: i === 9 };
    return {
      ...bin,
      range: `${start.toPrecision(3)}–${end.toPrecision(3)}`,
      count: finite.filter((score) => inScoreBin(score, bin)).length,
    };
  });
}
/** Headline figures for a run. Missing data is shown as `N/A`, never as zero. */
export function selectedKpis(run?: EvaluationRun) {
  const health = run?.evaluatorHealth;
  return {
    evaluatedMetrics: health ? String(health.evaluated) : 'N/A',
    notEvaluatedMetrics: health ? String(health.notEvaluated) : 'N/A',
    evaluatorCoverage: health?.coverage == null ? 'N/A' : `${(health.coverage * 100).toFixed(1)}%`,
    traceExecutions: run ? String(run.graphHealth.totalExecutions) : 'N/A',
  };
}
/**
 * Formats a backend timestamp for display.
 *
 * @param value ISO 8601 time (shown in KST) or the legacy `YYMMDDhhmmss` form.
 * @returns Readable time, or the original text when the format is unknown.
 */
export function formatRunTime(value: unknown): string {
  if (typeof value !== 'string' || !value) return t('시각 정보 없음');
  if (/^\d{4}-\d{2}-\d{2}T/.test(value)) {
    const instant = new Date(value);
    if (Number.isFinite(instant.getTime()))
      return (
        new Intl.DateTimeFormat('sv-SE', {
          timeZone: 'Asia/Seoul',
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
          hour12: false,
        }).format(instant) + ' KST'
      );
  }
  const legacy = value.match(/^(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(?:\D.*)?$/);
  if (legacy) return `20${legacy[1]}-${legacy[2]}-${legacy[3]} ${legacy[4]}:${legacy[5]}:${legacy[6]}`;
  // Retain the timezone supplied by the backend rather than inferring the viewer's locale.
  return value;
}

/** Match the CLI's sample IDs first, then exact question text or a legacy request ID. */
function pairSamples<T extends QueryEvaluation>(left: T[], right: T[]) {
  const group = (rows: T[]) => {
    const groups = new Map<string, T[]>();
    for (const row of rows) {
      const key = row.sampleId
        ? `sample:${row.sampleId}`
        : row.queryRecorded !== false && row.query
          ? `query:${JSON.stringify([row.query, row.conversationDigest || ''])}`
          : `id:${JSON.stringify([row.queryId, row.conversationDigest || ''])}`;
      const existing = groups.get(key);
      if (existing) existing.push(row);
      else groups.set(key, [row]);
    }
    return groups;
  };
  const rightGroups = group(right);
  const pairs: [T, T][] = [];
  let duplicateSampleIds = 0,
    changedSampleQuestions = 0;
  for (const [key, before] of Array.from(group(left))) {
    const after = rightGroups.get(key);
    if (!after) continue;
    if (key.startsWith('sample:')) {
      if (before.length !== 1 || after.length !== 1) {
        duplicateSampleIds++;
      } else if (
        (before[0].conversationDigest || '') !== (after[0].conversationDigest || '') ||
        (before[0].queryRecorded !== false && after[0].queryRecorded !== false && before[0].query !== after[0].query)
      ) {
        changedSampleQuestions++;
      } else {
        pairs.push([before[0], after[0]]);
      }
      continue;
    }
    // Reserve common request IDs before pairing additional occurrences of the same text.
    const byId = new Map(after.filter((q) => q.queryId).map((q) => [q.queryId, q]));
    const used = new Set<T>();
    const unmatched: T[] = [];
    for (const row of before) {
      const match = byId.get(row.queryId);
      if (match) {
        pairs.push([row, match]);
        used.add(match);
      } else unmatched.push(row);
    }
    const remaining = after.filter((row) => !used.has(row));
    for (let i = 0; i < Math.min(unmatched.length, remaining.length); i++) pairs.push([unmatched[i], remaining[i]]);
  }
  return { pairs, duplicateSampleIds, changedSampleQuestions };
}

/** Paired last-execution comparison. Judge changes form separate identities, never numeric improvements. */
export function compareModuleRuns(
  baseline: EvaluationRun | undefined,
  candidate: EvaluationRun | undefined,
  moduleName: string,
) {
  if (!baseline || !candidate || baseline.runId === candidate.runId) return [];
  const before = baseline.modules.find((m) => m.moduleName === moduleName)?.queries || [];
  const after = candidate.modules.find((m) => m.moduleName === moduleName)?.queries || [];
  const last = (qs: QueryEvaluation[]) => {
    const groups = new Map<string, QueryEvaluation>();
    qs.forEach((q) => {
      const key = q.queryId || q.sampleId || `legacy:${q.query}`;
      const old = groups.get(key);
      if (!old || (q.executionIndex || 1) >= (old.executionIndex || 1)) groups.set(key, q);
    });
    return Array.from(groups.values());
  };
  type RunSample = QueryEvaluation & { moduleRecorded: boolean };
  const universe = (run: EvaluationRun, records: QueryEvaluation[]): RunSample[] => {
    if (!run.queryOutcomes?.length) return records.map((q) => ({ ...q, moduleRecorded: true }));
    const byId = new Map(records.map((q) => [q.queryId, q]));
    return run.queryOutcomes.map((q) => {
      const record = byId.get(q.queryId);
      return record
        ? { ...record, moduleRecorded: true }
        : {
            query: q.query,
            queryId: q.queryId,
            sampleId: q.sampleId,
            queryRecorded: q.queryRecorded,
            conversationDigest: q.conversationDigest,
            answer: q.answer,
            metrics: [],
            moduleRecorded: false,
          };
    });
  };
  // Pair the attempted-query universe first so an upstream failure cannot
  // disappear merely because this particular module was never reached.
  const left = universe(baseline, last(before)),
    right = universe(candidate, last(after));
  const { pairs, duplicateSampleIds, changedSampleQuestions } = pairSamples(left, right);
  const identities = Array.from(new Set([...left, ...right].flatMap((q) => q.metrics.map(metricIdentity))));
  return identities.map((identity) => {
    const eligible = pairs.flatMap(([a, b]) => {
      const x = a.metrics.find((m) => metricIdentity(m) === identity),
        y = b.metrics.find((m) => metricIdentity(m) === identity);
      return x &&
        y &&
        isEvaluatedMetric(x) &&
        isEvaluatedMetric(y) &&
        evaluatorIdentity(x.evaluator) === evaluatorIdentity(y.evaluator)
        ? [{ x, y }]
        : [];
    });
    const mean = (key: 'x' | 'y') =>
      eligible.length ? eligible.reduce((sum, p) => sum + p[key].score!, 0) / eligible.length : null;
    const baselineMean = mean('x'),
      candidateMean = mean('y');
    const evaluatorVerified = eligible.length > 0 && eligible.every((p) => !!p.x.evaluator && !!p.y.evaluator);
    return {
      identity,
      duplicateSampleIds,
      changedSampleQuestions,
      pairedQueries: pairs.length,
      pairedModuleRecords: pairs.filter(([a, b]) => a.moduleRecorded && b.moduleRecorded).length,
      missingModulePairs: pairs.filter(([a, b]) => !a.moduleRecorded || !b.moduleRecorded).length,
      evaluatedPairs: eligible.length,
      baselineQueries: left.length,
      candidateQueries: right.length,
      baselineMean,
      candidateMean,
      delta: evaluatorVerified && baselineMean !== null && candidateMean !== null ? candidateMean - baselineMean : null,
      evaluatorVerified,
      unmatchedQueries: left.length + right.length - 2 * pairs.length,
    };
  });
}
