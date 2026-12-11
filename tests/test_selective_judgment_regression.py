import tempfile
import unittest
from pathlib import Path

from ragang.core.utils.cli import get_history
from ragang.diagnostics import diagnose_state
from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric
from ragang.observations import ObservationEvaluator
from tests.fakes import ConstantLLMAdapter


class SelectiveJudgmentRegressionTests(unittest.TestCase):
    @staticmethod
    def performance(signal, score, **scope):
        return {"metric": {"context_sufficiency": "Context Sufficiency", "answer_abstention": "Answer Abstention"}[signal],
                "unit": "binary", "did_eval": score is not None, "score": score, "scope": {"signal": signal, **scope},
                "failure": None if score is not None else {"type": "invalid_judge_output"}}

    def state(self, attempts):
        return {"gen": "구매 후 30일 동안 환불할 수 있습니다.",
                "snapshots": {"retriever": [{"data": {"ret_docs": ["환불 규정"]}, "performances": group}
                                            for group in attempts]},
                "performances": [self.performance("answer_abstention", 0)]}

    @staticmethod
    def codes(state):
        return {item["code"] for item in diagnose_state(state)["inferences"]}

    def test_conflicting_or_failed_judges_withhold_conclusion_in_both_orders(self):
        yes = self.performance("context_sufficiency", 1)
        no = self.performance("context_sufficiency", 0)
        failed = self.performance("context_sufficiency", None)
        failed.pop("scope")  # Older judge failures recorded the metric name only.
        for pair in ([yes, no], [no, yes], [failed, no], [no, failed]):
            self.assertNotIn("answered_with_insufficient_context", self.codes(self.state([pair])))
        self.assertNotIn("answered_with_insufficient_context", self.codes(self.state([[no], [failed]])))

    def test_unrelated_scope_stays_valid_and_partial_context_is_inconclusive(self):
        vote = self.performance("context_sufficiency", 0)
        for custom in ([], {"domain": "retail"}):
            vote["scope"] = {"signal": custom}
            self.assertEqual(self.codes(self.state([[vote]])), set())
        truncated = self.performance("context_sufficiency", 0, documents_truncated=True)
        self.assertNotIn("answered_with_insufficient_context", self.codes(self.state([[truncated]])))
        # The omitted document can contradict the judge's first document.
        partial = self.state([[self.performance("context_sufficiency", 1, documents_truncated=True)]])
        partial["performances"] = [self.performance("answer_abstention", 1)]
        self.assertNotIn("abstained_despite_sufficient_context", self.codes(partial))
        state = self.state([[self.performance("context_sufficiency", 0)]])
        state["execution_summary"] = {"success": False}
        self.assertNotIn("answered_with_insufficient_context", self.codes(state))

    def test_trace_selects_nearest_retrieval_on_final_answer_path(self):
        state = self.state([[self.performance("context_sufficiency", 0)]])
        state["snapshots"]["answer"] = [{"data": {"gen": state["gen"]}}]
        def event(module, index, parents, fields):
            return {"execution_id": f"{module}-{index}", "execution_index": index, "module_id": module,
                    "status": "completed", "parent_execution_ids": parents, "output_keys": fields}
        retrieve = event("retriever", 1, [], ["ret_docs"])
        final = event("answer", 1, [], ["gen"])
        state["execution_trace"] = [retrieve, final]
        self.assertNotIn("answered_with_insufficient_context", self.codes(state))
        final["parent_execution_ids"] = ["retriever-1"]
        self.assertIn("answered_with_insufficient_context", self.codes(state))
        # A fresh retrieval supersedes the previous docs, even without a usable judgment.
        second = event("refresh", 1, ["retriever-1"], ["ret_docs"])
        state["snapshots"]["refresh"] = [{"data": {"ret_docs": ["최신 환불 규정"]}}]
        final["parent_execution_ids"] = ["refresh-1"]
        state["execution_trace"] = [retrieve, second, final]
        self.assertNotIn("answered_with_insufficient_context", self.codes(state))

    def test_invalid_judge_json_is_persisted_as_a_measurement_failure(self):
        for response in ('{"sufficient": true, "sufficient": false}',
                         r'{"sufficient": true, "reason":"\ud800"}',
                         '{"sufficient": true, "extra": NaN}'):
            with self.subTest(response=response), tempfile.TemporaryDirectory() as directory:
                metric = ContextSufficiencyMetric(["observed.query", "observed.ret_docs"],
                                                  llm_adapter=ConstantLLMAdapter({"text": response}))
                root = Path(directory)
                evaluator = ObservationEvaluator("refund", [metric], project_root=root)
                self.assertTrue(evaluator.record({"request_id": "r1", "query": "환불 기한은?", "answer": "30일입니다.",
                                                  "release": "candidate", "documents": ["30일 이내"]}))
                state = next(iter(get_history("refund", project_root=root).values()))["r1"]
                result = state["snapshots"]["observed"][0]["performances"][0]
                self.assertIsNone(result["_Performance__score"])
                self.assertEqual(result["_Performance__failure"]["type"], "invalid_judge_output")
