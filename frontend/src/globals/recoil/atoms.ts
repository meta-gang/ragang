import { atom } from 'recoil';
import { EvaluationRun, MetricScore } from '@type/index';

/** Lifecycle of one pipeline module while a question is being answered. */
export type ModuleStatus = 'pending' | 'loading' | 'completed' | 'failed' | 'unknown';

/** One row of the live score chart on the TestQuery page. */
export interface LiveMetric {
  query: string;
  queryNumber: number;
  /** Scores keyed by series name. */
  [metricName: string]: string | number;
}

/** Everything the TestQuery page shows for the current conversation. */
export interface TestQueryState {
  messages: { sender: 'user' | 'bot'; text: string }[];
  metrics: { moduleName: string; metrics: MetricScore[]; queryId?: string; query?: string }[];
  moduleStatuses: Record<string, ModuleStatus>;
  liveMetricsHistory: LiveMetric[];
  processedQueryIds?: string[];
}

const defaultTestQueryState: TestQueryState = {
  messages: [],
  metrics: [],
  moduleStatuses: {},
  liveMetricsHistory: [],
};

/** Live-test state. It is global so that it survives navigation between pages. */
export const testQueryState = atom<TestQueryState>({
  key: 'testQueryState',
  default: defaultTestQueryState,
});

/** Evaluation runs received from the backend. The Dashboard page renders its charts from this list. */
export const dashboardResultState = atom<EvaluationRun[]>({
  key: 'dashboardResultState',
  default: [],
});
