# RAGANG 2026-12 고도화: 조사, 결정, 대시보드 설계

2026-12-11에 아래 연구의 학회 초록과 저자 공개 자료를 대조했다. 연구팀이 보고한 수치와 RAGANG에서 검증한 결과는 따로 기록한다. [8월 현대화 결정](MODERNIZATION_2026.md)

## 기존 여섯 연구의 근거와 적용 범위

| 연구 | 저자가 평가한 내용 | RAGANG에서의 해석 | 출처 |
| --- | --- | --- | --- |
| Joren 등, *Sufficient Context: A New Lens on Retrieval Augmented Generation Systems* (ICLR 2025, arXiv:2411.06037) | 질문과 문맥만으로 확정적인 답을 도출할 수 있는지 판정한다. 충분한 문맥에서도 생성 모델이 오답을 내고, 불충분한 문맥에서도 답하는 사례가 있었다. | 충분성·답변 회피·답변 정확성을 구분한다. RAGANG의 판정 프롬프트 정확도는 이 논문으로 검증되지 않는다. | [논문](https://arxiv.org/abs/2411.06037) · [저자 자료](https://github.com/hljoren/sufficientcontext) |
| Setiawan, *Prompt-Based Abstention Fails Under Misleading Context: A Controlled Study of Small Frozen RAG Models* (IJCNLP-AACL, 2026년 11월) | GRAB-RAG는 두 영어 QA 자료에서 동일 질문의 지지·약화·누락·오도 문맥을 구성했다. 3.8B–8B 모델 세 종은 명시적 회피 프롬프트에서도 오도 조건의 41.6%에 답했고, 그 답 중 63%가 심은 오답 개체를 반복했다. | 근거가 아예 없는 사례와 틀린 근거가 그럴듯한 사례를 분리해 검수한다. 한국어 운영 트래픽의 실패율은 별도 측정한다. | [학회 논문](https://aclanthology.org/2026.aacl-long.153/) |
| Choi 등, *Towards Query-Agnostic RAG Evaluation via Query Coverage and Claim Verifiability* (COLM 2026, arXiv:2608.11238) | Q-CARE는 질문을 하위 질문으로, 답을 원자적 주장으로 분해한다. 저자들은 8개 데이터셋의 사람 주석 벤치마크에서 비교한 네 평가 방식보다 사람 판정과의 상관이 높았다고 보고했다. | 현재 Query Term Coverage는 질의 내용어의 겹침을 측정한다. Q-CARE의 하위 질문·주장 판정과 그 상관계수는 현재 지표에 승계되지 않는다. | [논문](https://arxiv.org/abs/2608.11238) · [저자 구현·800문항](https://github.com/DISL-Lab/Q-CaRE-COLM-26) |
| Hua 등, *Evaluating the Utility of Grounding Documents with Reference-Free LLM-based Metrics* (EMNLP, 2026년 10월, arXiv:2601.23129) | GroGU는 다운스트림 생성 모델의 토큰 분포 엔트로피로 문서 효용을 추정한다. | 어댑터가 필요한 분포를 제공하는지 확인한 후 검토한다. 선택된 한 토큰의 logprob만으로는 전체 분포 엔트로피를 재현할 수 없다. | [학회 논문](https://aclanthology.org/2026.emnlp-main.2443/) · [저자 구현](https://github.com/yilun-hua/GroGU) |
| Murugaraj 등, *RAGVUE: A Diagnostic View for Explainable and Automated Evaluation of Retrieval-Augmented Generation* (EACL 데모, 2026년 3월, arXiv:2601.04196) | 검색 품질, 관련성·완전성, 주장별 충실성, 판정기 보정을 나누고 각 판단의 설명을 기록한다. | 조사할 질문·근거·실패한 판정을 연결한다. 데모 논문이 특정 평가기의 운영 정확도나 제품 수요를 확정하지는 않는다. | [학회 논문](https://aclanthology.org/2026.eacl-demo.35/) |
| Chacón Sartori·García, *A Fixed-Budget, Cluster-Aware Standard for LLM-as-a-Judge Evaluation: A Multi-Hop RAG Stress Test* (arXiv:2605.27789, 2026년 5월) | 멀티홉 질문 400개에서 검색 후보·근거·생성 예산을 통제했다. 네 비교 모두 유의해 보인 이항검정과 달리 군집을 고려한 분석과 다중비교 보정에서는 한 비교만 유의했다. | 현재 CI는 개별 질문을 재표집한다. 같은 원문이나 대화에서 나온 여러 질문, 판정기 불일치, 다중검정까지 처리한 구간으로 읽을 수 없다. | [논문](https://arxiv.org/abs/2605.27789) · [저자 프로토콜·분석](https://github.com/camilochs/fixed-budget-llm-judge-rag) |

## 운영 RAG에서 먼저 검증할 세 가지

1. **정책 개정과 배포 회귀를 분리한다.** Morita 등은 실제 여신 정책 질의 시스템의 문서 버전 세 개를 비교했다. 단순 비교에서 검색 재현율이 최대 25.7포인트 하락했지만 정답이 유지된 항목의 쌍 비교에서는 변경 없는 시스템의 회귀 증거가 없었다. 서비스 담당자는 정책 버전과 시행일이 바뀐 질문을 구분한 뒤, 같은 정책이 적용되는 질문에서 배포 간 오류를 비교할 수 있다. [EMNLP Industry 2026](https://aclanthology.org/2026.emnlp-industry.40/)
2. **한국어 다회차에서 정당한 회피와 잘못된 거절을 나눠 검수한다.** Cho 등의 K-FinHallu는 실제 한국어 금융 문서로 대화를 구성하고 오류를 주입했다. 실험한 모든 판정 모델에서 정당한 회피가 가장 약한 축이었다. 자사 검수에서는 앞선 대화에 따라 답변 가능성이 달라지는 사례를 포함하고, 사람 판정과 모델 판정의 불일치율을 두 유형별로 기록한다. [Findings of EMNLP 2026](https://aclanthology.org/2026.findings-emnlp.2053/) · [공개 벤치마크](https://github.com/eunbyeol-cho/K-FinHallu)
3. **인용 원문이 실제 주장의 범위와 강도를 뒷받침하는지 확인한다.** Qian 등의 ForceBench는 같은 근거에 붙인 주장 두 개의 범위·시점·수치·표현 강도를 바꿨다. 198개 대조쌍에서 단어·개체 겹침 기법은 32.8–36.4%의 쌍을 기대한 순서로 평가하지 못했다. 도메인 검수자는 같은 근거에서 ‘일부’를 ‘전부’로, 금액이나 유효기간을 다른 값으로 바꾼 답을 넣어 판정기가 놓치는 위험을 측정할 수 있다. [Findings of EMNLP 2026](https://aclanthology.org/2026.findings-emnlp.1577/)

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

## 현재 대시보드에서 확인할 수 있는 내용

관측 요청 목록의 첫 표시는 선택한 업무 기준의 성공·실패다. 승인됐어도 필수 안내 기한이 틀리면 실패이며, 필요한 기록이 없으면 성공 여부 미확인이다. 모델이 답변을 보류했는지는 요청을 열어 확인할 수 있다. [판정 방식과 검증](../research/metric-library-audit.md)

패키지에 포함된 대시보드(`ragang/web/`)의 질문별 지표 상세에서 검색 문맥이 충분했는지, 답변을
보류했는지 각각 문장으로 읽을 수 있다. 예를 들어 답변 보류 지표의 0은 “답변을 시도했어요”로
표시한다. 판정자가 남긴 이유가 있으면 함께 보여주고, 이유가 빠진 이력에는 미기록으로 표시한다.
측정 실패와 미평가에는 각각 별도의 사유를 표시한다. 어휘 지표에는 단어가 겹쳐도 의미는 다를 수
있다는 안내가 붙는다.

## 후속 대시보드 설계

두 실행의 paired bootstrap 구간과 질문별 증감 건수는 현재 `ragang compare` 출력과 비교 JSON에서
확인한다. 아래는 대시보드에서 구현할 후속 설계다.

1. **비교 화면의 구간 차트**: 지표마다 한 행에 paired 평균 차이 점과 95% bootstrap 구간 막대를
   그린다. 지표마다 단위와 방향이 다르므로 공통 축을 쓰지 않고 행별 축과 단위를 표시한다.
   0 기준선을 그리고 구간이 없으면 `note`에서 표본 부족과 수치 범위 초과를 구분한다. 단일 종합 점수는 만들지 않는다.
2. **질문별 점수 증감 막대**. `difference_counts`를 높음·같음·낮음 누적 막대로 보여주고, 각 구간을
   누르면 해당 질문 목록을 연다. 평균이 소수 질문의 큰 변화 때문에 움직였는지 바로 보인다.
3. **선택적 생성 2×2 표**: 문맥 충분(예/아니오) × 답변 회피(예/아니오) 칸에 질문 수를 표시한다.
   "불충분인데 답변" 칸을 위험으로, "충분인데 회피" 칸을 과잉 회피로 강조하고 판정자 모델과
   미평가 수를 함께 표시한다.
4. **분석기 배지와 경고**: 어휘 지표 카드에 `lexical_analyzer` 값(`kiwi`, `regex`, `whitespace`)을
   배지로 표시하고, 기준·비교 실행의 분석기가 다르면 delta 대신 "평가 조건 다름"을 보여준다.
5. **질의 내용어 커버리지 분포**: Query Term Coverage 히스토그램과 하위 질문 목록을 보여준다.
   단일 문서 최대 커버리지와 전체 커버리지의 차이가 크면 "근거가 여러 문서에 흩어짐"으로 안내한다.

질문별 확인 항목, 순위 평가, 앞선 대화를 반영한 판정과 그룹 단위 오판 구간을 추가로 구현했다. 공개 회사 문서로 새 항목의 오판도 기록했다. [설정과 범위](../evaluation/research-metrics.md) · [실측 결과](../validation/RESEARCH_METRICS_KO.md)

## 후속 후보

- 한국어 업무별로 질문 분해 초안과 주장별 검증을 함께 보정할 사람 주석 확대
- logprob 제공 adapter 계약과 생성 모델 기준 문서 효용(GroGU 방식)
- 동일 판정을 반복한 judge 분산, 다중 judge 일치도
- 질문 군집을 고려한 bootstrap과 다중 비교 보정
