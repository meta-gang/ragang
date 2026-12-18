# 판정 모델 고르고 검증하기

근거 충족, 문맥 충분성, 답변 회피 같은 지표는 언어 모델이 글을 읽고 판정합니다. 이런 점수는 판정 모델의 성능을 넘어설 수 없습니다.

## 점수를 어디까지 믿을 수 있나

- **모델을 바꾸면 점수가 달라집니다.** 같은 질문, 문서, 답변도 모델에 따라 다르게 판정합니다. 실행을 비교할 때는 같은 판정 모델을 쓰세요. 대시보드는 판정한 모델의 이름을 결과 옆에 표시하고, 판정 조건이 다른 실행은 점수 차이를 계산하지 않습니다.
- **작은 모델은 더 자주 틀립니다.** 파라미터가 수십억 개인 모델은 숫자와 단위, 부정 표현, 여러 문서에 흩어진 근거를 잘못 읽기 쉽습니다. 형식에 맞는 JSON을 돌려줬다고 판정이 맞은 것은 아닙니다.
- **언어에 따라 성능이 다릅니다.** 한국어 자료를 판정한다면 한국어를 잘 처리하는 모델인지 한국어 예시로 확인하세요.
- **점수보다 근거를 먼저 읽으세요.** 지표를 펼쳐 주장별 판정과 이유를 원문과 대조하면 판정 오류를 찾을 수 있습니다.

금액, 기간, 문서 ID처럼 정답이 정해진 항목은 판정 모델 대신 [계산으로 확인하는 지표](metrics.md)를 쓰는 편이 정확합니다.

## 쓰기 전에 검증하기

사람이 정답을 붙인 질문으로 판정 모델의 오류율을 잽니다. 실제 업무에서 나온 질문을 쓰고, 맞는 답과 틀린 답을 모두 넣으세요.

```bash
ragang calibrate labels.jsonl --model my-local-model --endpoint http://127.0.0.1:8080/v1 --case-ids --output report.json
```

판정을 시작하기 전에 입력 파일과 `--output` 위치를 확인하므로, 폴더가 없으면 판정 없이 바로 끝납니다. 라벨 파일의 UTF-8 BOM은 무시하고, 모르는 필드(예: `answer_corect` 같은 오타)는 이름을 알려 줍니다. 보고서에서 정답을 잘못 막은 비율과 오답을 통과시킨 비율을 함께 봅니다. `--case-ids`를 붙이면 사람과 다르게 판정한 요청을 찾아볼 수 있습니다. 모델이나 양자화 방식, 업무 주제가 바뀌면 다시 검증하세요. [입력 형식과 보고서 읽는 법](../validation/KOREAN_JUDGE_CALIBRATION.md)

## 연결 확인

```bash
ragang judge check --model my-local-model --endpoint http://127.0.0.1:11434/v1
```

주소 앞뒤 공백, 끝의 `/`, 붙여 넣은 `/chat/completions`는 지우고 씁니다. 짧은 요청 한 번을 보내 응답 시간과 응답 형식을 출력합니다. 쓸 수 없으면 원인을 출력하고 종료 코드 1로 끝납니다. 대시보드의 지표 선택 화면에서는 **연결 확인**을 누릅니다. 저장하지 않은 설정도 확인할 수 있습니다. API 제공자를 확인하면 요청 한 번만큼 요금이 나올 수 있습니다.

서버의 모델 목록에 입력한 이름이 없으면 함께 알려 줍니다. 일부 로컬 서버는 이름이 틀려도 이미 올린 모델로 답하므로, 이 안내가 나오면 어떤 모델이 판정하는지 확인하세요.

## 로컬 서버와 응답 형식

Ragas와 RAGChecker 지표, 세부 항목 지표는 정해진 구조의 JSON 응답이 필요합니다. 서버마다 받는 요청 형식이 달라 RAGANG은 아래 순서로 시도하고, 처음 성공한 방식을 계속 씁니다.

| 방식 | 요청 | 특징 |
| --- | --- | --- |
| `json_schema` | `response_format`의 `json_schema` | OpenAI와 같은 형식 |
| `json_object_schema` | `json_object`와 `schema` | llama-cpp-python 서버의 형식 |
| `json_object_prompt` | `json_object`, 구조는 지시문에 포함 | 서버가 JSON인지만 보장하므로 가장 약함 |

어느 방식이든 받은 JSON을 RAGANG이 구조와 다시 대조하며, 맞지 않으면 점수를 만들지 않습니다. 다음 방식은 서버가 요청 형식을 거절하거나 `schema`를 무시했을 때만 시도합니다. 첫 번째가 아닌 방식을 썼다면 결과의 평가자 정보에 `structured_output`으로 남고, 다른 방식으로 판정한 실행과는 점수 차이를 계산하지 않습니다.

| 서버 | `json_schema` 지원 | 확인 방법 |
| --- | --- | --- |
| llama-cpp-python 0.3.38 | 지원하지 않음. `json_object_schema`로 판정 | 실제 서버에서 실행 |
| [llama.cpp `llama-server`](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) | 지원 | 공식 문서와 소스 |
| [Ollama](https://github.com/ollama/ollama/blob/main/openai/openai.go) | 지원 | 공식 소스 |
| [LM Studio](https://lmstudio.ai/docs/developer/openai-compat/structured-output) | 지원 | 공식 문서 |
| [vLLM](https://docs.vllm.ai/en/latest/features/structured_outputs.html) | 지원 | 공식 문서 |

## 오류 원인

판정하지 못하면 같은 원인은 모든 지표에서 같은 유형으로 표시됩니다. 서버가 보낸 오류 문구는 최대 200자까지 함께 보여 줍니다. 문구에 질문이나 문서 내용이 들어 있으면 표시하지 않고, 키와 파일 경로는 가립니다.

| 유형 | 원인 | 할 일 |
| --- | --- | --- |
| `judge_unreachable` | 서버가 꺼져 있거나 주소가 틀림 | 서버를 켜고 주소를 확인 |
| `judge_address_not_found` | 서버는 있지만 주소에 API가 없음 | `/v1`로 끝나는지 확인 |
| `judge_incompatible_server` | OpenAI 호환 서버가 아님 | 포트를 확인 |
| `judge_model_not_found` | 서버에 없는 모델 | 모델 이름과 올라온 모델을 확인 |
| `judge_credentials_missing` | API 키가 없음 | 키를 입력 |
| `judge_credentials_rejected` | 키나 권한을 거절함 | 키와 계정을 확인 |
| `judge_rate_limited` | 사용량 제한 | 기다리거나 한도를 확인 |
| `judge_timeout` | 응답 시간 초과 | 서버 부하를 확인하거나 작은 모델을 사용 |
| `judge_format_unsupported` | 구조화된 JSON 응답을 지원하지 않음 | 서버를 업데이트하거나 교체 |
| `judge_server_error` | 서버가 처리 중 실패함(HTTP 500 등) | 서버 로그를 확인. 메모리가 부족하면 모든 요청이 실패할 수 있음 |
| `judge_context_exceeded` | 요청이 모델의 문맥 길이보다 김 | 서버의 문맥 길이를 늘림 |
| `judge_request_rejected` | 그 밖의 이유로 요청을 거절함 | 표시된 서버 응답을 확인 |
| `judge_output_truncated` | 답이 길이 제한에서 잘림 | 문맥 길이를 늘리거나 긴 추론이 없는 모델을 사용 |
| `judge_refused` | 모델이 답변을 거부함 | 요청 내용을 확인 |
| `invalid_judge_output` | 답했지만 형식이 틀림 | 더 큰 모델을 사용 |

`judge_server_error`까지 위의 열 가지는 답변과 무관한 문제이므로 [요청을 저장하지 않고 건너뜁니다](external-requests.md#판정-모델을-쓸-수-없을-때). 나머지는 이유와 함께 **측정 실패**로 남습니다.
