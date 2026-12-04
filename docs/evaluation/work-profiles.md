# Work profiles / 업무 평가 프로필

Use **Language** in the dashboard navigation to switch between Korean and English.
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

## Dashboard build

The packaged dashboard was built from `meta-gang/RAG-APP-UI` commit
`dd902212c8354564f55be13417221f35b6c95e49` using Node 24.22.3 and npm 11.19.1.
The backend packaging manifest lists all 12 emitted files.
