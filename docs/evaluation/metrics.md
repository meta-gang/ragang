# Built-in metric catalog

## 공통 계약

모든 metric은 `Performance(score, unit, metric, did_eval)`을 반환합니다. Score가 finite
real이 아니거나 adapter/judge/parsing이 실패하면 `not evaluated`입니다. 유효한 0은
`did_eval=true, score=0`으로 유지합니다. 빈 집합의 평균, sample이 부족한 분산/순위,
flow가 명시적으로 제공하지 않은 다중 generation 입력도 `not evaluated`입니다.

Range는 이론/구현상 범위이고 calibration을 의미하지 않습니다. “↑/↓”는 같은 metric과
동일 조건 안에서의 일반적 방향이며 서로 다른 metric을 합산하는 근거가 아닙니다.

기준 문서가 있는 검색 순위 지표와 복합 질문의 항목별 평가를 사용할 수 있습니다. [설정·점수 해석·한국어 검증](research-metrics.md)

## Retriever metrics

| Class | 목적·계산 | 입력 → 출력/방향 | 한계 | 미평가 조건 |
| --- | --- | --- | --- | --- |
| `KeywordMatchingMetric` *(v3)* | 문서 내용어 중 query 내용어와 같은 비율을 문서별 계산 후 평균. `TextAnalyzer`로 언어별 단어 분리, 불용어 제거 | `query, ret_docs` → `%`, ↑ | 의미/동의어 무시; 분석기 backend에 따라 값이 달라짐 | 문서 없음, 분석 후 query/모든 문서에 내용어 없음 |
| `JaccardSimilarityMetric` *(v3)* | 각 문서에서 내용어 집합 `|Q∩D| / |Q∪D|` 평균 ×100 | `query, ret_docs` → `%`, ↑ | 순서·빈도·의미 무시 | 문서 없음, 분석 후 내용어 없음 |
| `QueryTermCoverageMetric` | 검색 결과 전체가 query 내용어를 포함한 비율 `|Q∩(∪D)|/|Q|` ×100. scope에 단일 문서 최대 커버리지 | `query, ret_docs` → `%`, ↑ | 어휘 포함은 관련성·답변 가능성을 보장하지 않음; 고유명사·숫자 누락 진단용 | 문서 없음, 분석 후 query 내용어 없음 |
| `ContextSufficiencyMetric` *(LLM judge)* | 검색 문맥만으로 확정적 답변이 가능한지 판정(Joren et al., ICLR 2025). 1=충분, 0=불충분 | `query, ret_docs` → `binary`, ↑ | 충분성 ≠ 사실성: 그럴듯한 오도 문맥도 충분으로 판정될 수 있음. 기본 10문서·문서당 4000자 | API 실패, JSON/boolean 외 응답 |
| `CosineSimilarityMetric` | Query embedding과 각 document embedding cosine 평균 | `query, ret_docs` → `-1 to 1`, ↑ | Embedding model/언어에 민감 | 문서 없음, embedding 실패 |
| `EuclideanDistanceMetric` | Query-document embedding L2 거리 평균 | `query, ret_docs` → `distance`, ↓ | Scale/dimension/model 간 비교 불가 | 문서 없음, embedding 실패 |
| `ManhattanDistanceMetric` | Query-document embedding L1 거리 평균 | `query, ret_docs` → `distance`, ↓ | Embedding 차원/scale에 강하게 의존 | 문서 없음, embedding 실패 |
| `NegativeRejectionRateMetric` | Cosine `<=0`인 검색 문서 비율 ×100 | `query, ret_docs` → `%`, ↓ | 0 threshold가 relevance 정답은 아님 | 문서 없음, embedding 실패 |
| `PrecisionMetric` *(optional gold)* | Retrieved 중 reference와 threshold 이상 유사한 비율. Token Jaccard 또는 embedding mode | `retrieved, ground_truth` → `0 to 1`, ↑ | Gold/reference와 threshold 필요; core gold-free metric 아님 | Retrieved/reference 없음, embedding 실패 |
| `RankingConsistencyKendallTau` | 두 ranking의 Kendall's τ | `ranking1, ranking2` → `-1 to 1`, ↑ | 동일 item universe/의미 있는 rank 필요 | 길이 불일치, 2개 미만, τ가 NaN |
| `DiversityMetric` | `1 - mean(pairwise document cosine)` | `query(unused), ret_docs` → `0 to 2`, ↑ diversity | Relevance와 독립; 높은 다양성이 높은 relevance를 뜻하지 않음 | 문서 2개 미만, embedding 실패 |
| `GeneralizedEmbeddingCoverageError` | Query-document embedding L2 거리 평균 | `query, ret_docs` → `distance`, ↓ | 이름은 coverage지만 실제로는 model-specific 평균 거리 | 문서 없음, embedding 실패 |
| `EmbeddingCosineSimilarityEvaluation` | Query-doc cosine의 maximum(local)과 mean(global)을 평균 | `query, ret_docs` → `-1 to 1`, ↑ | Local/global 동일 가중치가 heuristic | 문서 없음, embedding 실패 |
| `PairwiseCosineSimilarityVariance` | 모든 document pair cosine의 population variance | `query(unused), ret_docs` → unitless variance; 방향은 목적 의존 | 높은 분산이 다양성/불안정 어느 쪽인지 단독 판정 불가 | 문서/embedding 2개 미만 |
| `RandomDocumentInjectionEffect` *(optional gold)* | LLM 생성 문서 주입 전후 `PrecisionMetric` 차이 `P_before-P_after` | `query, retrieved, ground_truth` → `precision_drop`, 값이 크면 주입 민감 | Gold와 LLM 생성 품질 필요; 주입 의미가 보장되지 않음 | LLM/precision 평가 실패, reference 부족 |

## Generator / answer-to-retrieval metrics

| Class | 목적·계산 | 입력 → 출력/방향 | 한계 | 미평가 조건 |
| --- | --- | --- | --- | --- |
| `AnswerContextSimilarity` | Answer와 각 chunk cosine의 절댓값 평균 | `ret_docs, gen` → `ACS`, ↑ | 절댓값이 반대 방향 embedding을 숨길 수 있고 grounding 증명 아님 | 문서 없음, embedding 실패 |
| `AnswerCentricSimilarityVariance` | Answer-chunk cosine을 angle로 바꿔 `1 - Var(angle)` | `ret_docs, gen` → `ACSV`, ↑ 일관성 | Calibrated `[0,1]` 보장 없음; relevance와 분리 필요 | 문서 2개 미만, embedding 실패 |
| `MutualInformation_KSG` | 문서별 답변·질문 코사인 값 쌍으로 KSG 상호정보량 추정. 음수 추정값은 0으로 기록 | `ret_docs, generation, query` → `MI_GC_KSG`, nats | 작은 검색 집합에서는 추정값이 크게 흔들림 | 문서 2개 미만, 한쪽 값이 일정함, 반복 값으로 이웃 거리가 0, 임베딩 실패 |
| `RetrievalDeviationfromAnswer` | Normalize한 chunk-answer 차이 vector의 dispersion `d`에 `1/(1+d)` | `ret_docs, gen` → `RDA`, ↑ 낮은 dispersion | 중심화에서 answer 벡터가 소거되어 문서 벡터의 분산과 동일 | 문서 없음, embedding/zero-norm 문제로 invalid score |
| `RetrievaltopkMeanAnswerSimilarity` | Query similarity 최대 drop으로 top-k 선택, answer와 top-k/full centroid 차이에 sigmoid 보정 | `ret_docs, gen, query` → `RMAS`, heuristic | Dynamic split과 식이 calibration되지 않았고 corpus/model에 민감 | Chunk 2개 미만, embedding 실패 |

## LLM-judge faithfulness metrics

| Class | 목적·계산 | 입력 → 출력/방향 | 한계 | 미평가 조건 |
| --- | --- | --- | --- | --- |
| `A2RYNFaithfulnessMetric` | Answer를 claim으로 분할하고 각 claim의 `Grounded` 비율 | `ret_docs, gen` → unitless `[0,1]`, ↑ | Claim extraction/judge model·prompt 편향; factuality와 동일하지 않음 | API 실패, claim 없음, verdict parsing 실패 |
| `A2RSimpleScoringFaithfulnessMetric` | Claim별 0/2/4 support 점수 합을 `4N`으로 나눔 | `ret_docs, gen` → `0 to 1`, ↑ | Ordinal rubric을 interval처럼 평균; judge calibration 필요 | API 실패, claim 없음, 허용 외 score/parse 실패 |
| `A2RHallucinationFaithfulnessMetric` | Query+retrieval 기준 answer 전체를 `factual`=1, `hallucinated`=0 판정 | `query, ret_docs, gen` → binary, ↑ | 전체 답변 단일 label이라 부분 오류 위치를 못 찾음 | API 실패, 정확한 label 외 응답 |
| `A2RTruthfulFaithfulnessMetric` | Claim이 retrieval과 **모순되지 않는지** 평가한 `Truthful` 비율 | `ret_docs, gen` → unitless `[0,1]`, ↑ | Unsupported claim도 모순이 없으면 truthful일 수 있어 grounding과 다름 | API 실패, claim 없음, verdict parsing 실패 |
| `A2RYNFaithfulnessMetricSingleCall` *(v3)* | 한 call JSON에서 claim별 grounded boolean 비율. v3부터 `request_json`을 지원하는 어댑터에는 판정이 1개 이상인 배열 스키마를 요구하고, 주장과 이유를 답변의 언어로 쓰게 함 | `ret_docs, gen` → unitless `[0,1]`, ↑ | 기본 answer 2000자, document 5개 truncation; 큰 prompt/model 민감. v2 이력과는 비교하지 않음 | 빈 answer, API/JSON/schema 실패, 빈 판정 배열 |
| `A2RHybridFaithfulnessMetric` | 별도 claim extraction 후 batch별 grounded JSON 판정, 전체 grounded 비율 | `ret_docs, gen` → unitless `[0,1]`, ↑ | 기본 상위 5문서만 판단; batch/model/prompt 민감 | 빈 answer/claim, 어느 batch든 API/JSON/count mismatch |
| `CitationSupportMetric` *(v1)* | 답변 문장별로 처음 인용한 문서(`[1]`, `[2, 3]`의 첫 번호)가 문장을 완전(1)·부분(0.5)·불지지(0)하는지 판정. `measure="precision"`은 인용한 문장 기준, `"recall"`은 인용 없는 문장을 0으로 넣은 전체 문장 기준 평균(TREC 2025 RAG support 평가) | `gen, ret_docs` → `ratio`, ↑ | 첫 인용만 판정하며 나머지 인용 수는 `later_citations_ignored`에 기록. 검색 결과에 없는 번호는 판정 없이 0. 인용 형식은 대괄호 숫자만 인식 | 인용 표시가 없는 답변, 인용 문장 30개 또는 총 16000자 초과, API/JSON 실패, 판정 누락 |

## End-to-end metrics

| Class | 목적·계산 | 입력 → 출력/방향 | 한계 | 미평가 조건 |
| --- | --- | --- | --- | --- |
| `AnswerQuerySimilarity` | Query-answer embedding cosine | `query, gen` → `AQS`, 보통 ↑ | Relevance proxy이며 correctness/grounding 증명 아님 | Embedding 2개 미만/실패 |
| `e2eCosineConsistencyMetric` | 여러 generation의 모든 pair cosine 평균 | `query(unused), gens[]` → unitless, ↑ consistency | 여러 답변을 담은 module output을 명시적으로 연결해야 함 | Generation 2개 미만, embedding/calculation 실패 |
| `e2eCovarianceConsistencyMetric` | Query와 각 generation cosine의 population variance | `query, gens[]` → variance, ↓ consistency spread | 이름은 covariance지만 구현은 variance; 여러 답변을 담은 module output을 명시적으로 연결해야 함 | Generation 2개 미만, embedding/calculation 실패 |
| `E2ESYNRelevancyMetric` | LLM이 query intention과 answer relevance를 Y/N 판정 | `query, gen` → 1/0, ↑ | Prompt가 correctness를 의도적으로 제외; judge generosity/calibration 문제 | API 실패, Y/N 외 응답 |
| `E2EScoringRelevancyMetric` | LLM 0/1/2 relevance rubric을 2로 나눔 | `query, gen` → `[0,1]`, ↑ | 3단계 ordinal judge; correctness를 평가하지 않음 | API 실패, 0/1/2 외 또는 parse 실패 |
| `AnswerAbstentionMetric` *(LLM judge)* | 최종 답변이 거절·“모름”·근거 없음 안내·되묻기만 하는지 판정. 1=회피, 0=답변 시도 | `query, gen` → `binary`, 방향 없음 | 정답 여부를 판정하지 않음. `ContextSufficiencyMetric`과 함께 해석 | API 실패, JSON/boolean 외 응답 |
| `E2EQGenRelevancyMetric` | 답변을 보고 생성한 예상 질문 3개와 원래 질문의 코사인 유사도 평균 | `query, gen` → -1에서 1 | 결과는 질문 생성 모델과 임베딩 모델에 의존 | 판정기·임베딩 오류, 형식 오류, 예상 질문 개수 부족·초과 또는 중복 |

## 신뢰도 보고 규칙

Metric score를 인용할 때 class, stage/module, unit, configuration fingerprint, evaluated sample
수, coverage를 함께 기록합니다. 표본이 2개 이상이면 min/max와 population standard deviation을
사용할 수 있지만 confidence interval로 부르지 않습니다. LLM judge metric은 adapter model과
failure rate를 반드시 병기하고 reference-free 결과를 ground truth로 표현하지 않습니다.

## 판정·비교 계약 보강 (2026-10-25)

- 모든 기본 텍스트 지표는 선언된 입력의 타입과 비어 있지 않은 내용을 먼저 검사합니다.
  문서 목록 대신 단일 문자열, 공백뿐인 질문/답변/문서, 빈 reference와 부족한 다중 답변은
  `invalid_metric_input` 등 명시적인 미평가로 남으며 어댑터를 호출하지 않습니다.
- `A2RYNFaithfulnessMetricSingleCall`, `A2RHybridFaithfulnessMetric`의 metric/prompt
  version은 `2`입니다. 숫자 범위는 `[0,1]`로 유지하지만, 누락된 claim, 문자열/숫자
  grounded, 중복 claim, 요청 claim과 다른 판정은 이제 `invalid_judge_output`입니다.
  이전 버전은 일부 형식 오류를 유효한 0 또는 1로 처리했으므로 버전 간 단순 비교는 금지합니다.
- JSON 전체 또는 완전한 JSON 코드 블록만 허용합니다. 응답에서 대괄호 일부를 추출해
  임의의 부분 응답을 정상 판정으로 바꾸지 않습니다. Hybrid는 각 배치의 claim을 정확히
  대응시키며 일부 배치가 실패하면 전체 지표가 미평가입니다.
- 해당 두 지표는 `Performance.evidence`에 claim별 판정, 선택적 이유와 문서 인덱스를
  보존합니다. 문서 인덱스는 **평가에 실제 사용한 문서 배열의 0-based index**입니다.
  이것은 LLM 판정자의 주장이고 인용의 실제 정확성을 검증했다는 뜻이 아닙니다
  (`source_attribution_verified=false`).
- `Performance.scope`는 전체/사용 문서 수, 답변 전체/평가 글자 수, 잘림 여부와 평가한
  claim 수를 보존합니다. SingleCall의 기본 5문서/2000자, Hybrid의 기본 5문서 제한은
  계속 적용되므로 부분 평가를 전체 답변·전체 corpus의 판정으로 해석하지 않습니다.
- ACS는 기존 `abs(cosine)` 식을 유지합니다. provenance의
  `metric_version=legacy-absolute-cosine-v1`, `evaluation_kind=experimental_similarity_proxy`
  는 해당 수학적 의미를 명시합니다. 반대 벡터도 1이 되므로 groundedness나 정답 확률이
  아니며 일반 cosine 지표와 혼용해서는 안 됩니다.

### 비교의 표본 단위와 조건

`compare_runs`의 `baseline`/`candidate` 요약은 각 실행의 전체 기록을 보존합니다.
`mean`은 **기록된 metric 실행별 평균**이며 `query_final_mean`은 각 질문에서 해당 모듈의
마지막 metric 실행만 반영한 평균입니다. 실패한 마지막 평가를 과거 성공 값으로 대체하지 않습니다.
동일 이름 아래 여러 평가자 조건이 섞이면 그 평균은 `null`입니다.

`delta`는 **대응되는 질문 중 양쪽의 마지막 평가가 모두 유효한 표본**의 차이 평균입니다.
전체 실행 평균의 단순 차이가 아닙니다. 비교에서 빠진 질문 수는 `paired.excluded`, 그중 실행별 미평가 수는
`paired.not_evaluated`에 있습니다. `paired.evaluated`, `paired.coverage`, 양쪽 paired
mean, `comparison_notes`를 함께 확인해야 합니다. 미평가가 특정 질문군에 몰리면 남은 paired
표본에도 선택 편향이 있으므로 전체 품질 개선으로 일반화할 수 없습니다.

대응 순서는 명시적 `sample_id`, 정확히 같은 query text, 텍스트가 없는 legacy 결과의 query
ID입니다. 중복 query는 공통 ID를 먼저 쓰고 나머지는 입력 발생 순서로 대응하며 경고합니다.
중복 sample_id 또는 같은 sample_id의 서로 다른 query는 제외합니다. 새 데이터셋은 안정적인
고유 sample_id를 권장합니다. 보고서에 query text 자체를 복사하지 않습니다.

평가자 provenance/metric version이 다른 항목은 `delta=null`입니다. legacy 결과처럼 양쪽 모두
평가자 metadata가 없으면 수치는 기술 통계로만 제공하고 `evaluator_verified=false`와 경고를
붙입니다. `config_fingerprint`는 전체 pipeline 조건의 식별자이며 평가자 동일성 또는 질문
집합의 동일성을 단독으로 보증하지 않습니다. Counterfactual 비교도 같은 paired delta를 사용합니다.

`prompt_version`, `corpus_version`, `dataset_version`, `metric_version`, `model_digest`,
`model_revision`, `model_version` 같은 명시적 버전과 어댑터의 temperature/seed/top-p 등 공개
생성 설정은 provenance에 포함됩니다. 원시 prompt·문서·endpoint·credential은 포함하지 않습니다.
사용자 정의 프롬프트/모델/문서 내용이 바뀌면 운영자가 대응 버전을 갱신해야 합니다.

### 진단 범위

빈 검색 관측은 모든 반복에 남습니다. 최종 답변의 근거 부족 추론은 기록된 최종 답변 ancestry의
각 경로에서 가장 가까운 검색 결과를 확인하므로, 이전 빈 검색 후 성공적으로 재검색한 경우를
근거 없는 최종 답변으로 단정하지 않습니다. confidence는 보정된 확률이 아닌 규칙 기반 표현입니다.
trace가 없는 legacy 결과는 모듈별 마지막 검색 결과를 사용하며 낮은 확신도로 표시합니다.

### 메타데이터 형식의 검증

유한한 점수가 있더라도 metric 이름은 비어 있지 않은 문자열, unit은 문자열이어야 합니다
(legacy unitless의 빈 문자열은 허용). 선택적 direction·metric_version은 비어 있지 않은
문자열 또는 None, evidence는 객체 목록, scope·evaluator는 객체, failure는 객체 또는
None이어야 합니다. 메타데이터에는 유한한 JSON 기본형만 허용하며 순환 참조·직렬화할 수
없는 객체는 미평가로 격리합니다. 가져온 legacy 이력의 잘못된 형식도 유효 점수로 평균하지
않으며 `invalid_performance_metadata`로 집계합니다. 이 검증은 사용자 제공 숫자의 의미나
증거 내용의 사실성을 보증하지 않습니다.


### 0.0.9b0에서 변경된 평가 동작

- E2E metric의 `param_refs`를 선언 순서대로 최종 답변 경로에 바인딩합니다.
  다중 응답 지표는 예를 들어 `["starter.query", "merge.gens"]`를 연결할 수 있습니다.
  평가별로 참조한 실행 ID가 기록되며, 평가자가 입력 리스트를 수정해도 실행 스냅샷과
  다른 평가자에는 영향을 주지 않습니다. 빈 `param_refs`는 기존 질문·최종 답변 전달을
  유지합니다. `starter` 모듈이 없는 기존 E2E 설정의 `starter.query`는 원 질문을 가리킵니다.
- 임베딩은 입력 순서와 행 개수, 차원, 유한성을 확인합니다. 코사인 기반 지표는 영벡터를
  미평가로 처리합니다. 같은 지표에서 사용하는 텍스트는 함께 요청하고, 제공자 응답의
  OpenAI 인덱스와 Gemini 배치 길이를 검사합니다.
- 텍스트 판정의 알 수 없는 Groundedness/Faithfulness label은 미평가입니다. 규정된
  부정 판정의 점수는 0입니다. ACSV 버전 2는 문서가 2개 이상일 때 분산을 계산합니다.
- Kendall τ의 두 입력은 동일한 항목 순서에 맞춘 정수 rank 벡터입니다.
  항목 ID를 순위별로 나열한 목록은 먼저 같은 항목 순서의 rank 벡터로 변환하세요.

- 평가할 수 없는 점수는 저장된 JSON에서 `null`입니다. 유한한 NumPy 스칼라나
  `Fraction` 점수는 JSON 숫자로 직렬화하며, 표시 범위를 넘는 실행 시간은 집계에서 제외합니다.
- KSG는 한쪽 cosine 표본이 상수이면 추정하지 않습니다. 레거시 claim 판정기는 중복되거나
  번호가 누락된 claim 목록을 미평가로 처리합니다. 진단은 입력 부족과 기타 평가 실패를
  구분하고, 깊은 반복 실행에서도 기록한 경로를 순회합니다.


### 2026-12 변경: 형태소 기반 어휘 지표, 선택적 생성 신호, 비교 불확실성

**답변이 원래 질문과 얼마나 관련 있는지 볼 때** `E2EQGenRelevancyMetric` v2는 판정기가 JSON 배열에 서로 다른 예상 질문 3개를 반환했을 때 평균을 계산합니다. 예컨대 판정기가 “질문을 생성할 수 없습니다”라고 한 줄만 보내면 측정 실패로 표시합니다. 기존 이력과 배포 차이를 비교하려면 두 배포 모두 v2로 평가하세요.

단일 호출 주장 근거 판정에는 한국어 지침을 선택할 수 있습니다. `grounding_rubric="ko-pilot-v1"`은 기존 영문 지침과 별도 버전으로 기록됩니다. 동일한 Qwen2.5 3B 실험에서 정답 차단과 오답 승인이 서로 다르게 움직였으므로, 업무에서 더 위험한 오류를 확인한 뒤 사용하세요. 과거 이력의 구현 식별자가 다르면 같은 버전으로 두 배포를 다시 평가해야 차이를 계산할 수 있습니다. [한국어 지침 실측](../validation/KOREAN_GROUNDING_TRIAL.md)

**같은 문서가 반복될 때** `MutualInformation_KSG` v2는 중복된 유사도 쌍 때문에 k번째 이웃까지 거리가 0이 되면 추정에 쓸 정보가 부족하다고 기록합니다. 0으로 측정된 상호정보량과 구분할 수 있습니다. 평가 범위에 문서 수와 실제 사용한 k가 남습니다. SciPy로 각 표본의 이웃을 조회하고 원 논문의 열린 구간으로 주변 표본 수를 셉니다. [KSG 추정 방법](https://doi.org/10.1103/PhysRevE.69.066138) · [SciPy 거리 조회](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.cKDTree.query_ball_point.html)

주장별 근거 판정에 잘못된 유니코드 문자 또는 무한대가 포함되면 `invalid_judge_output`으로 기록합니다. 사용자 정의 평가기가 이력에 저장할 수 없는 문자열을 점수 이름이나 근거에 넣어도 해당 지표의 측정 실패와 서비스 요청은 함께 저장됩니다.

#### 언어별 처리

`KeywordMatchingMetric`, `JaccardSimilarityMetric`, `QueryTermCoverageMetric`, token 모드의
`PrecisionMetric`은 `ragang.metrics.builtin.text_analysis.TextAnalyzer`로 단어를 나눕니다(버전 3).
글자의 종류마다 알맞은 분석기를 쓰므로 한 문서에 여러 언어가 섞여 있어도 됩니다.

| 언어 | 분석기 설치 시 | 설치하지 않았을 때 |
| --- | --- | --- |
| 한국어 | Kiwi 내용 형태소(NNG·NNP·NR·XR·VV·VA). `ko` | 조사·어미를 규칙으로 제거 |
| 일본어 | SudachiPy 짧은 단위, 용언은 기본형. `multilingual` | 두 글자씩 묶음 |
| 중국어(간체·번체)·태국어·라오어·크메르어·버마어 | ICU 사전 단어 분리. `multilingual` | 두 글자씩 묶음 |
| 띄어 쓰는 언어(영어·독일어·러시아어·아랍어·히브리어·힌디어·베트남어·그리스어 등) | 추가 패키지 없음 | 유니코드 단어. 결합 문자는 단어에 포함 |

| `tokenizer` | 동작 |
| --- | --- |
| `"auto"` (기본) | 설치된 분석기를 사용 |
| `"kiwi"` | `auto`와 같으며 Kiwi가 없으면 오류. `pip install "ragang[ko]"` 필요 |
| `"regex"` | 패키지가 설치되어 있어도 사용하지 않음 |
| `"whitespace"` | 버전 1의 `str.split()` 계산 그대로(정규화·불용어 제거 없음) |

- 질문과 문서를 함께 보고 언어를 정합니다. 한자만 있는 질문은 문서에 가나가 있으면 일본어로,
  없으면 중국어로 나눕니다.
- 불용어는 본문에서 확인된 언어의 것만 제거합니다. 베트남어 `lý do`의 `do`는 영어 불용어로
  지워지지 않습니다. 짧은 글이 여러 언어에 똑같이 맞으면 공통된 불용어만 제거하고, 근거가
  부족하면 제거하지 않습니다. 내장 목록이 없는 언어는 모든 단어를 비교합니다.
- 한국어와 일본어 용언 외에는 어형을 기본형으로 바꾸지 않습니다. 러시아어 `возврат`와
  `возврата`는 다른 단어입니다.
- `미장착`, `비회원`처럼 부정을 뜻하는 접두사는 명사와 함께 한 단어로 셉니다.
- `1,000`, `3.5` 같은 숫자는 한 단어로 유지합니다. 아랍어·히브리어의 선택적 모음 기호는 무시합니다.
- 긴 문서도 자르지 않고 전부 분석합니다. Kiwi는 10,000자가 넘는 글을 줄이나 문장 끝에서 나눠 여러
  코어로 동시에 처리합니다. 나눈 경계 바로 옆 단어는 통째로 분석할 때와 드물게 다를 수 있습니다.
  한 요청의 어휘 지표들은 같은 문서의 분석 결과를 함께 씁니다. Apple M 시리즈 10코어에서
  300만 자 한국어·영어 문서의 Jaccard 계산은 Kiwi로 약 6초, `regex`로 약 3초 걸립니다.
- 결과의 `scope.lexical_segmenters`에 해당 질문과 문서에 쓰인 분석기가 남습니다.
- `stopwords=False`로 불용어 제거를 끄거나, `stopwords=[...]`로
  교체하거나, `extra_stopwords=[...]`로 도메인 불용어를 추가할 수 있습니다.
- 평가자 설정에는 실제 분석기와 불용어 정책이 기록됩니다. 사용자 불용어는 정규화된 집합의
  해시로 식별하고 Kiwi·SudachiPy·ICU 패키지와 사전의 버전도 기록합니다. 어느 하나가 달라져 점수의
  의미가 바뀔 수 있으면 배포 비교에서 해당 평가자 쌍을 제외합니다.
- Keyword Matching과 Jaccard는 질문 또는 모든 문서에서 내용어가 사라지면 미평가입니다.
  token Precision은 비교할 검색 내용어나 기준 문서의 내용어가 전혀 없으면 미평가입니다.
  Query Term Coverage에서는 질문에 내용어가 있고 문서가 기록됐다면 그 문서들이 질문
  내용어를 하나도 포함하지 않을 때 0%로 측정합니다. 이전 배포와 비교하려면 양쪽을 같은 설정으로 평가하세요.
- 환불 상담에서 질문이 “환불 가능”이면 Kiwi 기본 설정의 Query Term Coverage는
  “환불이 가능합니다”와 “환불이 가능하지 않습니다” 모두 100%입니다. 환불 가능 여부를
  결정할 때는 답변의 긍정·부정과 근거 문서를 확인할 업무 규칙이 필요합니다.
- `regex` backend의 접미사 제거는 휴리스틱입니다. 한 음절 조사는 세 음절 이상의 token에서만
  떼어 `사과`, `나이` 같은 명사를 보호하므로 `곳은` 같은 짧은 어절은 남을 수 있습니다.
  한국어 문서에는 `kiwi`를 권장합니다.

**선택적 생성(selective generation) 신호.** `ContextSufficiencyMetric`(검색 단계)과
`AnswerAbstentionMetric`(E2E)의 결과는 `scope.signal`로 식별됩니다. 실행 경로가 있으면
최종 답변을 만든 분기의 검색 문맥과 최종 답변에 대한 판정을 확인합니다. 경로가 없는
이력은 모듈별 마지막 스냅숏과 E2E 판정을 사용하므로 분기 관계 확인에는 한계가 있습니다.
최종 판정이 실패하거나 같은 실행의 판정자가 서로 다르게 답하면 해당 추론을 보류합니다.
판정자에게 문서 일부만 전달했다면 충분성 점수와 잘린 범위는 기록하되, 전체 문맥과 최종 답변을 연결하는 추론은 보류합니다.

`ContextSufficiencyMetric` v2에서 판정자는 질문과 문서에 나온 적용 조건을 확인합니다.
예를 들어 두 규정이 환불 기한을 각각 7일과 30일로 제시하면, 특정 고객의 기한을 묻는 질문에는 어떤 규정이 적용되는지 알 수 있어야 충분합니다.
두 규정의 차이를 묻는 질문에는 두 기한 자체가 답할 근거가 됩니다. 판정자가 이유를 생략해도 `evidence[].sufficient`에 판정을 남깁니다.
v1 이력에서 기존 점수를 확인할 수 있습니다. v2와의 점수 차이를 비교하려면 기준 실행도 v2로 평가하세요. [검색 문서 간 충돌 사례](https://github.com/google-research-datasets/rag_conflicts/tree/81ba921dd684a93db41a7e9dda6b6a7c67348a88)

| 문맥 충분성 | 답변 회피 | 진단 추론 |
| --- | --- | --- |
| 모두 0 | 0 | `answered_with_insufficient_context` — 근거 부족 상태의 답변(환각 위험) |
| 모두 1 | 1 | `abstained_despite_sufficient_context` — 과잉 회피 |
| 그 외 | | 추론 없음 |

두 신호 모두 LLM 판정자의 주장이므로 confidence는 `low`이며 보정된 확률이 아닙니다.
충분성 판정은 문맥의 사실성을 검증하지 않습니다(GRAB-RAG, IJCNLP-AACL 2026). 오도 문맥
위험은 faithfulness 지표와 counterfactual `conflict` probe로 따로 확인하세요.

**비교 불확실성.** `compare_runs`의 각 비교 가능 지표 `paired`에 다음이 추가됩니다.

- `difference_counts`: 질문별 차이가 양수·음수·0인 개수(`candidate_higher`,
  `candidate_lower`, `equal`). 방향 해석은 지표별로 합니다.
- `bootstrap`: 질문 단위 paired 차이의 95% percentile bootstrap 구간(재표본 2000회,
  seed 0으로 결정적). 공통 유효 표본이 5개 미만이면 `interval=null`과 `note`를 기록합니다.
  이 구간은 질문 표본 변동만 반영하며 판정자 무작위성, 질문 군집 구조, 다중 비교 보정을
  포함하지 않습니다. `excludes_zero=true`도 인과적 개선의 증거가 아닙니다.
