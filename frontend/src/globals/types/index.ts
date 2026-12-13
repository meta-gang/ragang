/** Data types shared across the dashboard. */

/** Where a score came from: the profile, stage and inputs recorded by the backend. */
export type MetricScope = {
  input_execution_ids?: Record<string, string>;
  [field: string]: string | number | boolean | Record<string, string> | undefined;
};

/** One metric result. */
export type MetricScore = {
  name: string; // For example "Context-Relevancy".
  score: number | null; // Null when the evaluation failed or did not run.
  didEval: boolean; // True only when the evaluation actually succeeded.
  unit: string; // Unit or range declared by the backend. Never converted to a percentage.
  evaluator?: Record<string, any>;
  failure?: {
    type?: string;
    message?: string;
    reasonCode?: string;
    httpStatus?: number;
    serverMessage?: string;
  } | null;
  evidence?: {
    claim_id?: string;
    claim?: string;
    grounded?: boolean;
    sufficient?: boolean;
    abstained?: boolean;
    source_attribution_verified?: boolean;
    source_document_indices?: number[];
    reason?: string;
  }[];
  scope?: MetricScope;
  direction?: string | null;
  metricVersion?: string | null;
  sourceDocuments?: string[];
  sourceReferences?: { sourceId?: string; version?: string }[];
};

/** The answer to one question and its metric results. */
export type QueryEvaluation = {
  query: string;
  answer: string;
  metrics: MetricScore[];
  executionIndex?: number;
  executionId?: string;
  queryId?: string;
  sampleId?: string;
  queryRecorded?: boolean;
  conversationDigest?: string;
};

/** Evaluation results of one pipeline module, such as retrieval or generation. */
export type ModuleEvaluation = {
  moduleName: string; // For example "MyRetrievalModule".
  queries: QueryEvaluation[];
  isStarter?: boolean; // Starter modules are left out of the graph.
};

export type EvaluatorHealth = {
  evaluated: number;
  notEvaluated: number;
  coverage: number | null;
};

export type DiagnosticObservation = {
  code: string;
  stage: string;
  message: string;
  module?: string;
  metric?: string;
  query?: string;
  failureType?: string;
};

export type DiagnosticInference = {
  code: string;
  possibleCause: string;
  confidence: 'high' | 'medium' | 'low';
  nextAction: string;
  query?: string;
};

export type ExecutionTraceEvent = {
  query: string;
  queryId: string;
  executionId: string;
  moduleId: string;
  executionIndex: number;
  revisitCount: number;
  parentExecutionIds: string[];
  status: 'completed' | 'failed' | string;
  latencySeconds: number | null;
  nextModules: string[];
  failureType?: string;
};

export type GraphHealth = {
  totalExecutions: number;
  failedExecutions: number;
  moduleRevisits: number;
  cycleOrRetryObserved: boolean;
  terminatedQueries: number;
  totalLatencySeconds: number;
};

/** One complete evaluation run of a pipeline. */
export type EvaluationRun = {
  date: string; // Display time, see `formatRunTime`.
  timestamp: string; // Raw backend timestamp such as "251130212120", used for sorting.
  modules: ModuleEvaluation[];
  evaluatorHealth: EvaluatorHealth;
  observations: DiagnosticObservation[];
  inferences: DiagnosticInference[];
  configFingerprint: string | null;
  executionTrace: ExecutionTraceEvent[];
  graphHealth: GraphHealth;
  runId?: string;
  requestId?: string;
  observedRelease?: string;
  persisted?: boolean;
  pipelineHealth?: { attempted: number; succeeded: number; failed: number; unknown: number };
  queryOutcomes?: {
    queryId: string;
    sampleId?: string;
    queryRecorded?: boolean;
    conversationDigest?: string;
    conversation?: { role: 'user' | 'assistant'; content: string }[];
    query: string;
    answer: string;
    status: string;
    reason: string;
    observedAt?: string;
    documents?: { text: string; sourceId?: string; version?: string }[];
  }[];
  evaluationPlan?: { notReachedE2E: number; notReachedModuleMetrics: number; notReachedModules: string[] };
  timing?: { evaluatorSeconds: number; queryWallSecondsSum: number };
};
