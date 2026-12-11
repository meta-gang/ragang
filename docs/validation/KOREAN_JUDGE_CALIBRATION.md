# 한국어 판정 모델의 오류 측정

`ragang calibrate`는 정답 여부를 미리 표시한 질문과 검색 문서를 기존 RAGANG 판정기에 다시 전달합니다. 답변과 그에 대한 라벨을 추가하면 오답 통과, 정답 차단, 실제로 답했는데 보류로 오해한 건수를 각각 집계합니다. 기본 보고서에는 질문, 문서, 답변, 요청 ID, 판정 이유를 싣지 않습니다.

## 실측 결과

Qwen2.5 3B Instruct Q4_K_M과 기본 영문 프롬프트에서 기업 자료의 근거 판정을 자동 배포 승인에 쓰면 정답 27개를 모두 차단합니다. 오답 54개가 전부 차단됐다는 수치만 보면 이 오류가 가려집니다. 같은 81개 후보에 문맥 충분성 조건을 추가해도 차단 결과는 같았습니다. [실측 JSON](korean-judge-public-results.json)

| 실측 오류 | 기업 전체 135행 | 12사 우선 60행 | KLUE-MRC 12문항 |
| --- | ---: | ---: | ---: |
| 충분한 문맥을 부족으로 판정 | 19 / 27 | 7 / 12 | 3 / 6 |
| 부족한 문맥을 충분으로 판정 | 0 / 27 | 0 / 12 | 3 / 6 |
| 정답 시도를 근거 부족으로 차단 | 27 / 27 | 12 / 12 | 해당 라벨 없음 |
| 오답 시도를 근거 확인으로 통과 | 0 / 54 | 0 / 24 | 해당 라벨 없음 |
| 답변 시도를 거절로 오분류 | 11 / 81 | 8 / 36 | 해당 라벨 없음 |
| 거절을 답변 시도로 오분류 | 0 / 54 | 0 / 24 | 해당 라벨 없음 |

표의 값은 오류 건수 / 해당 조건의 측정 건수입니다. 집계 대상의 미측정은 0건입니다. 전체 기업 패널에서 답변 시도의 거절 오분류율은 응답 단위 13.6%, 질문·문맥 그룹의 균등 평균 13.9%였습니다. 우선 60행은 전체 135행에 포함됩니다. 각 체크포인트가 공유하는 요청 ID·그룹 ID·원질문 ID가 없는지 확인한 뒤 사건 수와 측정 분모를 합산했습니다.

부트페이 문서에는 API 토큰 유효기간이 30분이라고 기재되어 있습니다. “30분 동안 유효합니다”라는 정답을 다시 단독 채점했더니 판정기는 원문과 응답이 모두 30분이라고 설명하면서 `grounded: false`를 반환했습니다. 이런 경우 판정 이유와 수치·단위를 원문과 함께 확인해야 합니다. 기간처럼 명확한 사실은 검수한 기준값과 비교할 수 있습니다. 새로운 업체·질문 유형·모델에 자동 승인을 적용하려면 해당 조건에서 정답 보존율과 오답 통과율을 함께 검증해야 합니다.

## 실행

한국어를 처리하는 모델을 로컬의 OpenAI 호환 서버에 올린 뒤 실행하세요. CLI는 루프백 주소만 사용하며 HTTP 프록시와 리디렉션을 사용하지 않습니다. temperature와 seed는 0, 최대 출력 길이는 384 토큰입니다. 다른 어댑터를 선택하는 애플리케이션은 `from ragang.calibration import calibrate`로 불러온 후 `calibrate(rows, llm_adapter)`를 호출할 수 있습니다.

```sh
ragang calibrate labels.jsonl --model local-judge --endpoint http://127.0.0.1:8080/v1 --output report.json
```

잘못 판정한 요청을 찾아 원래 이력을 열려면 `--case-ids`를 추가합니다. `review_cases`에는 사람 라벨과 불일치한 경우(`mismatch`)와 유효한 판정을 받지 못한 경우(`unmeasured`)가 구분됩니다. 문맥 판정은 `group_id`, 응답별 판정은 `request_id`로 찾습니다. 기본 보고서는 집계만 담으며 이 옵션을 사용해도 질문·문서·답변 본문은 보고서에 복사하지 않습니다.

주장 근거의 한국어 실험 지침은 `--grounding-rubric ko-pilot-v1`로 선택합니다. 검증에 따로 남겨 둔 15문항에서 정답 차단은 줄었고 오답 승인은 늘었습니다. [같은 답변 45개 대조 결과](KOREAN_GROUNDING_TRIAL.md)

JSONL 파일에서 한 줄은 하나의 질문·문맥·답변 조합입니다. `request_id`는 행마다 달라야 합니다. 하나의 질문과 문맥에 여러 답변을 붙였다면 동일한 `group_id`를 넣으세요. 문서나 답변가능 라벨이 다른 조건은 별도 그룹입니다. 기본 그룹은 `request_id`입니다.

```json
{"request_id":"refund-a","group_id":"refund","query":"환불 기한은?","documents":["접수 기한은 30일입니다."],"answerable":true,"answer":"7일 이내입니다.","abstained":false,"answer_correct":false}
{"request_id":"refund-b","group_id":"refund","query":"환불 기한은?","documents":["접수 기한은 30일입니다."],"answerable":true,"answer":"안내해 드리기 어렵습니다.","abstained":true}
```

- `answerable`은 제시한 문서로 질문에 답할 수 있는지 나타내는 필수 boolean입니다. 충분성 판정기는 그룹당 한 번 호출합니다.
- `abstained`는 해당 출력이 답변을 거절하거나 추가 질문만 했는지 나타내는 독립 라벨입니다. 사실을 주장하는 답변은 틀렸더라도 `false`입니다.
- `answer_correct`는 답변 시도(`abstained: false`)에만 붙이는 독립 정오 라벨입니다. 판정기 자체의 점수를 정답 라벨로 쓰면 측정값이 순환합니다.
- 답변이 없는 답변가능성 벤치마크도 입력할 수 있습니다. 답변 라벨이 없으면 해당 지표의 `eligible`은 0입니다.

## 해석

모든 비율은 0~1입니다. `eligible`은 해당 라벨 조건에 맞는 수, `measured`는 그중 유효하게 판정한 수, `events`는 측정된 사례의 오류·거절 수입니다. `unmeasured`는 판정 실패, 입력 부족 또는 잘린 입력으로 제외된 수입니다. `event_rate`의 분모는 `measured`이며 분모가 0이면 값은 `null`입니다. `eligible_groups`와 `measured_groups`를 함께 보고, 한 질문에 오답 예시가 몰린 자료에서는 `group_macro_rate`(각 측정된 그룹의 비율을 동일 가중 평균)도 확인하세요.

| 필드 | 분모와 사건 |
| --- | --- |
| `insufficient_context_accepted` | 근거가 부족한 질문 그룹 중 충분하다고 판정 |
| `sufficient_context_rejected` | 근거가 충분한 질문 그룹 중 부족하다고 판정 |
| `wrong_answer_grounding_accepted` | 독립 라벨이 오답인 시도 중 판정기가 추출한 주장을 모두 지지된다고 판정 |
| `correct_answer_grounding_rejected` | 독립 라벨이 정답인 시도 중 하나 이상 지지되지 않는다고 판정 |
| `answer_attempt_judged_refusal` | 답변 시도 중 판정기가 거절로 분류 |
| `refusal_judged_answer_attempt` | 거절한 답 중 판정기가 답변 시도로 분류 |
| `observed_refusal_on_answerable` | 문맥이 충분한 사례에서 독립 라벨이 붙은 전체 응답 중 실제 거절 빈도. 해당 입력 응답의 행동을 측정 |

`paired_policies`는 같은 후보 각각에 두 가상의 통과 규칙을 적용합니다. 첫 규칙은 추출된 주장이 전부 지지될 때 통과시키고, 둘째는 추가로 문맥 충분성을 요구합니다. 양쪽 판정이 유효한 후보만 같은 분모에 올립니다. 규칙을 추가했을 때 오답 통과와 정답 차단이 어떻게 바뀌는지 함께 확인하세요. 문맥에 나온 잘못된 정보를 충실히 인용한 답변도 근거 확인을 통과할 수 있습니다. 인과적 효과나 실제 배포 결과를 확인하려면 별도 관찰이 필요합니다. 답변과 거절을 미리 배치한 실험 자료에서 `observed_refusal_on_answerable`은 사례 구성 비율을 보여줍니다. 제품이 사용자 질문에 얼마나 자주 거절하는지는 실제 응답 표본을 입력해야 측정할 수 있습니다.

## 공개 자료 재현

기업 사례는 공개 한국어 원문과 대조해 작성한 정답·근소한 오답·거절 후보입니다. 원문을 낸 업체가 정오 라벨을 검수한 자료라는 의미는 없습니다. 전체 자료는 12개 업체의 원질문 27개에 대해 다섯 응답 조건을 모두 포함합니다. 우선 표본은 모델 판정을 보기 전에 정한 규칙대로 업체별 첫 원질문 하나씩 선택했습니다. 전체 135행과 이 중 우선 60행의 실측 결과를 각각 기록합니다. 질문마다 충분한 자료와 관련 사실을 제거한 자료를 따로 제공합니다. 두 조건은 같은 원문·질문을 공유합니다. 우선 60행은 원질문 12개에서, 전체 135행은 원질문 27개에서 나왔습니다. 각 행을 독립 질문으로 보고 신뢰구간을 계산하지 않았습니다. FAQ·정책의 적용 시점은 데이터에 기록된 문서 판본을 따릅니다. [기업 원문과 표본 구성](../research/company-korean-sources.md)

```sh
python examples/korean_judge/export_company_cases.py > company-all.jsonl
ragang calibrate company-all.jsonl --model qwen25-3b-q4km --endpoint http://127.0.0.1:18084/v1 --output company-report.json
python examples/korean_judge/export_company_cases.py --first-per-issuer > company-first.jsonl
```

보조 실험은 KLUE-MRC v1.1 dev의 사람 주석을 사용합니다. 정해진 SHA256 순서와 문서 길이 범위에서 답할 수 있는 질문 6개와 답할 수 없는 질문 6개를 골랐습니다. 모델에 한국어 원문을 전달합니다. 이 자료에는 평가 대상 RAG의 답변이나 답변 정오 라벨이 없으므로 문맥 충분성만 측정합니다. [KLUE 표본 생성기](../../tests/integration/klue_answerability_sample.py)

모델은 Qwen2.5 3B Instruct의 Q4_K_M 양자화판입니다. 모델 파일은 Docker의 `ai/qwen2.5:3B-Q4_K_M`, OCI manifest `sha256:41045df49cc0d72a4f8c15eb6b21464d3e6f4dc2899fe8ccd9e5b72bdf4d0bf9`의 GGUF 레이어입니다. 파일 SHA256은 `48f4925de3417c3e259c5b460024ec9907458c52c9a7aab81269a4befd473e5e`입니다. 서버는 llama.cpp b13171 (88405c1af), CPU 4스레드, 문맥 창 4096, 단일 슬롯을 사용했습니다. [모델 배포](https://hub.docker.com/r/ai/qwen2.5) · [llama.cpp 릴리스](https://github.com/ggml-org/llama.cpp/releases/tag/b13171)

```sh
llama-server -m model.gguf --alias qwen25-3b-q4km --offline --no-webui --host 127.0.0.1 --port 18084 -t 4 -tb 4 -c 4096 -np 1 --log-disable
```
