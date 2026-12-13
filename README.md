# RAGANG

RAGANG은 **내 RAG가 어떤 문서를 찾았고 그 문서로 어떤 답을 만들었는지** 살펴보는 Python 평가 프레임워크입니다. 검색기를 바꾸거나 프롬프트를 고친 뒤 같은 질문을 다시 실행하면, 어느 질문이 좋아졌고 어디서 문제가 생겼는지 대시보드에서 확인할 수 있습니다.

[![Python 3.13+](https://img.shields.io/badge/Python-3.13%2B-blue)](https://www.python.org/downloads/) [![License MIT](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

## 대시보드 둘러보기

| 화면 | 여기서 할 수 있는 일 |
| --- | --- |
| <img src="docs/images/evaluator-selection.png" alt="Ragas와 RAGChecker 지표를 고르는 화면" width="420"> | **평가할 항목 고르기** · 각 지표 옆에서 답하려는 질문과 필요한 자료를 읽고, 이 흐름의 새 요청에 적용합니다. |
| <img src="docs/images/evaluator-results.png" alt="한국어 질문에서 계산된 지표별 점수와 측정 상태" width="420"> | **결과 읽기** · 질문을 고르면 지표별 점수와 평가 상태가 보입니다. 주장별 근거가 있는 지표는 이름을 펼쳐 검색 원문과 대조할 수 있습니다. |
| <img src="docs/validation/images/redesign-2026/graph-overview.png" alt="모듈과 분기 사이의 연결을 나타낸 RAG 그래프" width="420"> | **실행 경로 따라가기** · RAGANG 모듈로 구성한 그래프에서 검색, 생성, 재시도가 어떤 순서로 일어났는지 확인합니다. |

## 처음 실행하기

Python 3.13 이상을 사용합니다. 기본 설치에는 내장 지표와 대시보드가 들어 있고, 다운로드는 약 0.18 GB입니다.

```bash
git clone https://github.com/meta-gang/ragang.git
cd ragang
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
ragang init my_project
cd my_project
ragang run -F sample_rag -Q custom/queries.txt
ragang show -F sample_rag
```

예제 프로젝트는 기본 설정으로 로컬에서 실행됩니다. 터미널에 표시되는 주소를 열어 **평가 결과**로 이동하세요. Windows의 가상환경 활성화 명령은 `.venv\Scripts\activate`입니다.

### 필요할 때만 추가로 설치하기

아래 항목은 선택 설치입니다. 저장소 폴더에서 `python -m pip install -e ".[이름]"`으로 설치하고, 여러 개는 `".[ragas,api]"`처럼 쉼표로 이어 씁니다. 용량은 기본 설치에 더해 내려받는 양입니다(Linux x86_64, Python 3.13에서 2026-12-13에 측정). 실제 디스크 사용량은 압축이 풀리면서 더 커집니다.

| 이름 | 추가되는 기능 | 추가 다운로드 |
| --- | --- | --- |
| `ko` | 한국어 어휘 지표에서 조사와 어미 분리(Kiwi) | 약 0.10 GB |
| `ragas` | Ragas 지표 6개. Ragas의 사용 통계 전송은 RAGANG이 꺼 둡니다. | 약 0.11 GB |
| `ragchecker` | RAGChecker 지표 11개. PyTorch와 NVIDIA CUDA 라이브러리(약 3.0 GB)가 함께 설치됩니다. | 약 3.2 GB |
| `api` | Claude(Anthropic API) 판정 모델용 공식 SDK. OpenAI·Gemini 판정에는 추가 설치가 필요 없습니다. | 0.01 GB 미만 |
| `units`, `ir` | 수량 단위 비교(Pint), 순위 지표(ir-measures) | 각각 0.01 GB 미만 |

## 어떤 지표부터 고를까요?

**평가 결과 → Ragas · RAGChecker 지표 선택**을 여세요. 선택한 지표는 **새 요청에 적용**을 누른 시점부터 흐름별로 저장됩니다. 이미 받아 둔 답변은 실행을 고르고 **선택한 실행 평가**를 누르세요. 기존 질문·문서·답변으로 별도의 평가 기록을 만듭니다.

| 궁금한 점 | 골라 볼 지표 | 필요한 자료 |
| --- | --- | --- |
| 찾아야 할 문서를 놓쳤나요? | Ragas ID Context Recall | 검색한 문서 ID, 질문별 정답 문서 ID |
| 찾은 문서 중 쓸모 있는 문서가 얼마나 되나요? | Ragas ID Context Precision | 검색한 문서 ID, 질문별 정답 문서 ID |
| 답변에 정해진 문구가 들어갔나요? | Ragas String Presence | 실제 답변, 기준 문구 |
| 답변의 주장을 문서가 뒷받침하나요? | Ragas Faithfulness 또는 RAGChecker Faithfulness | 질문, 답변, 검색 문서, 판정 모델 |
| 기준 답변에 담긴 사실을 빠짐없이 답했나요? | RAGChecker Claim Recall in Answer | 질문, 답변, 독립적으로 작성한 기준 답변, 판정 모델 |

판정 모델이 필요한 항목에는 **판정 모델** 표시가 있습니다. ID와 문자열을 비교하는 Ragas 지표 4개는 모델 없이 계산할 수 있습니다. 판정 모델은 네 가지 중에서 고릅니다.

| 제공자(`provider`) | 쓰는 곳 | 키 |
| --- | --- | --- |
| `local` (기본값) | 평가 서버의 OpenAI 호환 로컬 모델. 외부로 데이터가 나가지 않아 사내(온프레미스) 환경에 맞습니다. | 필요 없음 |
| `openai` | OpenAI API | `OPENAI_API_KEY` |
| `anthropic` | Anthropic API(Claude). 추천 모델은 `claude-opus-5-5`입니다. `api` 선택 설치가 필요합니다. | `ANTHROPIC_API_KEY`, 또는 `ant auth login` |
| `gemini` | Google Gemini API | `GEMINI_API_KEY` 또는 `GOOGLE_API_KEY` |

API 모델은 사용한 만큼 요금이 나오므로 키는 사용자가 직접 넣습니다. 환경 변수로 지정하거나, 대시보드가 보내는 `set-judge-key` 메시지로 실행 중인 프로세스 메모리에만 둡니다. 키는 선택 설정 파일, 실행 기록, 점수의 출처 정보 어디에도 저장되지 않습니다. 모델 이름은 각 제공자에서 쓰는 이름을 그대로 입력하세요.

판정 모델이 매긴 점수와 주장별 판정 옆에는 다음 안내가 함께 표시됩니다. **"모델이 판정한 결과라 정확하지 않을 수 있어요. 한 번 확인해 주세요."** 판정 모델이 틀린 답을 통과시킬 수 있으니, 중요한 결과는 표시된 근거 문장과 함께 확인하세요. [지원 지표와 입력 예시](docs/evaluation/research-metrics.md)

점수가 **0**이면 계산을 마쳤고 해당 항목을 충족하지 못했거나 측정한 현상이 없었다는 뜻입니다. 예를 들어 정답 문서 재현율 0은 정답 문서를 하나도 찾지 못했다는 뜻이고, 환각 비율 0은 판정 모델이 근거 없는 주장을 찾지 못했다는 뜻입니다. **미평가**는 기준 답변처럼 필요한 자료가 부족한 경우입니다. **측정 실패**는 모델 연결이나 판정 응답에 문제가 생긴 경우입니다. 두 상태 모두 점수 칸에 `—`가 표시됩니다.

## 이미 운영 중인 RAG 연결하기

LangGraph, Haystack, LlamaIndex 또는 자체 서비스의 최종 응답 처리 지점에서 질문·답변·검색 문서를 한 번 기록하세요. `append_observation`은 로컬 파일에 요청을 추가합니다. 평가는 별도의 RAGANG 프로세스가 맡습니다.

```python
from ragang.observations import append_observation

append_observation(
    "requests.jsonl",
    request_id="support-001",
    release="support-v2",
    query="출장 식비 한도는 얼마인가요?",
    answer="하루 5만 원입니다.",
    documents=[{"source_id": "travel", "text": "출장 식비는 하루 5만 원까지입니다."}],
    reference_ids=["travel"],
    reference="하루 5만 원입니다.",
)
```

같은 프로젝트 폴더에서 두 명령을 각각 다른 터미널에 실행하세요. 첫 번째는 새 요청을 계속 평가하고, 두 번째는 저장한 결과를 보여줍니다. 기준 답변이나 정답 문서 ID는 해당 자료가 있을 때만 기록하세요. [외부 RAG 연동과 재시도](docs/evaluation/external-requests.md)

```bash
ragang observe -F support --input requests.jsonl --follow
ragang show -F support --history-only
```

## 내 RAG를 모듈로 실행하기

직접 실행하는 RAG는 프로젝트의 `manager.py`에 모듈을 등록합니다. 아래 예제의 검색 문서와 답변을 만드는 부분을 자신의 검색기·생성기 호출로 바꿔 보세요.

<!-- executable-example: minimal-manager -->
```python
from ragang.container import RAGContainer
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.modules.custom import CustomModule


class MyRAG(CustomModule):
    async def execute(self, query: str):
        documents = ["RAGANG은 정답표 없이 RAG를 평가하고 실행 실패를 진단합니다."]
        answer = documents[0]  # 자신의 로컬 모델 호출로 교체
        return {"query": query, "ret_docs": documents, "gen": answer}


def containers():
    return [RAGContainer(
        flow_id="my_rag",
        modules=[MyRAG(
            "rag", is_starter=True,
            metrics=[JaccardSimilarityMetric(["rag.query", "rag.ret_docs"])],
        )],
        max_steps=30,
    )]
```

```bash
ragang run -F my_rag -Q custom/queries.txt
ragang show -F my_rag
```

예제의 Jaccard 지표는 질문과 문서에 공통으로 나오는 단어의 비율을 측정합니다. 답변에 근거가 있는지 확인하려면 Faithfulness를 함께 선택하세요. [지표별 입력·단위와 해석](docs/evaluation/metrics.md)

단계를 나눌 때는 `Linker("retrieval")`처럼 이전 모듈을 연결합니다. Metric의 `"retrieval.ret_docs"`는 해당 모듈 출력의 키를 참조합니다. 동기식 모델·DB 호출은 `asyncio.to_thread()` 또는 비동기 어댑터로 연결해 화면 갱신을 막지 않게 하세요.

## 그래프와 실행 비교

여러 검색기를 병렬로 실행하거나 답변 검증 후 다시 검색하는 RAG는 모듈, 의존성, 종료 조건으로 구성합니다. 그래프 화면에서 실제로 지난 경로를 살펴보고 질문 상세에서 각 반복의 검색 문서와 답변을 대조하세요. [그래프·순환 실행 안내](docs/graph-rag/execution-trace.md)

같은 질문과 지표로 두 실행을 비교하면 검색 변화와 생성 변화를 따로 살펴볼 수 있습니다. 주장별 결과는 판정 모델의 판단이므로 중요한 오류는 표시된 원문과 함께 확인하세요. [지표별 식과 해석](docs/evaluation/metrics.md) · [평가 계약](docs/evaluation/EVALUATION.md) · [전체 문서](docs/README.md)
