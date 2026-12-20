# 검색이 놓친 내용과 답변이 빠뜨린 내용 찾기

“환불 기한과 반품 비용을 알려 주세요”라는 질문에서 검색 문서에 두 정보가 있고 답변은 기한만 안내했다면, 검색 자료가 뒷받침하는 항목은 2/2이고 답변이 다룬 항목은 1/2입니다. 기한을 틀리게 안내해도 답변에서 기한을 다룬 것으로 셉니다. 실제 안내가 맞는지는 원문, 주장별 근거 판정, 업무 기준에서 확인하세요.

## 운영 중인 RAG에 연결하기

요청을 기록할 때 같은 질문에 재사용할 `sample_id`와 순서가 보존된 검색 문서를 넘깁니다. 정답 문서 ID나 질문별 확인 항목이 있는 팀이 필요한 지표만 선택할 수 있습니다. GitHub에서 받은 이 버전의 저장소에서 `python -m pip install -e '.[ir]'`를 실행하면 검색 순위 계산을 사용할 수 있습니다. [요청 기록과 실시간 수집](external-requests.md)

```python
from ragang.observations import append_observation

append_observation(
    "requests.jsonl", request_id="visit-42", release="december",
    sample_id="refund", query="환불 기한과 반품 비용은 어떻게 되나요?",
    answer="구매 후 7일 이내에 신청하세요.",
    documents=[
        {"source_id": "period", "text": "구매 후 7일 이내에 환불을 신청할 수 있습니다."},
        {"source_id": "cost", "text": "단순 변심에 따른 반품 배송비는 구매자가 부담합니다."},
    ],
)
```

다음 내용을 `metrics.py`에 저장합니다. 예제의 기한과 비용은 가상 정책입니다. `LoopbackJudge`에는 사용하는 로컬 판정 서버의 주소와 모델명을 넣습니다. 기존 RAGANG의 `request(prompt, query)` 어댑터도 연결할 수 있습니다.

```python
from ragang.calibration import LoopbackJudge
from ragang.metrics.builtin.e2e.coverage import SubquestionCoverageMetric
from ragang.metrics.builtin.retriever.ranking import RankedRetrievalMetric

def metrics():
    judge = LoopbackJudge("http://127.0.0.1:8080/v1", "my-local-model")
    items = {"refund": ["환불을 언제까지 신청할 수 있나요?", "단순 변심 반품 비용은 누가 부담하나요?"]}
    grades = {"refund": {"period": 1, "cost": 1}}
    return [
        RankedRetrievalMetric(["observed.sample_id", "observed.documents"],
                              qrels=grades, measure="Recall", k=2),
        SubquestionCoverageMetric(["observed.sample_id", "observed.ret_docs"],
                                  checklists=items, target="documents", llm_adapter=judge),
        SubquestionCoverageMetric(["observed.sample_id", "observed.gen"],
                                  checklists=items, target="answer", llm_adapter=judge),
    ]
```

```bash
ragang observe -F support --input requests.jsonl --metrics metrics.py --follow
# 다른 터미널에서 대시보드 열기
ragang show -F support --history-only
```

**검색 순위.** `Recall@k`는 관련 문서 가운데 상위 k개에서 찾은 비율입니다. `RR@k`는 첫 관련 문서가 1위면 1, 2위면 0.5, 상위 k개에 없으면 0입니다. `nDCG@k`는 관련 등급이 높은 문서를 앞에 놓은 순서에 점수를 주며 최선의 순서가 1입니다. 등급은 0 이상의 정수로 적고, 1부터 관련 문서로 셉니다. nDCG는 trec_eval의 선형 이득을 씁니다. 관련성을 표시하지 않은 ID는 계산에서 0으로 처리하며 그 개수를 함께 보여줍니다. 기준 문서와 검색 결과가 같은 단위의 고유 ID를 써야 합니다. [ir_measures](https://ir-measur.es/en/latest/measures.html)

**질문의 각 항목.** 검색 자료와 최종 답변을 각각 별도로 판정합니다. 판정 모델은 번호가 붙은 원문 중에서 항목에 해당하는 문장을 선택합니다. 화면에서 그 문장을 읽고 판단을 확인할 수 있습니다. `suggest_subquestions(query, judge)`로 확인 항목 초안을 만들 수 있습니다. 모델이 같은 뜻을 반복하거나 요청 조건을 빠뜨릴 수 있으므로 사람이 확인한 목록을 고정해 배포 간에 재사용하세요. 확인 항목이나 정답 문서 집합이 바뀌면 평가 설정도 바뀌며 수치 비교에서 제외합니다. Q-CaRE의 질문 분해 아이디어를 이용했고, 주장별 근거는 RAGANG의 기존 충실성 지표로 따로 확인합니다. [Q-CaRE 저자 구현](https://github.com/DISL-Lab/Q-CaRE-COLM-26)

| 입력 또는 판정 | 표시되는 결과 |
| --- | --- |
| 관련 문서가 등록된 질문에서 검색 결과가 실제로 0건 | 검색 순위 0점 |
| 검색 결과 미기록, 기준 문서 미등록, 상위 결과의 ID 누락 | 검색 순위 미평가 |
| 상위 결과에 같은 ID가 반복됨 | 중복 ID 오류와 사유 |
| 확인 항목이 있고 실제 검색 결과가 0건 | 검색 자료가 뒷받침하는 항목 0개 |
| 답변 미기록, 확인 항목 미등록, 판정할 입력이 범위를 넘음 | 항목 평가 미평가 |
| 판정 모델 호출 실패, 항목 누락, 존재하지 않는 근거 번호 | 측정 실패와 사유 |

항목 평가는 질문당 최대 8개 항목, 입력당 자료 최대 10개, 총 12,000자, 인용 후보 96개까지 지원합니다. 인용 가능한 번호는 전부 원문을 가리킵니다. 그 문장이 정말 해당 항목을 뒷받침하는지는 판정 모델이 판단하므로 오류가 생길 수 있습니다.

## 답변의 인용이 문장을 뒷받침하는지

답변이 `구매 후 7일 이내에 신청하세요 [1].`처럼 검색 문서 번호를 인용한다면 `CitationSupportMetric`으로 인용을 확인합니다. 번호는 기록한 검색 문서 순서의 1부터 셉니다.

```python
from ragang.metrics.builtin.generator.citation import CitationSupportMetric

CitationSupportMetric(["observed.gen", "observed.ret_docs"], measure="precision", llm_adapter=judge)
CitationSupportMetric(["observed.gen", "observed.ret_docs"], measure="recall", llm_adapter=judge)
```

판정 모델은 문장마다 처음 인용한 문서만 읽고 완전히 뒷받침(1), 일부만 뒷받침(0.5), 뒷받침하지 않음(0)을 고릅니다. 정밀도는 인용이 달린 문장의 평균이고, 재현율은 인용이 없는 문장을 0으로 넣은 전체 문장의 평균입니다. TREC 2025 RAG 트랙의 support 평가와 같은 방식입니다. 검색 결과에 없는 번호를 인용하면 판정 없이 0으로 셉니다. 인용 표시가 하나도 없는 답변은 미평가로 남기므로, 인용을 달도록 만든 파이프라인에서만 쓰세요. 화면에서는 문장별 판정과 인용 번호를 함께 볼 수 있습니다. [TREC 2025 RAG Track](https://trec.nist.gov/pubs/trec34/papers/Overview_rag.pdf)

## 앞선 대화가 있는 질문

`append_observation(..., conversation=[{"role": "user", "content": "개봉한 상품이에요."}])`처럼 현재 질문 이전의 사용자·모델 발화만 시간순으로 넘깁니다. 대시보드에서 요청을 열면 앞선 대화를 펼칠 수 있습니다. 질문 문구가 같아도 이전 대화가 달라지면 CLI와 화면 모두 점수 변화 비교에서 제외합니다. 충분성·답변 보류 지표는 이번에 판정 구현이 바뀌어 이전 버전 이력과의 수치 비교가 제외됩니다.

`ContextSufficiencyMetric(["observed.query", "observed.ret_docs", "observed.conversation"], llm_adapter=judge)`는 이전 발화에서 “그 상품” 같은 표현과 사용자의 조건을 확인하고, 외부 정책의 근거는 검색 문서에서 찾도록 요청합니다. `AnswerAbstentionMetric`에는 `observed.query`, `observed.gen`, `observed.conversation`을 같은 순서로 연결합니다. 대화가 12개 메시지 또는 총 6,000자를 넘으면 해당 판정을 미평가로 남깁니다. [Sufficient Context](https://github.com/hljoren/sufficientcontext) · [K-FinHallu](https://aclanthology.org/2026.findings-emnlp.2053/)

`ragang calibrate`의 입력 행에도 `conversation`을 넣을 수 있습니다. `observed_refusal_on_answerable`은 주어진 근거로 답할 수 있는데 답변을 보류한 비율입니다. `observed_refusal_on_unanswerable`은 근거가 부족한 상황에서 보류한 비율입니다. 이 두 값은 입력의 독립 라벨을 집계합니다. 판정 모델이 보류를 잘못 읽은 비율은 `refusal_judged_answer_attempt`와 `answer_attempt_judged_refusal`에서 확인합니다. [판정 모델 검증법](../validation/KOREAN_JUDGE_CALIBRATION.md)

질문·문맥 그룹을 서로 독립적으로 표집했고 각 그룹을 같은 방식으로 시험했다면 `--group-intervals`를 사용할 수 있습니다. 한 그룹의 응답을 여러 번 평가해도 그 그룹은 한 번만 셉니다. 결과의 `groups_with_any_event`는 모든 대상 응답을 측정한 그룹 중 해당 사건이 한 번이라도 있었던 그룹의 비율과 SciPy의 95% 정확 이항 구간을 보여줍니다. 일부 측정에 실패한 그룹의 개수도 함께 기록합니다. 같은 원문의 변형 몇 개를 골라 만든 예제는 그 문항의 관찰값으로 읽으세요. [군집을 고려한 RAG 판정 연구](https://arxiv.org/abs/2605.27789) · [SciPy binomtest](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html)

## 대시보드에서 Ragas와 RAGChecker 사용하기

`python -m pip install "ragang[ragas,ragchecker]"`(소스 설치는 저장소에서 `python -m pip install -e ".[ragas,ragchecker]"`)로 두 라이브러리를 평가 프로세스에 설치합니다. 필요한 도구 하나만 대괄호에 넣어도 됩니다. 실행 중에 패키지를 추가했다면 평가기와 대시보드를 다시 시작해 설치한 버전을 읽도록 하세요. 고른 지표의 라이브러리가 없으면 **선택한 실행 평가**는 설치 명령을 보여 주고 실행을 만들지 않습니다. 새 요청의 자동 평가는 그 지표를 이유와 함께 미평가로 기록합니다. 대시보드의 **평가 결과 → Ragas · RAGChecker 지표 선택**에서 지표별 입력을 확인하고 **새 요청에 적용**을 누릅니다. 같은 프로젝트와 흐름 ID를 쓰는 `ragang observe --follow`, `ragang run`, 대시보드 실행이 이 설정을 읽습니다. **선택한 실행 평가**는 저장한 답변을 그대로 사용해 평가 이력을 만듭니다. 측정 실패 후 같은 실행을 다시 평가하면 이전 기록과 재시도 결과를 모두 확인할 수 있습니다.

| 도구 | 지표 | 입력 |
| --- | --- | --- |
| Ragas | ID Context Precision, ID Context Recall | 순서대로 기록한 검색 문서의 `source_id`, 실제 정답 문서의 `reference_ids` |
| Ragas | Exact Match, String Presence | 실제 답변과 독립적인 `reference` |
| Ragas | Faithfulness, Context Recall | 질문과 검색 문서, 각각 실제 답변 또는 기준 답변 |
| RAGChecker | Faithfulness | 질문, 검색 문서, 답변 |
| RAGChecker | Claim Precision, Claim Recall in Answer, Claim F1 | 질문, 답변, 기준 답변 |
| RAGChecker | Claim Recall in Documents, Context Precision | 질문, 검색 문서, 기준 답변 |
| RAGChecker | Context Utilization, Noise in Relevant/Irrelevant Documents, Hallucination, Self-knowledge | 질문, 검색 문서, 답변, 기준 답변 |

ID와 문자열 지표는 모델 없이 계산합니다. 나머지 지표는 판정 모델이 필요합니다. 기본값 `local`은 로컬 OpenAI 호환 서버의 모델 이름과 주소를 쓰며, 서버는 `/v1/chat/completions`에서 [구조화된 JSON 응답](judge-models.md#로컬-서버와-응답-형식)을 지원해야 합니다. `provider`를 `openai`, `anthropic`, `gemini`로 바꾸면 각 제공자의 공식 주소로 요청하고, 키는 사용자가 환경 변수(`OPENAI_API_KEY`, `ANTHROPIC_API_KEY` 또는 `ant auth login`, `GEMINI_API_KEY`)나 대시보드의 `set-judge-key` 메시지로 직접 넣습니다. 키가 없거나 로컬 서버가 꺼져 있으면 [요청을 저장하지 않고 건너뜁니다](external-requests.md#판정-모델을-쓸-수-없을-때). 제공자가 거절하거나(`refusal`) 응답이 잘리면 점수를 만들지 않습니다. 판정 모델을 다른 모델로 몰래 바꾸지 않도록 Anthropic의 자동 대체 모델(fallbacks)은 쓰지 않습니다. 점수는 질문별 0~1이며 환각 비율과 노이즈 민감도는 낮을수록 좋습니다. Self-knowledge는 검색 문서에 없는 올바른 주장의 비중으로 읽습니다. 원문의 여러 사실을 모델이 어떻게 나눴는지에 따라 점수가 달라질 수 있습니다. [Ragas 지표](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/) · [RAGChecker](https://github.com/amazon-science/RAGChecker)

운영 요청에는 `reference`, `reference_ids`를 선택적으로 추가합니다. 앞선 대화가 있는 단일 질문용 모델 지표에는 대화의 지시 대상을 풀어 쓴 `standalone_query`도 전달합니다. 네이티브 흐름에서는 최종 모듈이 받은 입력이나 반환한 결과에 이 필드를 넣습니다. 검색 문서는 `documents` 또는 `ret_docs`이며, 문자열 배열을 쓰면 같은 패킷의 `sources`로 문서 ID를 연결할 수 있습니다. 이전 이력에 필요한 자료가 빠져 있으면 해당 지표는 미평가로 표시됩니다.

### 다른 도구에 요청 내보내기

Ragas 또는 RAGChecker 형식의 데이터가 필요할 때는 변환 함수를 사용할 수 있습니다. `event`에는 위의 관측 요청 딕셔너리를 넣습니다.

```python
from ragang.external_evaluation import to_ragas_sample, to_ragchecker_result

from ragas import SingleTurnSample
sample = SingleTurnSample(**to_ragas_sample(event, reference_ids=["period", "cost"]))

from ragchecker import RAGResults
row = to_ragchecker_result(event, reference="7일 이내 신청할 수 있고 단순 변심 배송비는 구매자가 부담합니다.")
batch = RAGResults.from_dict({"results": [row]})
```

[한국어 공개 자료의 지표별 측정 결과](../validation/RESEARCH_METRICS_KO.md)
