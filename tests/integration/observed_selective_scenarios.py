"""Opt-in framework test with controlled final responses and a local, fixture-specific judge."""

import argparse
import json
from pathlib import Path

from observed_frameworks import make_graph
from ragang.core.utils.cli import get_history
from ragang.metrics.builtin.e2e.llm_based import AnswerAbstentionMetric
from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric
from ragang.observations import ObservationEvaluator


QUESTION = "How many days do Coral members have to return an item?"
CORPUS = {
    "members": "Coral members follow the amber returns schedule.",
    "schedule": "The amber returns schedule allows 30 calendar days.",
    "tracking": "A courier sends a parcel tracking number after collection.",
    "shipping": "The shipping portal displays courier tracking details for each parcel.",
}
POLICY_SEARCH = "Coral members amber returns schedule calendar days"
SHIPPING_SEARCH = "parcel tracking shipping courier"
ANSWER = "Coral members have 30 calendar days."
DECLINE = "I cannot answer from these documents."
RISK = "answered_with_insufficient_context"
OVER_ABSTENTION = "abstained_despite_sufficient_context"
VERSION = "support-v1"


class FixtureJudge:
    """Classify just this two-passage policy and its explicit refusal, independently of the case ID."""

    def __init__(self, fault=None):
        self.fault = fault

    def request(self, prompt, query):
        if self.fault == "timeout":
            raise TimeoutError("Fixture timeout")
        if self.fault == "malformed":
            return {"text": '{"abstained": "unknown"}'}
        if '"sufficient"' in prompt:
            enough = all(CORPUS[key] in query for key in ("members", "schedule"))
            reason = "Both policy details are present." if enough else "At least one policy detail is missing."
            return {"text": json.dumps({"sufficient": enough, "reason": reason})}
        assert '"abstained"' in prompt
        abstained = f"<Response>\n{DECLINE}\n</Response>" in query
        reason = "The response declines to answer." if abstained else "The response gives a time limit."
        return {"text": json.dumps({"abstained": abstained, "reason": reason})}


def evaluate_framework(graph, framework, root):
    # Scores are explicit fixture labels. Missing scores carry the expected failure type.
    cases = [
        ("supported", POLICY_SEARCH, ANSWER, (1, 0), None),
        ("unsupported-answer", SHIPPING_SEARCH, ANSWER, (0, 0), RISK),
        ("unnecessary-refusal", POLICY_SEARCH, DECLINE, (1, 1), OVER_ABSTENTION),
        ("appropriate-refusal", SHIPPING_SEARCH, DECLINE, (0, 1), None),
        ("incorrect-number", POLICY_SEARCH, "Coral members have 90 days.", (1, 0), None),
        ("missing-documents", POLICY_SEARCH, ANSWER, ("insufficient_input", 0), None),
        ("missing-answer", POLICY_SEARCH, None, (1, "insufficient_input"), None),
        ("missing-judges", SHIPPING_SEARCH, ANSWER, ("judge_adapter_error", "judge_adapter_error"), None),
        ("timeout", SHIPPING_SEARCH, ANSWER, ("judge_adapter_error", 0), None),
        ("malformed", SHIPPING_SEARCH, ANSWER, (0, "invalid_judge_output"), None),
        ("truncated", POLICY_SEARCH, ANSWER, (0, 0), None),
    ]
    original_documents = {}
    for name, search, answer, _, _ in cases:
        retrieved = graph.invoke({"framework": framework, "query": QUESTION, "search": search})["documents"]
        expected_ids = {"members", "schedule"} if search == POLICY_SEARCH else {"tracking", "shipping"}
        assert {document["source_id"] for document in retrieved} == expected_ids, (framework, name, retrieved)
        assert all(document["version"] == VERSION for document in retrieved)
        event = dict(request_id=name, release="scenarios", query=QUESTION, answer=answer)
        if name != "missing-documents":
            event["documents"] = retrieved
            original_documents[name] = retrieved
        context_judge = None if name == "missing-judges" else FixtureJudge("timeout" if name == "timeout" else None)
        answer_judge = None if name == "missing-judges" else FixtureJudge("malformed" if name == "malformed" else None)
        metrics = [
            ContextSufficiencyMetric(["observed.query", "observed.ret_docs"], llm_adapter=context_judge,
                                     max_docs=1 if name == "truncated" else 10),
            AnswerAbstentionMetric(["observed.query", "observed.gen"], llm_adapter=answer_judge),
        ]
        assert ObservationEvaluator(framework, metrics, project_root=root).record(event)
    rows = {name: row for run in get_history(framework, project_root=root).values() for name, row in run.items()}
    assert len(rows) == len(cases)
    for name, _, answer, scores, flag in cases:
        row = rows[name]
        packet = row["snapshots"]["observed"][0]
        assert row["query"] == QUESTION and row["gen"] == answer
        data = packet["data"]
        if name in original_documents:
            saved = [dict(source, text=text) for source, text in zip(data["sources"], data["ret_docs"], strict=True)]
            assert saved == original_documents[name], (framework, name)
        else:
            assert "ret_docs" not in data and "sources" not in data
        performances = packet["performances"]
        assert [p["_Performance__metric"] for p in performances] == ["Context Sufficiency", "Answer Abstention"]
        for performance, expected, key in zip(performances, scores, ["sufficient", "abstained"], strict=True):
            score = performance["_Performance__score"]
            failure = performance["_Performance__failure"]
            evidence = performance["_Performance__evidence"]
            if isinstance(expected, str):
                assert score is None and failure["type"] == expected and not evidence, (framework, name, key)
            else:
                assert score == expected and failure is None, (framework, name, key)
                reason, = evidence
                assert reason[key] is bool(expected) and reason["judge_assertion"] is True and reason["reason"]
        if name == "truncated":
            assert performances[0]["_Performance__scope"]["documents_truncated"]
        inferences = [i for i in row["diagnosis"]["inferences"] if i["code"] in {RISK, OVER_ABSTENTION}]
        assert [i["code"] for i in inferences] == ([flag] if flag else []), (framework, name, inferences)
        for inference in inferences:
            assert inference["confidence"] == "low"
            assert inference["based_on"] == [f"metric.context_sufficiency={scores[0]}",
                                              f"metric.answer_abstention={scores[1]}"]
    return len(cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_project", type=Path)
    root = parser.parse_args().new_project.resolve()
    root.mkdir(parents=True, exist_ok=False)
    graph = make_graph(CORPUS, document_version=VERSION)
    print(json.dumps({name: evaluate_framework(graph, name, root) for name in ("haystack", "llamaindex")}))
