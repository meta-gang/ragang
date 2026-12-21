import type { EvaluationRun, MetricScore } from '../../globals/types';
import { isEvaluatedMetric, measurementStatus } from './analysis';

export const stages = ['retriever', 'generator', 'end_to_end'] as const;
export type Stage = (typeof stages)[number];
import type { Copy } from '../../i18n';
export type { Copy };
export type Criterion = { id: string; stage: Stage; label: Copy; critical: boolean };
export type Profile = { id: string; name: Copy; criteria: Criterion[]; version?: string };
export type Catalog = { version: string; profiles: Profile[] };

/**
 * Determines which evaluation stage a metric belongs to.
 *
 * @param metric Metric result.
 * @param module Module that recorded it.
 * @returns The declared stage, the one implied by older built-in metrics, or undefined.
 */
export function stageOf(metric: MetricScore, module: string): Stage | undefined {
  const declared = metric.scope?.evaluation_stage;
  if (stages.includes(declared as Stage)) return declared as Stage;
  const implementation: unknown = metric.evaluator?.implementation;
  const historic =
    typeof implementation === 'string'
      ? /^ragang\.metrics\.builtin\.(retriever|generator|e2e)\./.exec(implementation)?.[1]
      : undefined;
  if (historic) return historic === 'e2e' ? 'end_to_end' : (historic as Stage);
  return module === 'E2E-Metrics' ? 'end_to_end' : undefined;
}

export type StageCount = { pass: number; fail: number; unknown: number; error: number };
export type CheckStatus = keyof StageCount;
type Latest = { execution: number; scores: MetricScore[]; module: string };

/**
 * Combines the critical and end-to-end criteria of one question.
 *
 * @param profile Selected evaluation profile.
 * @param decisions Criterion results for the question.
 * @returns `fail` takes precedence over `error`; `pass` requires every check to pass.
 */
export function businessOutcome(profile?: Profile, decisions?: Map<string, CheckStatus>): CheckStatus {
  if (!profile || !decisions || !profile.criteria.some((c) => c.stage === 'end_to_end')) return 'unknown';
  const checks = profile.criteria.filter((c) => c.critical || c.stage === 'end_to_end');
  const results = checks.map((c) => decisions.get(c.id));
  if (results.includes('fail')) return 'fail';
  if (results.includes('error')) return 'error';
  return results.every((status) => status === 'pass') ? 'pass' : 'unknown';
}

/** Use the final observation from each module for each question, without combining rubric versions. */
export function summarizeProfile(run: EvaluationRun, profile: Profile, version: string, rubric: string) {
  const byQuery = new Map<string, Map<string, Map<string, Latest>>>();
  const keys = new Set(run.queryOutcomes?.map((q) => q.queryId));
  for (const module of run.modules)
    for (const query of module.queries) {
      if (!query.queryId) continue;
      keys.add(query.queryId);
      for (const metric of query.metrics) {
        const scope = metric.scope;
        if (scope?.profile_id !== profile.id || scope.profile_version !== version || scope.rubric_version !== rubric)
          continue;
        const id = scope.criterion_id;
        if (typeof id !== 'string') continue;
        if (!byQuery.has(query.queryId)) byQuery.set(query.queryId, new Map());
        const criteria = byQuery.get(query.queryId)!;
        if (!criteria.has(id)) criteria.set(id, new Map());
        const modules = criteria.get(id)!;
        const previous = modules.get(module.moduleName);
        const execution = query.executionIndex ?? 1;
        if (!previous || execution > previous.execution)
          modules.set(module.moduleName, { execution, scores: [metric], module: module.moduleName });
        else if (execution === previous.execution) previous.scores.push(metric);
      }
    }
  const totals = Object.fromEntries(
    stages.map((stage) => [stage, { pass: 0, fail: 0, unknown: 0, error: 0 }]),
  ) as Record<Stage, StageCount>;
  const criteria = Object.fromEntries(
    profile.criteria.map((c) => [c.id, { pass: 0, fail: 0, unknown: 0, error: 0 }]),
  ) as Record<string, StageCount>;
  let criticalFailures = 0,
    missingCritical = 0;
  const decisions = new Map<string, Map<string, CheckStatus>>();
  for (const queryId of Array.from(keys)) {
    const statuses = new Map<string, CheckStatus>();
    decisions.set(queryId, statuses);
    for (const criterion of profile.criteria) {
      const modules = byQuery.get(queryId)?.get(criterion.id);
      const result = modules?.size === 1 ? Array.from(modules.values())[0] : undefined;
      const metric = result?.scores.length === 1 ? result.scores[0] : undefined;
      const stage = metric?.scope?.evaluation_stage;
      let status: CheckStatus = 'unknown';
      if (metric && (stage === undefined || stage === criterion.stage)) {
        if (measurementStatus(metric) === 'failed') status = 'error';
        else if (!metric.failure && metric.unit === 'binary' && isEvaluatedMetric(metric)) {
          if (metric.score === 1) status = 'pass';
          if (metric.score === 0) status = 'fail';
        }
      }
      statuses.set(criterion.id, status);
      criteria[criterion.id][status]++;
    }
    const critical = profile.criteria.filter((c) => c.critical).map((c) => statuses.get(c.id));
    if (critical.includes('fail')) criticalFailures++;
    if (critical.includes('unknown') || critical.includes('error')) missingCritical++;
    for (const stage of stages) {
      const results = profile.criteria.filter((c) => c.stage === stage).map((c) => statuses.get(c.id));
      const label = results.includes('fail')
        ? 'fail'
        : results.includes('error')
          ? 'error'
          : results.length && results.every((x) => x === 'pass')
            ? 'pass'
            : 'unknown';
      totals[stage][label]++;
    }
  }
  return { totals, criteria, decisions, criticalFailures, missingCritical, questions: keys.size };
}
