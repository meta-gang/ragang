import type { EvaluationRun } from '../../globals/types';

const byDate = (a: EvaluationRun, b: EvaluationRun) => a.date.localeCompare(b.date) || a.timestamp.localeCompare(b.timestamp);

/**
 * Combines a history message with the runs already on screen.
 *
 * A full message replaces every saved run. A partial message, which the server sends while a live
 * feed grows the history, carries only added or changed runs and the keys of removed runs, so the
 * other saved runs are kept. Results that were never saved stay until their saved copy arrives.
 *
 * @param previous Runs on screen.
 * @param parsed Runs in the message.
 * @param partial Whether the message holds only changes.
 * @param removed History keys of deleted runs, for a partial message.
 */
export function mergeHistoryRuns(
  previous: EvaluationRun[],
  parsed: EvaluationRun[],
  partial: boolean,
  removed: string[] = [],
): EvaluationRun[] {
  const replaced = new Set([...parsed.map((run) => run.timestamp), ...removed]);
  const kept = partial ? previous.filter((run) => run.persisted !== false && !replaced.has(run.timestamp)) : [];
  const unsaved = previous.filter((run) => run.persisted === false && !parsed.some((p) => p.runId === run.runId));
  return [...kept, ...parsed, ...unsaved].sort(byDate);
}

type States = Record<string, unknown>;
const isObject = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === 'object' && !Array.isArray(value);

/**
 * Applies a history message to the saved states kept by the page.
 *
 * A full message replaces them. A partial message replaces new or changed runs, merges the new
 * or changed requests of a run listed in `patched`, and drops the runs in `removed`.
 *
 * @param saved Saved states by run key. Not modified.
 * @param data History message from the server.
 * @returns The new states, the runs to transform again, the removed runs, and whether a patch
 *   arrived for a run this page does not have, which needs the full history again.
 */
export function applyHistoryMessage(
  saved: Record<string, States>,
  data: { history?: unknown; partial?: unknown; patched?: unknown; removed?: unknown },
): { saved: Record<string, States>; changed: string[]; removed: string[]; resync: boolean } {
  const incoming = isObject(data.history) ? data.history : {};
  const strings = (value: unknown) => (Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string') : []);
  const partial = data.partial === true;
  const patched = new Set(partial ? strings(data.patched) : []);
  const removed = partial ? strings(data.removed) : [];
  const next: Record<string, States> = partial ? { ...saved } : {};
  const changed: string[] = [];
  let resync = false;
  for (const [key, states] of Object.entries(incoming)) {
    if (!isObject(states)) continue;
    if (patched.has(key)) {
      if (!next[key]) {
        resync = true;
        continue;
      }
      next[key] = { ...next[key], ...states };
    } else next[key] = states;
    changed.push(key);
  }
  for (const key of removed) delete next[key];
  return { saved: next, changed, removed, resync };
}
