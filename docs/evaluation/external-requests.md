# 운영 중인 RAG의 응답 평가

서비스가 최종 답변을 반환하는 지점에 기록 코드를 한 번 연결합니다. 서비스는 실제 질문, 모델에 전달한 검색 문서, 실제 답변을 JSONL 파일에 추가합니다. 별도 프로세스가 새 줄을 읽고 설정한 지표를 계산합니다. 대시보드를 닫아도 수집과 평가는 계속됩니다.

## 서비스 연결

다음 예시는 LangChain 문서를 사용하는 LangGraph 앱에서 기존 `graph.ainvoke` 호출 직후에 둡니다. `request_id`는 서비스에서 발급한 요청 ID, `release`는 재현 가능한 배포 버전입니다. FastAPI의 `background_tasks`는 응답 전송 후 기록 함수를 실행합니다. 다른 서버에서는 응답 완료 콜백이나 기존 로그 전송기를 사용할 수 있습니다.

```python
from ragang.observations import append_observation

result = await graph.ainvoke({"query": question})
background_tasks.add_task(
    append_observation, "/var/lib/support-eval/requests.jsonl",
    request_id=request_id, release=release, query=question, answer=result["answer"],
    documents=[{"text": doc.page_content, "source_id": doc.metadata.get("source_id"),
                "version": doc.metadata.get("version")} for doc in result["documents"]],
)
return {"answer": result["answer"]}
```

서비스에서 수집 실패를 감지할 수 있도록 기록 콜백의 오류를 로그로 남기세요. 평가기나 모델이 느릴 때도 사용자가 받는 응답은 평가 완료를 기다릴 필요가 없습니다. 스트리밍 서비스에서는 완료된 최종 답변을 한 번 기록합니다. 서비스 요청이 실패한 경로에서는 같은 형식에 `"status":"failed"`를 넣어 실제로 확보한 입력을 보냅니다.

응답을 전송한 뒤 기록 콜백이 쓰기를 마치기 전에 서비스가 종료되면 그 요청은 빠질 수 있습니다. 전체 요청을 추적해야 하는 서비스에서는 재전송 가능한 요청 로그를 입력으로 사용하고, 서비스의 요청 ID와 평가 이력의 요청 ID를 대조하세요.

SDK를 쓰지 않는 서비스는 기존 로거로 같은 형식의 UTF-8 JSON 한 줄과 줄바꿈을 씁니다. 앱과 평가 프로세스에서 같은 파일을 볼 수 있어야 합니다. 여러 작성자는 줄 단위 쓰기를 직렬화해야 합니다. Python 도우미는 인접한 잠금 파일로 이를 처리합니다. Python 3.13 이상은 RAGANG을 설치하는 환경에 필요합니다.

```json
{"request_id":"cs-187","release":"support-v12","query":"환불 가능 기간","answer":"구매 후 30일 이내에 환불할 수 있습니다.","documents":[{"text":"환불 가능 기간 30일","source_id":"refund-kr","version":"v3"}]}
```

## 평가 실행과 대시보드

평가 프로젝트 디렉터리에서 평가기를 상시 실행합니다. 다른 터미널에서 같은 디렉터리와 흐름 이름으로 대시보드를 엽니다. `manager.py`는 필요하지 않습니다.

```bash
ragang observe -F support --input /var/lib/support-eval/requests.jsonl --metrics metrics.py --follow
```

```bash
ragang show -F support --history-only
```

`--metrics`를 생략하면 질문과 검색 문서의 단어 겹침(Jaccard)만 계산합니다. 업무 판정은 [환불 예제 설정](../../examples/observed_support/metrics.py)처럼 팀의 승인된 정책, 검수 규칙 또는 판정 모델을 연결합니다. 파일은 평가 운영자가 관리하는 Python 코드이며 `metrics()`에서 등록할 지표를 반환합니다. 지표가 받을 수 있는 입력은 다음과 같습니다.

| 참조 | 의미 |
| --- | --- |
| `observed.query`, `observed.gen` | 요청의 원본 질문과 최종 답변 |
| `observed.ret_docs` | 최종 답변에 사용한 순서의 문서 텍스트 |
| `observed.documents` | 텍스트와 함께 전달받은 문서 ID·버전 |
| `checks.<기준ID>` | 기존 검수기의 판정. 참·거짓, 판정 누락(null), 검수기 오류(`{"status":"error"}`)를 구분 |

예를 들어 자체 판정 모델을 이미 운영한다면 `A2RYNFaithfulnessMetricSingleCall(["observed.ret_docs", "observed.gen"], llm_adapter=judge)`를 등록할 수 있습니다. 이 지표의 주장별 판정과 문서 번호를 통해 대시보드에서 인용한 원문과 버전을 펼쳐 봅니다. 인용의 적절성은 해당 원문과 대조해야 합니다.

`--follow`를 생략하면 기존 파일을 한 번 읽고 종료합니다. 같은 흐름·배포·평가 설정에서 동일 요청을 재전달하거나 이력을 유지한 채 평가기를 재시작하면 저장된 요청은 건너뜁니다. 같은 ID의 내용이 다르면 먼저 저장한 결과를 보존하고 해당 줄을 오류로 보고합니다. 배포 또는 평가 설정이 달라지면 별도 실행으로 기록합니다. 배포 사이에 동일 질문을 비교할 때는 안정적인 `sample_id`도 기록하세요. `observed_at`에는 시간대가 있는 ISO 8601 요청 완료 시각을 담을 수 있습니다.

대시보드는 선택한 실행과 그 직전에 시작된 실행을 자동으로 비교합니다. **비교 기준 실행**에서 기준을 고정할 수도 있습니다. 같은 실행에서 표본 ID를 여러 번 썼거나 두 실행에서 같은 표본 ID의 질문이 바뀌면 해당 ID를 점수 차이 계산에서 제외합니다. 대시보드에서 제외된 ID 개수를 확인할 수 있습니다.

## 예제 재현

저장소의 `examples/observed_support`에서 아래 명령을 실행합니다. 두 배포의 질문과 검색 문서는 같고 답변의 환불 기간만 30일에서 90일로 달라집니다. 이 예제의 업무 규칙은 승인된 한국어 문장 형식과 환불 정책 v3에만 적용됩니다. 다른 문장 형식은 미평가로 남깁니다.

```bash
cd examples/observed_support
ragang observe -F refund --input requests.jsonl --metrics metrics.py
ragang compare -F refund
ragang show -F refund --history-only
```

실제 LangGraph 호출에서 수집하려면 LangGraph가 설치된 서비스 환경에서 `python langgraph_demo.py baseline --output live.jsonl`과 `python langgraph_demo.py candidate --output live.jsonl`을 실행합니다. 평가기는 `--input live.jsonl --follow`로 띄웁니다. 예제의 검색기와 생성기는 오프라인으로 실행됩니다.

대시보드의 **서비스 요청과 검색 근거**에서 기준 미충족과 서비스 실패 요청을 먼저 볼 수 있습니다. 문서 목록이 빈 경우와 검색 결과를 전달하지 않은 경우도 각각 표시합니다. 이 연결로 관측하는 범위는 최종 응답입니다. 분기·재시도·단계별 시간 추적은 해당 단계를 RAGANG 모듈로 계측해야 합니다.

입력 파일과 `history/<흐름>.json`에는 전달한 원문이 남습니다. 민감정보 처리는 서비스에서 기록하기 전에 적용하고 저장 위치의 접근권한과 보존기간을 정하세요. 현재 저장 방식은 요청을 추가할 때 흐름별 이력 파일 전체를 다시 쓰므로 배포 검증이나 표본 트래픽에 맞습니다. 대량 트래픽의 전체 수집 처리량과 결과 도착 시간은 별도 부하 검증이 필요합니다.
