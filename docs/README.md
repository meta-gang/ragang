# RAGANG Documentation Index

Welcome to the comprehensive documentation repository for **RAGANG** (*Ground-Truth-Free RAG Evaluation and Diagnosis Framework*).

---

## 🏛️ Architecture & System Design
- [Architecture Overview](architecture/overview.md) — Core engine design, FlowEngine, module contracts, container topologies, and execution lifecycle.
- [Graph & Cycle Execution Tracing](graph-rag/execution-trace.md) — Lineage recording, parent execution tracking, revisit counters, and bounded loop execution.

---

## 📊 Evaluation Contracts & Methodologies
- [Evaluation Contract](evaluation/EVALUATION.md) — Formal definitions of `Evaluated`, `Not Evaluated`, and `Invalid` states; safe evaluator provenance.
- [Metric Catalog](evaluation/metrics.md) — Built-in retriever, generator, and end-to-end metrics, parameters, and interpretation constraints.
- [Judge Models](evaluation/judge-models.md) — Choosing and validating a judge model, connection checks, structured output, and failure causes.
- [Counterfactual Evaluation Guide](evaluation/counterfactual.md) — Deterministic context perturbation probes (distractor, conflict, noise, dropout, shuffle).
- [2026-12 고도화: 조사·결정·대시보드 설계](development/MODERNIZATION_2026_12.md) — 형태소 기반 어휘 지표, 문맥 충분성·답변 회피, 비교 불확실성.
- [Research Alignment](evaluation/research-alignment.md) — Gold-free evaluation paradigms, academic citations, and grounding principles.

---

## 🔬 Research & Benchmarking
- [업무 성공·실패와 평가기 점검](research/metric-library-audit.md) — 수치 경계, 생성·근거 평가, 단위가 다른 정책값을 검증한 결과와 라이브러리 선택.
- [한국 기업 문서와 판정 사례](research/company-korean-sources.md) · [한국어 판정기 검증](validation/KOREAN_JUDGE_CALIBRATION.md) — 고정한 원문·질문·대조 답변과 로컬 모델 평가 절차.
- [한국어 검색 점수와 대시보드 판정 근거](research/korean-retrieval-and-judgments.md) — KorQuAD 963개 질문에서의 Kiwi 비교, 두 RAG 경로에서 확인한 회귀, 최신 연구의 제품 반영 결과.
- [Benchmark Protocol](research/benchmark_protocol.md) — Standards for ground-truth-free benchmarking, configuration fingerprints, and reporting rules.
- [Experiment Design Guide](research/experiment_design.md) — Controlled experiment methodologies for linear, branching, retry, and cyclic pipelines.
- [Limitations & Scope Definition](research/limitations.md) — Explicit boundaries: no KG quality scoring, no causal guarantees, no fake overall scores.
- [Research Roadmap](research/roadmap.md) — Active milestones and future research directions for 2026–2027.

---

## ✅ Validation & Acceptance Reports
- [요청 연결·자동 사용자 과제 검증 (2026-11-03)](validation/REQUEST_USABILITY_2026.md) — 내 요청의 진행·완료·복구를 정확히 연결하고 자동 회귀를 반복하는 흐름.
- [다섯 사용자 과제와 자동 검증팩](validation/USABILITY_TASKS.md) — 반복 가능한 오프라인 수용 검사와 실제 사용자 검사의 구분.
- [요청 연결·동시 실행·복구](development/DASHBOARD_REQUESTS.md) — 짧은 표시 이름과 내부 요청 ID, 중복 실행 방지·복구 범위.
- [대시보드 디자인·한글·사용 흐름 검증 (2026-11-03)](validation/DASHBOARD_REDESIGN_2026.md) — 새 탐색·한글 글꼴·차트·복합 그래프·키보드 및 반응형 검증.
- [표시 단순화·복합 그래프·첫 사용 안내 검증 (2026-10-26)](validation/USABILITY_GRAPH_ONBOARDING_2026.md) — 당시 사용자 흐름·그래프 결함 수정·오프라인 검증 범위.
- [페르소나 기반 신뢰성 개선 (2026-10-25)](validation/PERSONA_HARDENING_2026.md) — 다섯 사용자 시나리오와 재현 문제·해결·한계.
- [페르소나 edge case 점검과 지표 계산 검증 (2026-12-18)](validation/PERSONA_EDGE_CASES_2026_12_18.md) — 다섯 사용자 시나리오에서 찾은 문제 11개, 모든 내장 지표의 독립 계산 대조.

아래는 각 문서의 작성 시점에 해당하는 과거 기록입니다. 현재 환경의 실제 모델·DB 연동 검증 여부는 최신 보고서를 기준으로 확인하세요.

- [Final Validation Report](validation/FINAL_VALIDATION_REPORT.md) — Comprehensive acceptance matrix, live/offline test evidence, and release readiness.
- [Browser Acceptance Validation](validation/BROWSER_ACCEPTANCE.md) — Full 17-item browser acceptance checklist verified in real Chrome/Chromium.
- [Live Acceptance Report](validation/LIVE_ACCEPTANCE.md) — Integration testing with live Ollama LLM and Milvus vector database.
- [Validation Audit](validation/VALIDATION_AUDIT.md) — Regression harness audit comparing `origin/main` vs `origin/validation`.

---

## 🔒 Security & Provenance
- [Credential Exposure Audit](security/CREDENTIAL_EXPOSURE.md) — Sanitization audit, pattern masking, and local credential triage.
- [Dependency Risk Assessment](security/DEPENDENCY_RISK.md) — Python and npm package vulnerability assessment and operational triage.

---

## 🛠️ Development & Operations
- [Development Guide](development/DEVELOPMENT.md) — Local environment setup, testing procedures, metric checklists, and coding conventions.
- [Release Policy](development/RELEASE.md) — Reproducible wheel packaging, frontend bundle synchronization, and release criteria.
- [2026 Modernization Summary](development/MODERNIZATION_2026.md) — Key modernization improvements and engineering changes.
- [Frontend Provenance](development/FRONTEND_PROVENANCE.md) — Source tracking, exact commit SHA, and deterministic asset build verification.
- [Generated Asset Inventory](development/GENERATED_ASSET_INVENTORY.md) — Inventory of tracked production bundles and orphan artifacts.
- [Interactive Demo Guide](demo/DEMO.md) — Live Ollama/Milvus and offline local demo workflows.
- [Issue Tracker Archive](development/ISSUE.md) & [Code Review Log](development/REVIEW.md) — Historical resolution logs.
