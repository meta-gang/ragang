# RAGANG 2026-12 고도화: 조사, 결정, 대시보드 설계

기준일: 2026-12-09. [2026-08 현대화 결정](MODERNIZATION_2026.md)의 P2 항목과 그 이후 공개된
연구를 다시 검토했다. 판단 기준은 기존과 같다. gold-free 평가와 개선 진단에 직접 기여하지
않으면 채택하지 않는다.

## 조사 결과

| 출처 | 핵심 내용 | RAGANG 적용 |
| --- | --- | --- |
| [Sufficient Context (Joren et al., ICLR 2025)](https://arxiv.org/abs/2411.06037) | 정답 없이도 "문맥이 확정적 답변에 충분한가"를 판정할 수 있다. 강한 모델도 문맥이 불충분할 때 회피하지 않고 환각하는 경우가 많다. | **채택**: `ContextSufficiencyMetric`, `AnswerAbstentionMetric`, 진단 규칙 |
| [GRAB-RAG (IJCNLP-AACL 2026)](https://aclanthology.org/2026.aacl-long.153.pdf) | 프롬프트 기반 회피는 문맥 누락에는 동작하지만 오도 문맥에는 실패한다. 충분성 판정은 사실성 판정이 아니다. | **한계로 반영**: 지표 문서와 진단 문구에 충분성 ≠ 사실성 명시, conflict probe 병행 권고 |
| [Q-CARE (arXiv 2608.11238)](https://arxiv.org/abs/2608.11238) | 질의를 하위 질의로, 답변을 원자적 주장으로 나눠 query coverage와 claim verifiability를 reference-free로 측정한다. 인간 판단과의 상관이 기존 지표보다 높다. | **부분 채택**: 어휘 수준의 `QueryTermCoverageMetric`. LLM 기반 하위 질의 coverage는 후속 |
| [GroGU (arXiv 2601.23129)](https://arxiv.org/abs/2601.23129) | 생성 모델의 엔트로피로 문서의 효용을 정답 없이 추정한다. 모델별로 다르다. | **보류**: token logprob을 제공하는 adapter 계약이 먼저 필요 |
| [RAGVue (arXiv 2601.04196)](https://arxiv.org/abs/2601.04196) | Retrieval, relevance/completeness, claim faithfulness, judge calibration을 분리해 설명 가능한 진단을 제공한다. | 기존 단계별 진단 방향과 일치. 대시보드 설계에 반영 |
| [Fixed-Budget RAG Stress Test](https://arxiv.org/html/2605.27789) (08월 조사) | 통제되지 않은 비교와 군집을 무시한 통계는 개선을 과장한다. | **채택**: paired bootstrap 구간과 질문별 승패 집계. 한계를 명시 |

한국어 형태소 분석기는 [kiwipiepy](https://github.com/bab2min/kiwipiepy)를 선택했다.
순수 pip wheel로 설치되고(Java/MeCab 시스템 의존성 없음), Python 3.13에서 0.25.1로 검증했다.
필수 의존성으로 만들지 않고 `ragang[ko]` 선택 설치로 두었다.

## 이번에 구현한 내용

1. **형태소 기반 어휘 지표 (v2)**: `TextAnalyzer`(`kiwi`/`regex`/`auto`/`whitespace`)와 한국어·영어
   불용어. Keyword Matching, Jaccard, Precision(token)에 적용했다. 분석기 식별자는 provenance에
   남아 서로 다른 분석기의 결과가 비교되지 않는다.
2. **Query Term Coverage**: 검색 결과 전체의 질의 내용어 재현율. 고유명사·숫자 같은 질의 조건이
   검색 결과에서 빠졌는지 정답 없이 확인한다.
3. **문맥 충분성·답변 회피 판정과 진단**: 두 판정을 조합해 `answered_with_insufficient_context`,
   `abstained_despite_sufficient_context`를 추론한다.
4. **비교 불확실성**. `ragang compare`는 질문별로 후보 점수가 높은 건수, 낮은 건수, 같은
   건수와 paired bootstrap 95% 구간을 표시한다. 점수의 증감이 개선인지 판단하려면 지표의 방향도 확인한다.

세부 계약은 [지표 문서의 2026-12 변경](../evaluation/metrics.md#2026-12-변경-형태소-기반-어휘-지표-선택적-생성-신호-비교-불확실성)을 따른다.

## 대시보드 설계 (RAG-APP-UI 후속 작업)

`ragang/web/`은 `RAG-APP-UI` 빌드 산출물이므로 이 브랜치에서는 화면을 직접 바꾸지 않았다.
화면은 WebSocket으로 받은 이력을 사용한다. 신뢰구간과 질문별 증감 건수는 현재 CLI와 JSON 보고서에서
확인한다. 같은 통계를 대시보드에 표시하려면 `compare_runs` 결과를 연결하거나 같은 집계 규칙을 구현해야 한다.

1. **비교 화면의 구간 차트**: 지표마다 한 행에 paired 평균 차이 점과 95% bootstrap 구간 막대를
   그린다. 지표마다 단위와 방향이 다르므로 공통 축을 쓰지 않고 행별 축과 단위를 표시한다.
   0 기준선을 그리고 `interval=null`이면 "표본 부족"으로 표시한다. 단일 종합 점수는 만들지 않는다.
2. **질문별 승패 막대**: `difference_counts`를 높음·같음·낮음 누적 막대로 보여주고, 각 구간을
   누르면 해당 질문 목록을 연다. 평균이 소수 질문의 큰 변화 때문에 움직였는지 바로 보인다.
3. **선택적 생성 2×2 표**: 문맥 충분(예/아니오) × 답변 회피(예/아니오) 칸에 질문 수를 표시한다.
   "불충분인데 답변" 칸을 위험으로, "충분인데 회피" 칸을 과잉 회피로 강조하고 판정자 모델과
   미평가 수를 함께 표시한다.
4. **분석기 배지와 경고**: 어휘 지표 카드에 `lexical_analyzer` 값(`kiwi`, `regex`, `whitespace`)을
   배지로 표시하고, 기준·비교 실행의 분석기가 다르면 delta 대신 "평가 조건 다름"을 보여준다.
5. **질의 내용어 커버리지 분포**: Query Term Coverage 히스토그램과 하위 질문 목록을 보여준다.
   단일 문서 최대 커버리지와 전체 커버리지의 차이가 크면 "근거가 여러 문서에 흩어짐"으로 안내한다.

## 후속 후보

- LLM 기반 하위 질의 coverage와 claim verifiability (Q-CARE 방식)
- logprob 제공 adapter 계약과 생성 모델 기준 문서 효용(GroGU 방식)
- 동일 판정을 반복한 judge 분산, 다중 judge 일치도
- 질문 군집을 고려한 bootstrap과 다중 비교 보정
