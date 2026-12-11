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

## 앞선 대화가 있는 질문

`append_observation(..., conversation=[{"role": "user", "content": "개봉한 상품이에요."}])`처럼 현재 질문 이전의 사용자·모델 발화만 시간순으로 넘깁니다. 대시보드에서 요청을 열면 앞선 대화를 펼칠 수 있습니다. 질문 문구가 같아도 이전 대화가 달라지면 CLI와 화면 모두 점수 변화 비교에서 제외합니다. 충분성·답변 보류 지표는 이번에 판정 구현이 바뀌어 이전 버전 이력과의 수치 비교가 제외됩니다.

`ContextSufficiencyMetric(["observed.query", "observed.ret_docs", "observed.conversation"], llm_adapter=judge)`는 이전 발화에서 “그 상품” 같은 표현과 사용자의 조건을 확인하고, 외부 정책의 근거는 검색 문서에서 찾도록 요청합니다. `AnswerAbstentionMetric`에는 `observed.query`, `observed.gen`, `observed.conversation`을 같은 순서로 연결합니다. 대화가 12개 메시지 또는 총 6,000자를 넘으면 해당 판정을 미평가로 남깁니다. [Sufficient Context](https://github.com/hljoren/sufficientcontext) · [K-FinHallu](https://aclanthology.org/2026.findings-emnlp.2053/)

`ragang calibrate`의 입력 행에도 `conversation`을 넣을 수 있습니다. `observed_refusal_on_answerable`은 주어진 근거로 답할 수 있는데 답변을 보류한 비율입니다. `observed_refusal_on_unanswerable`은 근거가 부족한 상황에서 보류한 비율입니다. 이 두 값은 입력의 독립 라벨을 집계합니다. 판정 모델이 보류를 잘못 읽은 비율은 `refusal_judged_answer_attempt`와 `answer_attempt_judged_refusal`에서 확인합니다. [판정 모델 검증법](../validation/KOREAN_JUDGE_CALIBRATION.md)

질문·문맥 그룹을 서로 독립적으로 표집했고 각 그룹을 같은 방식으로 시험했다면 `--group-intervals`를 사용할 수 있습니다. 한 그룹의 응답을 여러 번 평가해도 그 그룹은 한 번만 셉니다. 결과의 `groups_with_any_event`는 모든 대상 응답을 측정한 그룹 중 해당 사건이 한 번이라도 있었던 그룹의 비율과 SciPy의 95% 정확 이항 구간을 보여줍니다. 일부 측정에 실패한 그룹의 개수도 함께 기록합니다. 같은 원문의 변형 몇 개를 골라 만든 예제는 그 문항의 관찰값으로 읽으세요. [군집을 고려한 RAG 판정 연구](https://arxiv.org/abs/2605.27789) · [SciPy binomtest](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html)

## Ragas와 RAGChecker에서 같은 요청 확인하기

`event`에는 위와 같은 관측 요청 딕셔너리를 넣습니다. Ragas에는 실제 정답·문서 ID가 있을 때만 넘깁니다. RAGChecker용 변환은 독립적인 기준 답변, 실제 답변, 기록된 검색 결과가 필요합니다. 여러 번 주고받은 요청은 두 도구의 단일 질문 형식에 맞도록 `standalone_query`에 앞선 대화를 반영한 질문을 명시합니다. 변환 함수는 로컬에서 자료를 준비합니다. 외부 패키지 설치와 그 도구의 모델 실행은 별도입니다. [Ragas](https://github.com/explodinggradients/ragas) · [RAGChecker](https://github.com/amazon-science/RAGChecker)

```python
from ragang.external_evaluation import to_ragas_sample, to_ragchecker_result

from ragas import SingleTurnSample
sample = SingleTurnSample(**to_ragas_sample(event, reference_ids=["period", "cost"]))

from ragchecker import RAGResults
row = to_ragchecker_result(event, reference="7일 이내 신청할 수 있고 단순 변심 배송비는 구매자가 부담합니다.")
batch = RAGResults.from_dict({"results": [row]})
```

[한국어 공개 자료의 지표별 측정 결과](../validation/RESEARCH_METRICS_KO.md)
