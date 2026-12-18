# 페르소나 edge case 점검과 지표 계산 검증 (2026-12-18)

신입 개발자, 운영 엔지니어, 대시보드 사용자, 평가 연구자, 대용량 운영자 다섯 사람의 사용 방식으로 CLI와 대시보드를 다시 점검했다. 찾은 문제 11개를 고치고, 모든 내장 지표의 점수를 따로 계산한 값과 대조했다.

## 고친 문제

| 문제 | 고친 뒤 |
| --- | --- |
| 기존 프로젝트에 `ragang init`을 다시 실행하면 `manager.py`, `settings.py`가 경고 없이 템플릿으로 바뀜 | 내용이 다른 파일 목록을 보여 주고 아무것도 복사하지 않음. `--force`로만 교체 |
| `calibrate --output`의 폴더가 없으면 판정을 모두 끝낸 뒤 traceback으로 끝나 결과가 사라짐 | 판정 전에 입력 파일과 출력 위치를 확인 |
| 실시간 수집 중 대시보드가 새 요청마다 기록 전체를 다시 보냄(3,000건 기록에서 매번 27MB, 탭 하나가 20초에 383MB) | 새 실행, 늘어난 실행의 새 요청, 지운 실행만 `partial` 메시지로 보냄. 같은 측정에서 첫 전체 전송 뒤에는 요청당 약 2.7KB |
| CP949 질문 파일은 traceback, UTF-8 BOM은 첫 질문에 남거나 줄이 거절됨 | BOM은 무시하고, UTF-8이 아니면 저장 방법을 안내 |
| 판정 서버 주소 앞뒤 공백 때문에 연결 실패나 `/v1%20/...` 요청 | 공백, 끝의 `/`, 붙여 넣은 `/chat/completions`를 지움 |
| 재평가 뒤 `ragang compare` 기본 비교가 원본과 같은 답변의 재평가본을 비교하고, 기록이 없는 지표를 "미평가"로 표시 | 같은 답변의 재평가본은 기본 기준에서 건너뛰고 안내. "이 지표 기록 없음"을 따로 셈 |
| calibrate가 모르는 라벨 필드(`answer_corect` 같은 오타)를 조용히 무시 | 필드 이름을 알려 줌 |
| 흔한 CLI 실수와 Ctrl+C에 traceback | 한 줄 오류와 종료 코드 1, Ctrl+C는 130. `RAGANG_DEBUG=1`이면 traceback |
| 대시보드 설정 저장 오류의 예시 주소가 `http:/[PATH]`로 잘림 | 예시 주소를 그대로 보여 줌 |
| 재평가 중 기록 삭제가 10초 기다린 뒤 거절 | 이 대시보드가 재평가 중이면 바로 거절 |
| `release`가 `"v1 "`이면 `"v1"`과 똑같이 보이는 다른 실행이 생김 | 앞뒤 공백을 지움 |

회귀 테스트는 `tests/test_persona_edge_cases.py`(20개)와 `frontend/tests/run-history.test.cjs`에 있다.

## 지표 계산 검증

각 지표의 문서(`docs/evaluation/metrics.md`)에 적힌 식을 따로 구현해 RAGANG 결과와 비교했다. 오차 한계는 상대 1e-9(KSG, RMAS는 1e-7)이다. 불일치는 0건이다.

| 대상 | 방법 | 사례 수 |
| --- | --- | --- |
| 임베딩 지표 17종: Cosine, Euclidean, Manhattan, GECE, NRR, ECSE, Diversity, PCSV, ACS, ACSV, RDA, KSG 상호정보량, RMAS, AQS, E2E 일관성 2종, Kendall τ | 차원 2~11, 문서 2~8개의 무작위 벡터. KSG는 정의대로 전수 계산, τ는 SciPy | 300회씩 |
| 어휘 지표 4종: Jaccard, Query Term Coverage, Keyword Matching, Precision(token) | 공백 분석기에서 집합 연산으로 계산. kiwi 분석기는 한국어 예문을 손으로 계산해 확인 | 300회씩 |
| 판정 지표 11종: Y/N, 점수형, 모순 없음, 환각, Single Call, Hybrid 근거성, E2E Y/N·점수형 관련성, 회피, 문맥 충분성, 하위 질문 커버리지 | 주장마다 정해 둔 판정을 돌려주는 가짜 판정기. 기대 점수는 판정 비율로 계산 | 200회씩 |
| 역질문 관련성 | 고정 임베딩으로 코사인 평균 계산 | 1회 |
| 순위 지표: Recall@k, RR@k, nDCG@k(trec_eval 선형 이득) | 등급 0~3의 무작위 qrels | 858회 |
| Ragas ID Recall·Precision, Exact Match, String Presence | 집합·문자열 비교 | 600회 |
| Ragas Faithfulness, Context Recall | 문장마다 정해 둔 판정을 돌려주는 가짜 판정기 | 120회 |
| `ragang calibrate` 집계 | 사람 라벨을 일부 뒤집은 판정기로 오판 건수를 따로 셈 | 30개 라벨 |

참고: 판정기가 `Groundedness: **Grounded**`처럼 굵은 글씨로 답하면 해당 지표는 점수를 만들지 않고 미평가로 남는다. 틀린 점수가 아니라 측정 누락이므로 고치지 않았다(판정 형식을 넓히면 지표 버전을 올려야 한다).

## 실제 실행 확인

- 고친 CLI 경로를 모두 다시 실행해 traceback 없이 안내가 나오는지 확인했다.
- `ragang show --history-only`와 Chrome에서, 수집 중인 요청이 화면에 바로 늘어나고(5건 → 12건), 새 배포 실행이 추가되고, CLI로 지운 실행이 화면에서 빠지는 것을 확인했다. 콘솔 오류는 없었다.
- Python 테스트 371개(선택 의존성 4개 skip), UI 테스트 133개, 타입 검사를 통과했다.
