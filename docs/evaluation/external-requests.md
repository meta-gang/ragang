# 운영 중인 RAG의 응답 평가

서비스가 최종 답변을 반환하는 지점에 기록 코드를 한 번 연결합니다. 서비스는 실제 질문, 모델에 전달한 검색 문서, 실제 답변을 JSONL 파일에 추가합니다. 별도 프로세스가 새 줄을 읽고 설정한 지표를 계산합니다. 대시보드를 닫아도 수집과 평가는 계속됩니다.

## 서비스 연결

다음 예시는 LangChain 문서를 사용하는 LangGraph 앱에서 기존 `graph.ainvoke` 호출 직후에 둡니다. `request_id`는 서비스에서 발급한 요청 ID, `release`는 재현 가능한 배포 버전입니다. 이 예시는 응답을 보내기 전에 재생 가능한 로그에 기록합니다. 비동기 서버에서는 파일 쓰기를 작업 스레드로 보냅니다.

```python
import asyncio
from ragang.observations import append_observation

result = await graph.ainvoke({"query": question})
await asyncio.to_thread(
    append_observation, "/var/lib/support-eval/requests.jsonl",
    request_id=request_id, release=release, query=question, answer=result["answer"],
    documents=[{"text": doc.page_content, "source_id": doc.metadata.get("source_id"),
                "version": doc.metadata.get("version")} for doc in result["documents"]],
)
return {"answer": result["answer"]}
```

기록 함수는 줄 단위 쓰기를 잠그고 파일을 디스크에 동기화한 뒤 반환합니다. 쓰기에 실패하면 예외가 호출자에게 전달됩니다. 성공 응답을 보내기 전에 기록해야 하는 서비스는 이 예외를 처리하거나 영속 큐에 보관한 뒤 재시도하세요. 같은 요청을 재전송할 때는 같은 요청 ID를 사용합니다. 사용자 응답이 기다리는 시간은 로그 기록까지이며 평가 모델은 별도 프로세스에서 실행됩니다.

스트리밍 서비스에서는 최종 완료 신호 전에 완성된 답변을 기록합니다. 서비스 오류는 같은 형식에 `"status":"failed"`와 확보한 입력을 담습니다. 응답 뒤에만 실행되는 콜백은 프로세스 종료 시 누락될 수 있습니다. 이미 내구성 있는 서비스 로그를 운영한다면 그 로그에서 재전송할 수 있습니다.

SDK를 쓰지 않는 서비스는 기존 로거로 같은 형식의 UTF-8 JSON 한 줄과 줄바꿈을 씁니다. 앱과 평가 프로세스에서 같은 파일을 볼 수 있어야 합니다. 여러 작성자는 줄 단위 쓰기를 직렬화해야 합니다. Python 도우미는 인접한 잠금 파일로 이를 처리합니다. Python 3.13 이상은 RAGANG을 설치하는 환경에 필요합니다.

```json
{"request_id":"cs-187","release":"support-v12","query":"환불 가능 기간","answer":"구매 후 30일 이내에 환불할 수 있습니다.","documents":[{"text":"환불 가능 기간 30일","source_id":"refund-kr","version":"v3"}]}
```

정답 자료가 있으면 요청에 `reference`(기준 답변)와 `reference_ids`(정답 문서 ID 배열)를 추가할 수 있습니다. `documents: []`는 검색 결과가 실제로 비어 있었다는 기록입니다. 검색 기록 자체가 없는 경우에는 이 필드를 생략하세요. 여러 턴의 대화에서 단일 질문용 지표를 쓰려면 `standalone_query`에 앞선 대화를 반영한 질문을 담으세요. [Ragas·RAGChecker 지표 선택](research-metrics.md#대시보드에서-ragas와-ragchecker-사용하기)

## 평가 실행과 대시보드

평가 프로젝트 디렉터리에서 평가기를 상시 실행합니다. 다른 터미널에서 같은 디렉터리와 흐름 이름으로 대시보드를 엽니다. 같은 호스트에서 여러 흐름을 동시에 보려면 `ragang show -F support --history-only --port 8700`처럼 빈 포트를 지정하세요. 웹소켓은 바로 다음 포트를 사용합니다.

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
| `observed.sample_id` | 팀이 같은 질문을 추적하는 안정된 ID. 관련 문서나 질문별 확인 항목을 찾을 때 사용 |
| `observed.conversation` | 현재 질문 이전의 사용자·모델 메시지 목록. 첫 질문은 빈 목록 |
| `checks.<기준ID>` | 기존 검수기의 판정. 참·거짓, 판정 누락(null), 검수기 오류(`{"status":"error"}`)를 구분 |

예를 들어 자체 판정 모델을 이미 운영한다면 `A2RYNFaithfulnessMetricSingleCall(["observed.ret_docs", "observed.gen"], llm_adapter=judge)`를 등록할 수 있습니다. 이 지표의 주장별 판정과 문서 번호를 통해 대시보드에서 인용한 원문과 버전을 펼쳐 봅니다. 인용의 적절성은 해당 원문과 대조해야 합니다.

`--follow`를 생략하면 기존 파일을 한 번 읽고 종료합니다. 같은 흐름·배포·평가 설정에서 동일 요청을 재전달하거나 이력을 유지한 채 평가기를 재시작하면 저장된 요청은 건너뜁니다. 같은 ID의 내용이 다르면 먼저 저장한 결과를 보존하고 해당 줄을 오류로 보고합니다. 배포 또는 평가 설정이 달라지면 별도 실행으로 기록합니다. 배포 사이에 동일 질문을 비교할 때는 안정적인 `sample_id`도 기록하세요. `observed_at`에는 시간대가 있는 ISO 8601 요청 완료 시각을 담을 수 있습니다. 파일 맨 앞의 UTF-8 BOM(Windows 메모장 등)은 무시합니다. UTF-8이 아닌 줄은 그 이유와 함께 거절합니다. `release` 앞뒤 공백은 지우므로 `"v1 "`과 `"v1"`은 같은 배포입니다. `--follow`는 Ctrl+C로 끝내며, 그때까지 저장한 요약을 출력하고 종료 코드 130을 돌려줍니다. 같은 명령을 다시 실행하면 저장한 요청은 건너뜁니다.

대시보드는 선택한 실행과 그 직전에 시작된 실행을 자동으로 비교합니다. **비교 기준 실행**에서 기준을 고정할 수도 있습니다. 같은 실행에서 표본 ID를 여러 번 썼거나 두 실행에서 같은 표본 ID의 질문이 바뀌면 해당 ID를 점수 차이 계산에서 제외합니다. 대시보드에서 제외된 ID 개수를 확인할 수 있습니다.

## 예제 재현

저장소의 `examples/observed_support`에서 아래 명령을 실행합니다. 두 배포의 질문과 검색 문서는 같고 답변의 환불 기간만 30일에서 90일로 달라집니다. 예제 규칙 `refund-demo-v2`는 구매 후 기한과 환불 가능 여부를 명시한 한국어 문장에서 30일 정책을 판정합니다. 명시적인 환불 거절은 기준 미충족이고, 개별 예외 조항처럼 해석이 필요한 문장은 미평가입니다. 이전 규칙으로 측정한 점수를 직접 비교하려면 기준 배포도 같은 버전으로 평가하세요.

```bash
cd examples/observed_support
ragang observe -F refund --input requests.jsonl --metrics metrics.py
ragang compare -F refund
ragang show -F refund --history-only
```

실제 LangGraph 호출에서 수집하려면 LangGraph가 설치된 서비스 환경에서 `python langgraph_demo.py baseline --output live.jsonl`과 `python langgraph_demo.py candidate --output live.jsonl`을 실행합니다. 평가기는 `--input live.jsonl --follow`로 띄웁니다. 예제의 검색기와 생성기는 오프라인으로 실행됩니다.

대시보드의 **서비스 요청과 검색 근거**에서 기준 미충족과 서비스 실패 요청을 먼저 볼 수 있습니다. 문서 목록이 빈 경우와 검색 결과를 전달하지 않은 경우도 각각 표시합니다. 이 연결로 관측하는 범위는 최종 응답입니다. 분기·재시도·단계별 시간 추적은 해당 단계를 RAGANG 모듈로 계측해야 합니다.

## 판정 모델을 쓸 수 없을 때

판정 모델 서버에 연결할 수 없거나 API 키가 없거나 거절되면 그 요청은 이력에 저장하지 않습니다. 판정하지 못한 요청이 실패 기록으로 쌓이지 않고, 서버가 돌아온 뒤 같은 요청을 평가할 수 있습니다.

| 실행 방법 | 동작 |
| --- | --- |
| `ragang observe` | 해당 요청을 건너뛰고 다음 요청으로 넘어갑니다. 세 번 연속 실패하면 나머지 새 요청은 판정 모델을 부르지 않고 건너뜁니다. 건너뛴 수와 이유를 출력하고 종료 코드 1로 끝납니다. 같은 명령을 다시 실행하면 건너뛴 요청만 평가합니다. |
| `ragang observe --follow` | 2초부터 최대 60초까지 간격을 늘리며 같은 요청을 다시 시도하고 상태를 출력합니다. 응답 시간 초과나 서버 오류가 세 번 이어진 요청은 그 요청만의 문제일 수 있으므로 저장하지 않고 넘어갑니다. |
| 대시보드 **선택한 실행 평가** | 평가 전에 로컬 서버 연결과 API 키를 확인하고, 쓸 수 없으면 실행을 만들지 않습니다. 도중에 끊기면 평가한 요청까지 저장하고, 다시 누르면 같은 실행에서 이어집니다. |

판정 모델이 필요 없는 지표를 함께 설정한 경우에도 그 요청 전체를 저장하지 않습니다. 한 요청의 점수는 항상 같은 시점에 모두 계산한 것입니다. 서버 꺼짐, 시간 초과, 서버 오류(HTTP 500 등), 잘못된 주소나 모델 이름, API 키 문제, 사용량 제한, 지원하지 않는 응답 형식이 여기에 해당합니다. 답이 잘리거나 형식이 틀린 경우처럼 그 요청에만 해당하는 문제는 이유와 함께 **측정 실패**로 저장합니다. [원인별 안내](judge-models.md#오류-원인)

`ragang observe`는 지표마다 처음 측정에 실패한 줄과 이유를 바로 알려 주고, 끝에 이번 실행에서 저장한 요청의 지표별 측정 완료·측정 실패(이유별 건수)·미평가 수를 출력합니다. 입력이 없어 평가하지 않은 경우(미평가)는 측정 실패로 세지 않습니다. 대시보드와 같은 기준입니다. 어떤 지표가 시도한 요청 모두에서 측정에 실패해 점수가 하나도 없으면 종료 코드 1로 끝납니다. 일부만 실패하면 목록만 출력하고 종료 코드는 0입니다. 측정 실패는 저장된 결과라 같은 명령을 다시 실행해도 다시 평가하지 않습니다. 원인을 고친 뒤 `ragang history list -F 흐름`에서 해당 실행을 찾아 `ragang history delete`로 지우고 다시 실행하세요.

`ragang run`은 RAG의 답변도 함께 저장하므로 판정 모델이 꺼져 있어도 기록을 남기고, 해당 지표를 이유와 함께 미평가로 표시합니다.

## 평가 기록 지우기

대시보드의 **저장된 평가 기록**에서 **X**를 누르거나 `ragang history delete`를 사용합니다. 실행 하나의 질문, 답변, 문서, 점수를 이력 파일에서 지우며 되돌릴 수 없습니다.

```bash
ragang history list -F support
```

```bash
ragang history delete -F support <목록에 나온 이름> --yes
```

`--yes`를 생략하면 지우기 전에 묻습니다. 그 실행의 답변을 다른 지표로 다시 평가한 기록이 있으면 원본만 지울 수 없습니다. 함께 지우려면 `--cascade`를 붙이거나 대시보드의 확인 창에서 선택하세요. 평가가 진행 중이면 최대 10초씩 기다린 뒤 지우지 않고 끝납니다. 입력 로그는 바꾸지 않으므로 같은 로그로 `ragang observe`를 다시 실행하면 지운 요청을 새로 평가합니다.

## 저장과 복구

새 흐름은 `history/<흐름>.sqlite3`에 요청별로 저장합니다. 요청 ID와 실행 ID에 유일성 제약이 있으며 한 요청의 평가 결과는 하나의 트랜잭션으로 커밋됩니다. 기존 JSON 흐름은 이전처럼 동작합니다. `--storage sqlite`로 전환하면 기존 `history/<흐름>.json`을 유지하고 새 결과부터 SQLite에 추가합니다. 대시보드, `ragang compare`, Python의 `get_history`가 두 저장소를 함께 읽습니다. JSON 파일을 직접 소비할 새 흐름은 처음 실행할 때 `--storage json`을 선택하세요.

입력 로그와 이력에는 실제로 전달한 원문이 남습니다. 서비스에서 필요한 비식별화를 적용하고 영속 볼륨에 저장하세요. 단일 호스트에서 파일 잠금과 SQLite 트랜잭션을 지원하는 저장소를 사용합니다. 평가기가 중단돼도 생산자는 로그에 계속 쓸 수 있습니다. 재시작 시 로그를 다시 읽고 커밋된 요청을 건너뜁니다. 중단 중 교체된 로그 파일도 보관하고 각각 `--input`으로 재생한 뒤 서비스의 요청 ID와 대조하세요. 외부 판정 호출 직후 커밋 전에 종료되면 해당 호출은 재실행될 수 있습니다.

대시보드의 요청 목록은 질문과 요청 ID로 찾을 수 있고 한 페이지에 50건을 표시합니다. 화면의 집계와 배포 비교는 흐름에 저장된 전체 기록을 사용합니다.

질문이 여러 항목을 담거나 앞선 대화를 이어 가는 경우에도 같은 수집 경로에 지표를 연결합니다. [연결 예제와 점수 해석](research-metrics.md)

## 대시보드에 보내는 기록

`ragang show --history-only`는 기록 파일이 바뀌면 새로 생기거나 바뀐 실행과 지운 실행의 이름만 `partial: true`인 `history` 메시지로 보냅니다(`removed`에 지운 실행). 화면을 처음 열거나 다시 연결할 때(`start!`)는 전체 기록을 보냅니다. 요청 3,000건 기록에 1초마다 한 건씩 추가될 때, 예전에는 탭마다 매번 27MB를 다시 받았습니다.
