import type { MetricScore } from '../globals/types';

export type JudgeNotice = Record<string, string>;

/** The dashboard can show saved history before, or without, the evaluator settings reply. */
const fallback: JudgeNotice = {
  ko: '모델이 판정한 결과라 정확하지 않을 수 있어요. 한 번 확인해 주세요.',
  en: 'These results were judged by a model and may be inaccurate. Please review them.',
};
let notice = fallback;
const listeners = new Set<() => void>();

/** Registers a listener for notice changes and returns the function that removes it. */
export const subscribeJudgeNotice = (listener: () => void) => {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
};
/** Returns the current notice texts keyed by language. */
export const getJudgeNotice = () => notice;

/** Use the wording sent by the backend (`judge_notice`). Anything else keeps the current text. */
export function receiveJudgeNotice(value: unknown) {
  if (!value || typeof value !== 'object') return;
  const texts = Object.entries(value).filter(([, text]) => typeof text === 'string' && text.trim());
  if (!texts.length || texts.every(([locale, text]) => notice[locale] === text)) return;
  notice = { ...notice, ...Object.fromEntries(texts) };
  listeners.forEach((listener) => listener());
}

/** Whether a model, rather than a calculation, decided this result. Read from the recorded evaluator. */
export function isJudgeMetric(metric: MetricScore): boolean {
  if (metric.scope?.toolkit_metric) return typeof metric.evaluator?.settings?.model === 'string';
  const implementation = metric.evaluator?.implementation;
  if (typeof implementation === 'string' && /(^|\.)llm_based\./.test(implementation)) return true;
  // Custom judges are recognised by what they recorded.
  return (
    metric.scope?.signal === 'context_sufficiency' ||
    metric.scope?.signal === 'answer_abstention' ||
    !!metric.evidence?.some((e) => e.grounded !== undefined)
  );
}
