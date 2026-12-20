# RAGANG Research & Development Roadmap

## Vision
To establish the de facto open standard for ground-truth-free evaluation, diagnostic tracing, and robustness benchmarking across linear, agentic, and graph-based retrieval-augmented generation systems.

---

## Phase Milestones

### 2026 Core Modernization (Completed)
- [x] **Ground-Truth-Free Core**: Distinguish evaluated zero from `not_evaluated`; isolate metric failures without pipeline aborts.
- [x] **Safe Evaluator Provenance**: Redacted config fingerprints, adapter model metadata, and sanitized error serialization.
- [x] **Execution Trace & Diagnostics**: Full DAG and cycle execution lineage tracking, revisit counters, `max_steps` termination, and separated observations/inferences.
- [x] **Deterministic Counterfactual Framework**: Perturbation engine (`distractor`, `conflict`, `noise`, `dropout`, `shuffle`) with non-causal comparison.
- [x] **Browser-Verified Web UI**: Modernized React/TypeScript dashboard with DAG visualization, real-time WebSocket telemetry, and honest metric rendering.

### Near-Term Research Focus (Q3–Q4 2026)
- [x] **Paired Comparison Uncertainty (2026-12)**: Deterministic paired-bootstrap intervals and per-query win/tie/loss counts in `compare_runs`.
- [x] **Selective Generation Signals (2026-12)**: Gold-free context sufficiency and answer abstention judges with combined diagnosis.
- [x] **Language-Aware Lexical Metrics (2026-12)**: Morphological (Kiwi) analysis and stopword removal for Korean/English token metrics.
- [ ] **Multi-Run Distribution Analysis**: Extended statistical aggregation across repeated runs (bootstrapping for large sample sizes, inter-annotator agreement metrics for LLM judges).
- [x] **Judge Repeatability & Agreement (2026-12)**: `calibrate --repeat` disagreement rate and Krippendorff α, Cohen κ against human labels, and `ragang judge agreement` across judges.
- [x] **Human-Anchored Judge Means (2026-12)**: Prediction-powered (PPI++) correction of judge means with a random human-labeled subset (`ragang judge correct`).
- [x] **Citation Support (2026-12)**: TREC 2025 RAG-style weighted citation precision and recall for answers that cite retrieved documents.
- [ ] **Judge Reliability Benchmarking**: Positional and prompt sensitivity of LLM judges.
- [ ] **Token & Energy Telemetry**: Granular token consumption and latency profiling per pipeline module.
- [ ] **Agentic Tool-Use Diagnostics**: Specialized observation rules for tool call retries, parameter parsing errors, and multi-turn conversational RAG state.

### Long-Term Research Explorations (2027+)
- [ ] **Adaptive Test-Query Synthesis**: Active-learning-driven query generation targeting identified pipeline weak points (e.g., low context coverage clusters).
- [ ] **Standardized Robustness Leaderboards**: Open benchmark datasets evaluating retrieval noise tolerance and refusal calibration across public LLM foundations.
- [ ] **Federated Evaluation Protocols**: Privacy-preserving evaluation telemetry for enterprise multi-tenant deployments.
