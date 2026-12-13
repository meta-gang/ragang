import type { MetricScore } from '../globals/types';

export type JudgeNotice = Record<string, string>;

/** The dashboard can show saved history before, or without, the evaluator settings reply. */
const fallback: JudgeNotice = {
  ko: '모델이 판정한 결과라 정확하지 않을 수 있어요. 한 번 확인해 주세요. 정확도는 판정 모델의 성능에 따라 달라져요.',
  en: 'These results were judged by a model and may be inaccurate. Please review them. Their accuracy depends on the judge model.',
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

/** The model that judged a result: the recorded setting of a toolkit metric, or the model of its adapter. */
export function judgeModel(metric: MetricScore): string | undefined {
  const evaluator = metric.evaluator as
    | {
        settings?: { model?: unknown };
        adapters?: { role?: unknown; model?: unknown; settings?: { model?: unknown } }[];
      }
    | null
    | undefined;
  const adapter = Array.isArray(evaluator?.adapters) ? evaluator.adapters.find((a) => a?.role === 'llm') : undefined;
  return [evaluator?.settings?.model, adapter?.model, adapter?.settings?.model].find(
    (name): name is string => typeof name === 'string' && !!name.trim(),
  );
}

/** Cause and next step for each way a judge can fail. The server sends the keys. */
export const judgeFailures: Record<string, string> = {
  judge_unreachable: '판정 모델 서버에 연결할 수 없습니다. 서버가 켜져 있는지, 주소가 맞는지 확인하세요.',
  judge_credentials_missing: '판정 모델의 API 키가 없습니다. 지표 선택 화면에서 키를 입력하세요.',
  judge_credentials_rejected: '판정 모델 서버가 API 키나 권한을 거절했습니다. 키와 계정을 확인하세요.',
  judge_timeout: '판정 모델 서버가 제때 응답하지 않았습니다. 서버 부하를 확인하거나 더 작은 모델을 쓰세요.',
  judge_rate_limited: '사용량 제한 때문에 요청이 거절되었습니다. 잠시 기다리거나 계정의 한도를 확인하세요.',
  judge_model_not_found: '서버에 이 모델이 없습니다. 모델 이름과 모델이 올라와 있는지 확인하세요.',
  judge_address_not_found:
    '서버는 응답했지만 이 주소에는 아무것도 없습니다. 보통 /v1로 끝나는 주소와 모델 이름을 확인하세요.',
  judge_incompatible_server: '이 주소의 서버는 OpenAI 호환 형식으로 답하지 않습니다. 포트와 주소를 확인하세요.',
  judge_format_unsupported:
    '이 서버는 지표에 필요한 구조화 출력(response_format)을 지원하지 않습니다. 서버를 업데이트하거나 다른 서버를 쓰세요.',
  judge_context_exceeded:
    '요청이 판정 모델의 문맥 길이보다 깁니다. 서버의 문맥 길이를 늘리거나 더 긴 문맥을 지원하는 모델을 쓰세요.',
  judge_request_rejected: '판정 모델 서버가 요청을 거절했습니다.',
  judge_server_error: '판정 모델 서버가 요청을 처리하다 실패했습니다. 서버 로그를 확인하세요.',
  judge_output_truncated:
    '판정 모델의 답이 길이 제한에서 잘렸습니다. 문맥 길이를 늘리거나 긴 추론 없이 답하는 모델을 쓰세요.',
  judge_refused: '판정 모델이 이 요청에 답하지 않겠다고 했습니다.',
  invalid_judge_output: '판정 모델이 답했지만 필요한 형식이 아닙니다. 더 큰 모델이 형식을 잘 지킵니다.',
};

/** The recorded reply of the judge server, as plain text. It comes from another program and is untrusted. */
export function serverReply(status: unknown, message: unknown): string {
  return [typeof status === 'number' ? `HTTP ${status}` : '', typeof message === 'string' ? message.slice(0, 200) : '']
    .filter(Boolean)
    .join(': ');
}
