# 한국어 복합 질문과 검색 순위 검증

2026-12-11에 각 회사가 공개한 자료에서 확인한 문장과 고정한 질문·답변으로 검증했다. 표본은 공개 문서의 규정과 예외를 묻는 시험용 요청으로 구성했다. 누구나 같은 입력을 확인할 수 있도록 문서 버전, 문서 ID, 정답·오답과 근거를 기록했다. [문서 출처와 질문](../../examples/korean_judge/company_sources.json) · [평가 설정법](../evaluation/research-metrics.md)

## 실제 검색 결과와 점수 대조

한국어 질문 27개를 LangGraph에서 Haystack의 메모리 BM25와 LlamaIndex의 TF-IDF 기반 벡터 검색에 연결했다. 각 검색기에 기본 전처리와 Kiwi 전처리를 적용해 총 108개 요청을 저장했다. 문항마다 지정한 기준 문서는 1개다. [프레임워크 연결 및 순위 검증 코드](../../tests/integration/company_korean_frameworks.py)

| 검색 방식 | 1위에서 기준 문서를 찾은 질문 | 상위 2개에서 찾은 질문 |
| --- | ---: | ---: |
| Haystack 기본 | 24/27 | 24/27 |
| Haystack + Kiwi | 23/27 | 26/27 |
| LlamaIndex 기본 | 19/27 | 23/27 |
| LlamaIndex + Kiwi | 26/27 | 27/27 |

각 요청의 원래 검색 순서로 계산한 Recall@1, Recall@2, RR@2, nDCG@2와 저장된 점수 432개를 대조했다. 432개가 모두 일치했다. 동일한 요청을 Ragas 0.4.4의 `SingleTurnSample`로 변환해 `IDBasedContextRecall`로 다시 계산한 Recall 216개도 모두 일치했다. RAGANG은 ir_measures 0.4.3과 pytrec-eval-terrier 0.5.11을 사용했다. Ragas의 해당 호출은 0.4.4에서 지원 중단 예정 API이므로 도구 버전을 바꾸면 재검증해야 한다.

## 질문의 항목을 실제로 다뤘는지

회사 문서에 답이 있는 질문 두 개를 한 쌍으로 정했다. 검색 자료에는 두 근거를 모두 주거나 첫 근거만 줬다. 답변에는 첫 질문의 정답이나 둘째 질문의 오답만 넣었다. 둘째 질문의 오답도 그 질문에 구체적으로 대답했으므로 답변에서 다룬 항목으로 표시하는 것이 맞다. 평가기는 검색 자료와 답변을 별도로 봤다. Qwen2.5 3B Instruct Q4_K_M에 확인 항목을 고정해 각 판단과 사전에 정한 라벨을 대조했다.

| 질문 묶음 | 자료에서 항목을 찾은 판정 일치 | 답변이 항목을 다뤘는지 판정 일치 |
| --- | ---: | ---: |
| 구현 중 확인한 3쌍(토스페이먼츠·포트원·부트페이) | 12/12 | 8/12 |
| 구현에 쓰지 않은 3쌍(채널톡·네이버·엘그라운드) | 7/12 | 8/12 |

두 번째 묶음에서 판정기는 문서에 있는 항목 5개와 답변이 다룬 항목 4개를 놓쳤다. 24개 항목은 모두 형식에 맞게 측정됐다. 모델이 고른 번호로 원문을 그대로 보여줄 수 있어도, 실제로 관련 있는 문장을 골랐는지는 틀릴 수 있다. 질문 분해 초안에서도 같은 요구를 반복하거나 조건을 빠뜨린 사례가 있었다. 배포 간 비교에는 사람이 확인한 항목을 사용했다. [재현 코드와 질문 ID](../../examples/korean_judge/check_coverage.py)

## 생성 답변을 고정하고 판정 모델만 교체한 결과

같은 세 쌍의 질문과 문서, 답변, 확인 항목을 그대로 두고 판정 모델만 Qwen2.5 3B에서 7B로 바꿨다. 아래 표의 분자는 판정이 사전에 정한 항목 라벨과 일치한 개수다. 두 모델 모두 24개 항목 전부를 측정했다.

| 구현에 쓰지 않은 세 쌍 | 검색 근거 판정 일치 | 답변이 다룬 항목 판정 일치 |
| --- | ---: | ---: |
| Qwen2.5 3B | 7/12 | 8/12 |
| Qwen2.5 7B | 12/12 | 11/12 |

별도로 `channel-timeout`, `naver-token`, `roout-return-cost`의 원래 질문과 근거 문서에 기준 정답 한 개와 의도적으로 틀린 답 한 개를 각각 넣었다. 여섯 답변을 동일한 `ko-pilot-v1` 주장 근거 지침으로 채점했다. 아래 표에서 통과는 답변의 모든 주장이 근거에 맞는다고 판정했다는 뜻이다.

| 판정 모델 | 정답인데 차단 | 오답인데 통과 |
| --- | ---: | ---: |
| Qwen2.5 3B | 1/3 | 1/3 |
| Qwen2.5 7B | 0/3 | 2/3 |

7B는 네이버 토큰 관련 정답을 받아들였지만, 잘못된 반품비 안내도 추가로 통과시켰다. 제공한 답변은 모두 같았으므로 이 차이는 판정 과정에서 발생했다. 세 문항에서 관찰한 이 결과로 운영 트래픽의 오류율이나 두 모델의 일반적인 우열을 추정하기는 어렵다. 7B의 Docker 태그는 `ai/qwen2.5:7B-Q4_K_M`, GGUF SHA-256은 `7848e617403f9c800ec80c974126803ec949388869dcd3d6ff6e886de0576b9b`이다. [모델 배포](https://hub.docker.com/r/ai/qwen2.5) · [근거 판정 지침](KOREAN_GROUNDING_TRIAL.md)

## 다회차와 외부 판정 도구

- 공개 결제 문서와 “결과를 받으면 끝인가요?”를 고정하고, 앞선 대화만 결제 요청 또는 재고 발주로 바꿨다. 3B 판정기는 발주 질문에 문서가 부족한 것은 찾았고, 결제 질문에 충분한 근거도 부족하다고 잘못 판단했다. 실제 기록에서 보류한 두 답변은 모두 보류로 인식했다.
- RAGChecker 0.1.9에 같은 한국어 요청과 독립 기준 답변을 넘겼다. 공식 주장 추출기와 근거 검사기를 로컬 3B 모델로 실행했다. 토스페이먼츠 승인 질문의 정답·오답의 faithfulness는 1과 0, 포트원 취소 질문의 정답·오답은 1과 0.5였다. 마지막 오답에서 모델이 추출한 주장 두 개 중 한 개를 지지한다고 봤다. 한 개의 잘못된 안내가 고객의 결정을 바꿀 수 있는 업무에서는 주장별 기록과 업무 기준을 같이 읽어야 한다. [RAGChecker](https://github.com/amazon-science/RAGChecker)

## 재현

이 저장소에서 `pip install -e '.[ir,ko]'`로 설치하고, 사례에 사용한 문서와 질문을 고정한다. 프레임워크 패키지 버전과 명령은 [실제 검색기 검증 환경](OBSERVED_RAG_RELEASE.md)에 있다. 항목 판정에는 공개 Qwen2.5 Instruct, Q4_K_M, llama.cpp b13171, CPU 4스레드, 문맥 4096, temperature 0, seed 0을 썼다. [3B 모델 파일과 실행 설정](KOREAN_JUDGE_CALIBRATION.md)

```bash
HAYSTACK_TELEMETRY_ENABLED=false python tests/integration/company_korean_frameworks.py ./company-ranks
python examples/korean_judge/check_coverage.py --endpoint http://127.0.0.1:8080/v1 --model my-local-model
```

같은 여섯 답변으로 근거 판정을 다시 실행하려면 공개 자료에서 아래 행을 추려 사용한다. 두 모델의 OpenAI 호환 서버 주소와 실행 모델명을 각각 지정한다.

```bash
python examples/korean_judge/export_company_cases.py | jq -c 'select((.case_id == "channel-timeout" or .case_id == "naver-token" or .case_id == "roout-return-cost") and .answerable and (.answer_correct != null))' > fixed-answers.jsonl
ragang calibrate fixed-answers.jsonl --endpoint http://127.0.0.1:8080/v1 --model my-local-model --grounding-rubric ko-pilot-v1 --case-ids
```
