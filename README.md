# RAGANG

RAGANG은 **내 RAG가 어떤 문서를 찾았고 그 문서로 어떤 답을 만들었는지** 살펴보는 Python 평가 프레임워크입니다. 정답 데이터가 없어도 검색과 답변을 단계별로 측정하고, 문제가 생긴 질문을 근거 문서와 함께 대시보드에서 확인합니다. 정답 데이터가 있으면 정답을 쓰는 지표도 함께 고를 수 있습니다.

[![Python 3.13+](https://img.shields.io/badge/Python-3.13%2B-blue)](https://www.python.org/downloads/) [![License MIT](https://img.shields.io/badge/License-MIT-blue)](https://github.com/meta-gang/ragang/blob/main/LICENSE)

![질문 실행 결과와 지표별 점수 분포를 보여 주는 RAGANG 대시보드](https://raw.githubusercontent.com/meta-gang/ragang/main/docs/images/overview.png)

<sub>이 문서의 화면은 가상의 사내 규정과 질문, 미리 정한 판정 응답으로 만든 예시입니다. 실제 모델의 성능을 나타내지 않습니다.</sub>

[처음 실행하기](#user-content-처음-실행하기) · [사용할 수 있는 기능](#user-content-사용할-수-있는-기능) · [점수 읽는 법](#user-content-점수-읽는-법) · [운영 중인 RAG 연결하기](#user-content-운영-중인-rag-연결하기) · [내 RAG를 모듈로 실행하기](#user-content-내-rag를-모듈로-실행하기)

## 처음 실행하기

Python 3.13 이상이 필요합니다. 기본 설치에는 내장 지표와 대시보드가 들어 있습니다.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install ragang
ragang init my_project
cd my_project
ragang run -F sample_rag -Q custom/queries.txt
ragang show -F sample_rag
```

이미 파일이 있는 폴더에 `ragang init`을 다시 실행하면, 템플릿과 내용이 다른 파일(`manager.py`, `settings.py` 등)이 있을 때 아무것도 복사하지 않고 목록을 보여 줍니다. 템플릿으로 바꾸려면 `--force`를 붙이세요. 예제 프로젝트는 API 키나 외부 모델 없이 로컬에서 실행됩니다. 예제의 답변은 문서에서 발췌한 문장이므로 설치와 화면을 확인하는 용도로 쓰세요. `ragang show`를 실행하면 브라우저에서 `http://127.0.0.1:8080`이 열립니다. Windows의 가상환경 활성화 명령은 `.venv\Scripts\activate`입니다. 소스에서 설치하려면 저장소를 내려받은 폴더에서 `python -m pip install -e .`을 실행합니다.

## 사용할 수 있는 기능

### 평가 지표

| 확인할 내용 | 내장 지표 | 정답 데이터 |
| --- | --- | --- |
| 검색 문서에 질문의 핵심 단어가 있는지 | Query Term Coverage, Keyword Matching, Jaccard | 필요 없음 |
| 질문과 문서의 뜻이 가까운지, 검색 결과가 다양한지 | 코사인 유사도, 임베딩 거리, Diversity | 필요 없음 |
| 찾은 문서만으로 답할 수 있는지 | Context Sufficiency | 필요 없음 |
| 답변의 주장을 문서가 뒷받침하는지 | 주장별 Faithfulness, Answer Context Similarity | 필요 없음 |
| 답변이 질문과 관련 있는지, 답변을 피했는지 | 답변 관련성, Answer Abstention | 필요 없음 |
| 답변의 `[1]` 인용이 그 문장을 실제로 뒷받침하는지 | Citation Support Precision/Recall | 필요 없음 |
| 질문의 세부 항목을 빠짐없이 다뤘는지 | Subquestion Coverage | 질문별 확인 항목 |
| 관련 문서를 위쪽에 찾았는지 | Recall@k, RR@k, nDCG@k | 질문별 관련 문서 |
| 금액·기간 같은 수치가 단위까지 맞는지 | Exact Quantity Check | 기대하는 값 |

임베딩 유사도와 거리 지표에는 임베딩 모델이, 문맥 충분성·주장 근거·답변 회피 같은 지표에는 판정 모델이 필요합니다. 모델은 Ollama, OpenAI, Gemini 어댑터로 연결하거나 직접 만든 어댑터를 씁니다.

- **한국어 어휘 분석:** 어휘 지표는 `환불은`과 `환불`을 같은 단어로 셉니다. `ko`를 설치하면 Kiwi 형태소 분석기를 쓰고, 없으면 조사와 어미를 간단한 규칙으로 떼어 냅니다.
- **여러 언어:** 영어·러시아어·아랍어·힌디어처럼 띄어 쓰는 언어는 추가 설치 없이 단어로 비교합니다. 일본어·중국어·태국어는 `multilingual`을 설치하면 사전으로 단어를 나누고, 없으면 두 글자씩 묶어 비교합니다. [언어별 처리 방법](https://github.com/meta-gang/ragang/blob/main/docs/evaluation/metrics.md#언어별-처리)
- **업무 기준:** 고객 지원, 금융, 제조 등 업무별 기본 프로필에서 시작해 우리 팀의 통과 기준을 등록합니다. [업무 프로필](https://github.com/meta-gang/ragang/blob/main/docs/evaluation/work-profiles.md)
- **사용자 지표:** `CustomMetric`을 상속해 직접 만든 지표를 같은 화면에서 봅니다.

모든 지표의 계산식과 한계는 [지표 목록](https://github.com/meta-gang/ragang/blob/main/docs/evaluation/metrics.md)에 있습니다.

### Ragas와 RAGChecker 지표 선택

대시보드에서 Ragas 지표 6개와 RAGChecker 지표 11개를 고릅니다. 지표마다 답하려는 질문과 필요한 자료가 함께 표시되고, 설치되지 않은 도구에는 설치 명령과 다운로드 용량이 나옵니다.

![Ragas와 RAGChecker 지표, 판정 모델 제공자를 고르는 화면](https://raw.githubusercontent.com/meta-gang/ragang/main/docs/images/evaluator-selection.png)

| 궁금한 점 | 골라 볼 지표 | 필요한 자료 |
| --- | --- | --- |
| 찾아야 할 문서를 놓쳤나요? | Ragas ID Context Recall | 검색한 문서 ID, 정답 문서 ID |
| 찾은 문서 중 정답 문서가 얼마나 되나요? | Ragas ID Context Precision | 검색한 문서 ID, 정답 문서 ID |
| 답변에 정해진 문구가 들어갔나요? | Ragas String Presence | 답변, 기준 문구 |
| 답변의 주장을 문서가 뒷받침하나요? | Ragas 또는 RAGChecker Faithfulness | 질문, 답변, 검색 문서, 판정 모델 |
| 기준 답변의 사실을 빠짐없이 답했나요? | RAGChecker Claim Recall in Answer | 질문, 답변, 기준 답변, 판정 모델 |

**새 요청에 적용**을 누르면 그때부터 들어오는 요청을 선택한 지표로 평가합니다. [지원 지표와 입력 예시](https://github.com/meta-gang/ragang/blob/main/docs/evaluation/research-metrics.md)

### 판정 모델 고르기

Ragas와 RAGChecker의 판정 모델은 네 가지 제공자 중에서 고릅니다.

| 제공자 | 쓰는 곳 | 키 |
| --- | --- | --- |
| `local` (기본값) | 평가 서버에서 실행하는 OpenAI 호환 모델. 판정할 질문과 문서를 외부로 보내지 않습니다. | 필요 없음 |
| `openai` | OpenAI API | `OPENAI_API_KEY` |
| `anthropic` | Anthropic API. `api` 선택 설치가 필요합니다. | `ANTHROPIC_API_KEY` |
| `gemini` | Google Gemini API | `GEMINI_API_KEY` 또는 `GOOGLE_API_KEY` |

API 제공자를 고르면 질문, 답변, 검색 문서가 해당 회사로 전송되고 사용한 만큼 요금이 나옵니다. 키는 환경 변수로 지정하거나 대시보드에 입력합니다. 대시보드에 입력한 키는 실행 중인 프로세스의 메모리에만 있으며 설정 파일과 평가 기록에는 저장되지 않습니다.

**연결 확인**을 누르면 짧은 요청 한 번으로 서버, 모델 이름, 응답 형식을 확인합니다. 문제가 있으면 서버 꺼짐, 잘못된 주소, 없는 모델, 지원하지 않는 요청 형식처럼 원인을 구분해 알려 줍니다. 터미널에서도 같은 확인을 할 수 있습니다.

```bash
ragang judge check --model my-local-model --endpoint http://127.0.0.1:11434/v1
```

**판정 점수는 판정 모델만큼만 믿을 수 있습니다.** 같은 질문과 답변도 모델에 따라 다르게 판정합니다. 파라미터가 수십억 개인 작은 로컬 모델은 근거가 있는 답을 틀렸다고 하거나 틀린 답을 통과시키기 쉽습니다. 사람이 정답을 붙인 질문으로 `ragang calibrate`를 실행해 판정 모델이 얼마나 자주 틀리는지 확인한 뒤 점수를 사용하세요. [판정 모델 고르고 검증하기](https://github.com/meta-gang/ragang/blob/main/docs/evaluation/judge-models.md)

`ragang calibrate --repeat 5`는 같은 판정을 반복해 판정이 흔들리는 비율과 사람 라벨과의 Cohen κ를 보여 줍니다. 여러 판정 모델은 `ragang judge agreement`로 비교하고, 전체 요청 중 무작위로 고른 일부에 사람이 점수를 매겼다면 `ragang judge correct`로 판정 평균을 사람 기준으로 보정한 값과 구간을 얻습니다. [판정 반복·일치도·보정](https://github.com/meta-gang/ragang/blob/main/docs/evaluation/judge-models.md#판정이-얼마나-흔들리는지-판정-모델끼리-얼마나-맞는지)

### 주장별 판정 근거

질문을 고르면 지표별 점수와 평가 상태가 나옵니다. 지표를 펼치면 답변의 주장마다 근거가 있는지, 판정 모델이 왜 그렇게 판단했는지 읽고 검색한 원문과 대조할 수 있습니다.

![답변의 주장 두 개 중 하나는 근거가 있고 하나는 근거가 부족하다고 표시한 화면](https://raw.githubusercontent.com/meta-gang/ragang/main/docs/images/evaluator-results.png)

판정 모델이 매긴 결과에는 다음 안내가 함께 표시됩니다. **"모델이 판정한 결과라 정확하지 않을 수 있어요. 한 번 확인해 주세요. 정확도는 판정 모델의 성능에 따라 달라져요."** 어떤 모델이 판정했는지도 옆에 표시됩니다.

### 저장한 답변 다시 평가하기

서비스에서 기록한 답변은 RAG를 다시 실행하지 않고 다른 지표로 평가할 수 있습니다. 실행과 지표를 고르고 **선택한 실행 평가**를 누르면 저장된 질문·문서·답변을 평가해 별도의 실행으로 남깁니다. 원래 결과는 바뀌지 않습니다. 판정 모델 서버가 꺼져 있거나 API 키가 없으면 기록을 만들지 않고 이유를 알려 줍니다.

### 평가 기록 지우기

대시보드에서 **저장된 평가 기록**을 펼치고 지울 실행의 **X**를 누릅니다. 확인 창에서 한 번 더 눌러야 지워지며, 지운 기록은 되돌릴 수 없습니다. 터미널에서는 목록에서 이름을 확인해 지웁니다.

```bash
ragang history list -F sample_rag
```

```bash
ragang history delete -F sample_rag <목록에 나온 이름>
```

### 실행 비교

검색기나 프롬프트를 바꾸기 전과 후의 실행을 같은 질문끼리 비교합니다. 평가 조건이 같고 양쪽 모두 점수가 있는 질문만 계산에 넣습니다.

![두 배포의 지표별 평균과 차이를 나란히 보여 주는 표](https://raw.githubusercontent.com/meta-gang/ragang/main/docs/images/run-comparison.png)

터미널에서는 점수가 오르거나 내린 질문 수와 차이의 95% 구간까지 확인합니다. 구간이 0을 포함하면 그 차이를 개선이나 악화로 단정하기 어렵습니다. 공통 질문이 너무 적으면 구간을 계산하지 않습니다.

```bash
ragang compare -F sample_rag
```

이 명령은 가장 최근 실행과 그 직전 실행을 비교하므로 저장된 실행이 두 개 이상 있어야 합니다. 가장 최근 실행이 대시보드에서 다른 실행의 답변을 다시 평가한 것이면, 같은 답변을 가진 원본 대신 답변이 다른 그 이전 실행과 비교합니다. `--baseline`과 `--candidate`로 직접 고를 수도 있습니다. 검색 문서를 빼거나 섞거나 다른 문서를 넣어 결과가 얼마나 달라지는지도 시험할 수 있습니다. [검색 변형 실험](https://github.com/meta-gang/ragang/blob/main/docs/evaluation/counterfactual.md)

### 원인 진단

실행 실패, 빈 검색 결과, 반복 실행, 측정 실패처럼 기록에서 확인한 사실과 규칙으로 추정한 원인을 나누어 보여 줍니다. 예를 들어 문서가 부족한데도 답한 질문을 찾아내고 다음에 확인할 일을 제안합니다.

![검색 문맥이 부족한데 답변한 질문과 다음 확인 항목을 보여 주는 진단 화면](https://raw.githubusercontent.com/meta-gang/ragang/main/docs/images/diagnosis.png)

### 그래프 실행과 실시간 검증

선형 흐름뿐 아니라 분기, 병합, 재시도가 있는 RAG를 실행합니다. **실시간 검증**에서 질문을 하나 보내면 지나간 모듈과 실행 횟수, 실패한 단계가 그래프에 표시됩니다. **일괄 평가**에서는 질문 파일을 골라 한 번에 실행합니다.

![두 검색기로 나뉘었다가 합쳐지고 한 번 재시도한 RAG 그래프](https://raw.githubusercontent.com/meta-gang/ragang/main/docs/images/graph-run.png)

`max_steps`로 반복 횟수를 제한하며, 중간에 실패한 실행도 실패 지점까지 기록합니다. [그래프·순환 실행 안내](https://github.com/meta-gang/ragang/blob/main/docs/graph-rag/execution-trace.md)

### 평가 질문 생성

PDF 문서에서 평가용 질문을 만들어 `datas/queries/generated/`에 저장합니다. 저장한 파일은 **일괄 평가**에서 고를 수 있습니다. 기본 설정은 로컬 Ollama 모델을 사용하며 `settings.py`에서 OpenAI나 Gemini로 바꿀 수 있습니다.

```bash
ragang query-gen -D datas/docs -Q generated.json
```

### 화면 언어

왼쪽 메뉴의 **언어**에서 화면 언어를 고릅니다. 🇰🇷 한국어, 🇺🇸 English, 🇨🇳 简体中文, 🇹🇼 繁體中文, 🇯🇵 日本語, 🇪🇸 Español, 🇫🇷 Français, 🇩🇪 Deutsch, 🇧🇷 Português, 🇷🇺 Русский, 🇻🇳 Tiếng Việt, 🇮🇩 Bahasa Indonesia를 지원합니다. 처음 열면 브라우저 언어를 따르고, 지원하지 않는 언어는 영어로 표시합니다. 질문, 답변, 문서는 원래 언어로 표시됩니다. Windows의 일부 브라우저는 국기 이모지 대신 국가 코드 두 글자를 보여 줍니다.

판정 모델이 쓰는 이유와 주장의 언어는 화면 언어와 별개입니다. 판정 모델이 다른 언어로 이유를 쓴다면 지표에 `reason_language="ko"`처럼 언어를 지정하세요. [판정 이유 언어 고정하기](docs/evaluation/judge-models.md#판정-이유-언어-고정하기)

![영어로 전환한 RAGANG 대시보드](https://raw.githubusercontent.com/meta-gang/ragang/main/docs/images/language-english.png)

### 선택 설치

필요한 기능만 추가로 설치합니다. 여러 개는 쉼표로 잇고, 소스에서 설치했다면 `-e ".[ragas,ko]"`처럼 씁니다. 설치한 뒤에는 실행 중인 대시보드와 평가기를 다시 시작하세요.

```bash
python -m pip install "ragang[ragas,ko]"
```

설치하지 않은 기능의 지표를 `manager.py`나 `--metrics` 파일에서 쓰면 명령이 오류 한 줄과 설치할 이름을 보여 주고 종료 코드 1로 끝납니다. 대시보드에서 설치하지 않은 Ragas·RAGChecker 지표를 골라 **선택한 실행 평가**를 누르면 설치 명령을 보여 주고 실행을 만들지 않습니다.

| 이름 | 추가되는 기능 | 추가 다운로드 |
| --- | --- | --- |
| `ko` | Kiwi 한국어 형태소 분석 | 약 0.10 GB |
| `multilingual` | `ko`에 일본어(SudachiPy), 중국어·태국어·라오어·크메르어·버마어(ICU) 단어 분리 추가 | 약 0.19 GB |
| `ragas` | Ragas 지표. Ragas의 사용 통계 전송은 꺼져 있습니다. | 약 0.11 GB |
| `ragchecker` | RAGChecker 지표. PyTorch와 NVIDIA CUDA 라이브러리를 포함합니다. | 약 3.2 GB |
| `api` | Anthropic 판정 모델용 SDK | 0.01 GB 미만 |
| `units` | 단위가 있는 수치 비교 | 0.01 GB 미만 |
| `ir` | Recall@k, RR@k, nDCG@k | 0.01 GB 미만 |

기본 설치는 약 0.18 GB를 내려받습니다. 용량은 Linux x86_64와 Python 3.13 기준이며, 설치 후 디스크 사용량은 더 큽니다.

## 점수 읽는 법

| 표시 | 뜻 |
| --- | --- |
| **0점** | 계산을 마친 유효한 점수입니다. 정답 문서 재현율 0은 정답 문서를 하나도 찾지 못했다는 뜻이고, 환각 비율 0은 근거 없는 주장을 찾지 못했다는 뜻입니다. |
| **미평가** | 기준 답변이나 검색 문서처럼 계산에 필요한 자료가 부족합니다. |
| **측정 실패** | 모델 연결이나 판정 응답에 문제가 있어 점수를 쓸 수 없습니다. 지표를 펼치면 원인과 다음에 할 일이 나옵니다. |

미평가와 측정 실패는 평균에서 빠집니다. 지표마다 단위와 좋은 방향이 다르므로 RAGANG은 여러 지표를 하나의 종합 점수로 합치지 않습니다. 평가 완료 비율도 정답률이 아닙니다. 판정 모델이 매긴 점수는 모델을 바꾸면 달라지므로 같은 모델로 평가한 실행끼리 비교하세요. [평가 기준](https://github.com/meta-gang/ragang/blob/main/docs/evaluation/EVALUATION.md)

## 운영 중인 RAG 연결하기

LangGraph, Haystack, LlamaIndex 또는 직접 만든 서비스에서 최종 답변을 내보내는 곳에 기록 코드를 한 번 넣습니다. `append_observation`은 로컬 파일에 요청을 추가하고, 평가는 별도의 RAGANG 프로세스가 맡습니다.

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

평가 프로젝트 폴더에서 두 명령을 각각 다른 터미널에 실행합니다. 첫 번째는 새 요청을 계속 평가하고, 두 번째는 저장한 결과를 보여 줍니다. 판정 모델 서버가 꺼지면 첫 번째 명령은 기다렸다가 서버가 돌아온 뒤 이어서 평가합니다.

```bash
ragang observe -F support --input requests.jsonl --follow
```

```bash
ragang show -F support --history-only
```

`reference`(기준 답변)와 `reference_ids`(정답 문서 ID)는 자료가 있을 때만 넣으세요. 앞선 대화가 있는 질문, 실패한 요청, 평가 지표 설정은 [외부 RAG 연동 안내](https://github.com/meta-gang/ragang/blob/main/docs/evaluation/external-requests.md)에 있습니다.

## 내 RAG를 모듈로 실행하기

RAGANG에서 직접 실행할 RAG는 프로젝트의 `manager.py`에 모듈로 등록합니다. 아래 예제에서 문서와 답변을 만드는 부분을 자신의 검색기와 생성기 호출로 바꾸세요.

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

단계를 나눌 때는 `Linker("retrieval")`처럼 이전 모듈을 연결합니다. 지표의 `"retrieval.ret_docs"`는 해당 모듈이 반환한 값의 이름을 가리킵니다. 동기식 모델이나 DB 호출은 `asyncio.to_thread()`로 감싸면 화면 갱신이 멈추지 않습니다. 분기와 재시도가 있는 예제는 [복합 그래프 예제](https://github.com/meta-gang/ragang/blob/main/examples/advanced_graph_demo/README.md)를 참고하세요.

질문, 검색 문서, 답변은 프로젝트의 `history/`에 저장됩니다. 민감한 자료가 있으면 접근 권한을 정하고 Git에 올리지 마세요.

## 저장소 구성

| 경로 | 내용 |
| --- | --- |
| `ragang/` | Python 패키지: 실행 엔진, 지표, CLI, 로컬 서버 |
| `ragang/web/` | 빌드된 대시보드. 직접 수정하지 않습니다. |
| `frontend/` | 대시보드의 React·TypeScript 소스 |
| `examples/` | 로컬 실행, 복합 그래프, 업무 프로필, 외부 RAG 연동 예제 |
| `tests/` | Python 테스트 |
| `docs/` | 지표, 평가 기준, 개발 문서 |

대시보드를 수정하려면 `frontend/`에서 검사하고 빌드합니다. 결과는 `frontend/dist/`에 생기며, `ragang/web/`에 설치하는 순서는 [배포 절차](https://github.com/meta-gang/ragang/blob/main/docs/development/RELEASE.md)를 따릅니다.

```bash
cd frontend
npm ci
npm test
npm run typecheck
npm run build
```

Python 테스트는 저장소 폴더에서 `python -m unittest discover -s tests`로 실행합니다. [개발 안내](https://github.com/meta-gang/ragang/blob/main/docs/development/DEVELOPMENT.md) · [구조](https://github.com/meta-gang/ragang/blob/main/docs/architecture/overview.md) · [전체 문서](https://github.com/meta-gang/ragang/blob/main/docs/README.md)
