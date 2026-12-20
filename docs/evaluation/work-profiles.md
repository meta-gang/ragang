# Work profiles / 업무 평가 프로필

Use **Language** in the dashboard navigation to switch among 12 languages, including Korean,
English, Chinese and Japanese. Built-in profile names and checks are translated; a custom profile
shows its English text in languages other than Korean and English.
Questions, answers, technical IDs, and source text keep their original wording.

**Work profile** shows checks for retrieval, answer generation, and the final outcome.
The built-in catalog covers general knowledge and 15 common work areas, including
customer support, manufacturing, healthcare, and public services. These are starter
checks. Your team defines the approved sources, expected decisions, and applicable policy.

General metrics keep their original units. A word overlap score of zero can be
correct when a useful document uses different words. Stage cards show a pass rate
when the run contains work-profile decisions. See [the metric catalog](metrics.md).

## Record a decision

Add a `ProfileCheck` where the relevant module or grader returns a boolean. Use an
observable fact such as a matched document ID, the policy date, or a reviewed decision.
Omit the output if the check cannot determine a result.

```python
from ragang.metrics.profiles import ProfileCheck

approved = ProfileCheck(
    ["ret.approved_runbook"], "it_operations", "approved_runbook",
    rubric_version="incident-policy-2026.1",
)
```

Attach the metric to a module that can access the referenced output. Set
`approved_runbook` to true or false after checking the environment and approved
document version. A refusal or handoff can be the correct final outcome. Record that
decision through an end-to-end check. Update the rubric version when the rule or
grader changes. Keep source text, user details, and credentials out of profiles.

Try the offline example:

```bash
cd examples/profile_demo
ragang run -F profile_demo -Q custom/operations.txt
ragang show -F profile_demo
```

Select **IT and operations**. The staging question passes each check. The production
question fails the search check, skips the recovery steps, and passes the handoff.

## Adapt the profile to your workplace

Place `evaluation_profiles.json` next to `manager.py`. Use a new profile ID. The
example below defines one check. Add checks to other stages as your policy requires.

```json
{
  "profiles": [{
    "id": "warehouse_a",
    "version": "1",
    "name": {"en": "Warehouse A", "ko": "창고 A"},
    "criteria": [{
      "id": "registered_handoff",
      "stage": "end_to_end",
      "label": {"en": "Was the handoff recorded?", "ko": "인계를 기록했나요?"},
      "critical": true
    }]
  }]
}
```

Use `project_root=Path(__file__).resolve().parent` when creating the custom check.
Stages are `retriever`, `generator`, and `end_to_end`. Use one producer per question and
criterion. If the same producer retries, its last recorded attempt counts, even if
it returned no score.

## Understand the card

At each stage, a question passes when all its checks pass. A recorded failure
marks that question failed. A question with an incomplete decision and no failure
stays unscored. The headline is the share of passed questions among those with a
stage decision. The card lists unscored questions separately. Profile and rule
versions are kept separate. The critical line flags failures and missing decisions.

Before applying a profile as a release policy, have a domain reviewer label real
questions across common work types and edge cases. Include paraphrases, old and
conflicting documents, multiple required sources, restricted access, and valid
handoffs. Review cases where similarity and the work decision disagree. Set release
thresholds and coverage requirements from that benchmark.

## Reading measurement status

A measured zero is included in the metric's own scale. For binary checks it means
the criterion was not met. An unmeasured check has no usable observation (for
example, insufficient input). A measurement failure records an evaluator or
data error. Both have no numeric score and are excluded from the pass-rate
denominator. Open the metric details for the recorded reason.

Too few samples and rankings with no variation are unmeasured. An unusable
embedding or an unreadable judge response is a measurement failure. A recorded
failure excludes the score from release comparisons even if an older result
also contains a number.

When a run records one matching profile, the dashboard selects it automatically.
ACS measures absolute cosine similarity and RDA measures the spread of retrieved
document vectors. Their score charts are available under **Show experimental metric
scores**. All recorded attempts still contribute to evaluator coverage.

## 단위가 있는 정책값 비교

모델이 단위를 바꾸어 답해도 값이 맞는지 확인하려면 `pip install 'ragang[units]'`로 Pint를 설치한다. 프로젝트의 `evaluation_profiles.json`에 기간 안내 기준을 등록한 뒤, `metrics.py`에서 해당 기준에 연결한다. 예를 들어 부트페이 백엔드 문서에 명시된 액세스 토큰 수명은 30분이다. [부트페이 Python SDK 문서](https://github.com/bootpay/backend-python/blob/c32873db6108ed62a82df62ebe1703401d301798/README.md#L92)

```python
from pathlib import Path
from ragang.metrics.quantities import ExactQuantityCheck

def metrics():
    return [ExactQuantityCheck(
        ["observed.gen"], "api_support", "duration",
        expected="30분", rubric_version="bootpay-c32873d",
        project_root=Path(__file__).resolve().parent,
    )]
```

이 예시는 답변 형식을 숫자와 단위 하나로 정한 요청에 사용한다. `1,800초`는 충족, `30초`는 미충족, `30분 또는 90분`은 미평가다. 구조화된 RAG에서는 `observed.gen` 대신 서비스가 추출한 단일 필드를 연결할 수 있다. 기간은 고정 길이를 사용하므로 영업일과 달력상의 한 달은 미평가다. 데이터 크기는 `MB`와 `MiB`를 구분하고 관행에 따라 뜻이 달라질 수 있는 `KB`는 미평가로 둔다. 정책이나 단위 관례가 바뀌면 기준 버전을 갱신한다. 이 판정은 연결한 필드 하나에 적용된다. [Pint의 단위 변환](https://pint.readthedocs.io/en/stable/getting/tutorial.html)

프로젝트에 같은 이름의 기준을 등록하는 파일과 실제 모델에 같은 답을 넣는 예제를 함께 제공한다. [업무 기준 파일](../../examples/korean_judge/evaluation_profiles.json) · [단위 판정 실험](../../examples/korean_judge/quantity_guard.py)

## Dashboard build

The packaged dashboard was built from `meta-gang/RAG-APP-UI` commit
`169fbf2a1670df9a0f2b0b0100d08295b6cf1111` using Node 26.7.0 and npm 11.19.0.
The backend packaging manifest lists all 12 emitted files.
