import json
import math
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ragang.calibration import calibrate, LoopbackJudge
from ragang.comparison import pair_query_states
from ragang.core.utils.cli import get_history
from ragang.evaluator import evaluator_provenance
from ragang.external_evaluation import to_ragas_sample, to_ragchecker_result
from ragang.metrics.builtin.e2e.coverage import SubquestionCoverageMetric, suggest_subquestions
from ragang.metrics.builtin.e2e.llm_based import AnswerAbstentionMetric
from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric
from ragang.metrics.builtin.retriever.ranking import RankedRetrievalMetric
from ragang.observations import ObservationError, ObservationEvaluator
from tests.fakes import ConstantLLMAdapter, SequenceLLMAdapter


@unittest.skipUnless(find_spec("ir_measures"), "requires the ir extra")
class RankedRetrievalTests(unittest.TestCase):
    def test_graded_order_missing_labels_and_opaque_ids(self):
        grades = {"q\x00한": {"a\x00a": 1, "a\x00b": 3, "other": 0}}
        docs = [{"source_id": "unjudged"}, {"source_id": "a\x00a"}, {"source_id": "a\x00b"}]
        expected = {"nDCG": (1 / math.log2(3)) / (3 + 1 / math.log2(3)), "Recall": 0.5, "RR": 0.5}
        for name, value in expected.items():
            with self.subTest(measure=name):
                rule = RankedRetrievalMetric([], qrels=grades, measure=name, k=2)
                record = rule.evaluate("q\x00한", docs)
                self.assertAlmostEqual(record.score, value)
                self.assertEqual(record.scope["unjudged_retrieved"], 1)
                self.assertEqual(rule.evaluate("q\x00한", []).score, 0)
                for sample, documents in (("unknown", docs), ("q\x00한", None), ("q\x00한", [{}]),
                                          ("q\x00한", [docs[0]] * 2)):
                    missing = rule.evaluate(sample, documents)
                    self.assertFalse(missing.did_eval)
                    self.assertIsNone(missing.score)
        self.assertFalse(RankedRetrievalMetric([], qrels={"only-negative": {"a": 0}}).evaluate("only-negative", []).did_eval)

    def test_judgments_are_frozen_and_identified_without_storing_reference_content(self):
        grades = {"private-reference": {"private-document": 1}}
        def make():
            return RankedRetrievalMetric([], qrels=grades, k=2)
        a = make()
        grades["private-reference"]["private-document"] = 0
        old = evaluator_provenance(a)
        self.assertNotEqual(old["fingerprint"], evaluator_provenance(make())["fingerprint"])
        self.assertNotIn("private-document", json.dumps(old))
        self.assertEqual(a.evaluate("private-reference", [{"source_id": "private-document"}]).score, 1)
        for invalid in ({"q": {"a": True}}, {"q": {"a": -1}}, {"q": []}):
            with self.assertRaises(ValueError):
                RankedRetrievalMetric([], qrels=invalid)

    def test_normal_entry_distinguishes_missing_documents_known_empty_and_missing_sample(self):
        metric = RankedRetrievalMetric(["observed.sample_id", "observed.documents"], qrels={"s": {"d": 1}})
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            evaluator = ObservationEvaluator("ranking", [metric], project_root=root)
            for request, fields in [("empty", {"sample_id": "s", "documents": []}), ("missing", {"sample_id": "s"}),
                                    ("nolabel", {"documents": [{"text": "t", "source_id": "d"}]})]:
                evaluator.record(dict(request_id=request, release="one", query="q", **fields))
            run, = get_history("ranking", project_root=root).values()
        records = [run[key]["snapshots"]["observed"][0]["performances"][0] for key in ("empty", "missing", "nolabel")]
        self.assertEqual([p["_Performance__score"] for p in records], [0, None, None])
        for key in ("metric", "unit", "direction", "metric_version"):
            self.assertEqual(len({p["_Performance__" + key] for p in records}), 1)


class CoverageTests(unittest.TestCase):
    items = {"sample": ["수단은?", "기한은?"]}

    def metric(self, raw, target="documents"):
        return SubquestionCoverageMetric([], checklists=self.items, target=target,
                                         llm_adapter=ConstantLLMAdapter({"text": raw}))

    def test_evidence_uses_only_selected_source_text_including_cross_document_answers(self):
        metric = self.metric('{"2":[],"1":[3,1]}')
        r = metric.evaluate("sample", ["카드. 계좌.", "카드는 금요일부터 지원합니다."])
        self.assertEqual((r.score, r.scope["subquestions_total"]), (0.5, 2))
        self.assertEqual(r.evidence[0]["quotes"], [{"source": 2, "text": "카드는 금요일부터 지원합니다."},
                                                  {"source": 1, "text": "카드."}])
        self.assertIn("자료에서 확인되지 않음", r.evidence[1]["reason"])
        wrong_but_addressed = self.metric('{"1":[],"2":[1]}', "answer").evaluate("sample", "틀린 기한은 일요일입니다.")
        self.assertEqual(wrong_but_addressed.score, 0.5)
        self.assertIn("답변에서 다룸", wrong_but_addressed.evidence[1]["reason"])

    def test_malformed_incomplete_and_out_of_bounds_citations_are_unscored(self):
        for raw in (None, "broken", "[]", '{"1":[1]}', '{"1":[],"1":[]}', '{"1":[],"2":[0]}',
                    '{"1":[true],"2":[]}', '{"1":[],"2":[1,1]}', '{"1":[],"2":[2]}'):
            with self.subTest(raw=raw):
                r = self.metric(raw).evaluate("sample", ["문서"])
                self.assertFalse(r.did_eval)
                self.assertIsNone(r.score)
                self.assertEqual(r.failure["type"], "invalid_judge_output" if raw is not None else "judge_adapter_error")

    def test_unrecorded_run_or_unconfigured_sample_cannot_be_reported_as_zero(self):
        metric = self.metric(None)
        self.assertEqual(metric.evaluate("sample", []).score, 0)
        for key, content in (("sample", None), ("unknown", []), ("sample", ["가" * 12001]),
                             ("sample", ["단문. " * 97])):
            r = metric.evaluate(key, content)
            self.assertFalse(r.did_eval)
        self.assertFalse(self.metric(None, "answer").evaluate("sample", " ").did_eval)

    def test_draft_checks_question_only_and_frozen_checklists_change_fingerprint(self):
        class QuestionOnly:
            def request(self, prompt, query):
                self.seen_query = query
                return {"text": '["기한은?", "수단은?"]'}
        judge = QuestionOnly()
        self.assertEqual(suggest_subquestions("기한과 수단은?", judge), ["기한은?", "수단은?"])
        self.assertEqual(judge.seen_query, "기한과 수단은?")
        items = {"private-key": ["private facet"]}
        def make():
            return SubquestionCoverageMetric([], target="answer", llm_adapter=None, checklists=items)
        a = make()
        items["private-key"].append("second")
        self.assertNotEqual(evaluator_provenance(a)["fingerprint"], evaluator_provenance(make())["fingerprint"])
        self.assertNotIn("private facet", json.dumps(evaluator_provenance(a)))
        items["private-key"].append("second")
        with self.assertRaises(ValueError):
            make()

    def test_structured_request_propagates_the_explicit_schema_and_rejects_incomplete_completion(self):
        with LoopbackJudge("http://127.0.0.1:7777/v1", "fixture") as judge, patch.object(judge.client, "post") as call:
            call.return_value.status_code = 200
            call.return_value.json.return_value = {"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]}
            metric = SubquestionCoverageMetric([], target="answer", checklists=self.items, llm_adapter=judge)
            result = metric.evaluate("sample", "답변")
            self.assertEqual((result.score, result.failure["type"]), (None, "judge_output_truncated"))
            schema = call.call_args.kwargs["json"]["response_format"]["json_schema"]["schema"]
            self.assertEqual(schema["required"], ["1", "2"])
            self.assertEqual(schema["properties"]["1"]["items"]["enum"], [1])


class ConversationAndExportTests(unittest.TestCase):
    event = {"request_id": "one", "release": "a", "query": "그다음은요?", "answer": "승인합니다."}
    history = [{"role": "assistant", "content": "전액 환불된다고 안내했습니다."}]

    def test_same_followup_compares_only_when_history_matches(self):
        class Judge:
            def request(self, prompt, query):
                self.last_prompt, self.last_query = prompt, query
                return {"text": '{"sufficient":true}'}
        judge = Judge()
        rule = ContextSufficiencyMetric(["observed.query", "observed.ret_docs", "observed.conversation"], llm_adapter=judge)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            worker = ObservationEvaluator("chat", [rule], project_root=root)
            event = dict(self.event, documents=["문서"])
            self.assertTrue(worker.record(event))
            self.assertFalse(worker.record(dict(event, conversation=[])))
            with self.assertRaises(ObservationError):
                worker.record(dict(event, conversation=self.history))
            for release, history in (("b", self.history), ("c", self.history)):
                worker.record(dict(event, release=release, conversation=history))
            runs = {run["one"]["run_metadata"]["release"]: run for run in get_history("chat", project_root=root).values()}
        self.assertIn("never evidence", judge.last_prompt)
        self.assertIn("전액 환불", judge.last_query)
        self.assertEqual(runs["b"]["one"]["query"], self.event["query"])
        for sample in (False, True):
            if sample:
                for run in runs.values():
                    run["one"]["sample_id"] = "stable"
            self.assertEqual(len(pair_query_states(runs["a"], runs["b"])[0]), 0)
            self.assertEqual(len(pair_query_states(runs["b"], runs["c"])[0]), 1)

    def test_calibration_groups_and_refusal_votes_respect_different_prior_turns(self):
        common = dict(query="그다음은요?", documents=["규정"], answer="모릅니다.", abstained=True)
        rows = [dict(common, request_id="one", conversation=self.history, answerable=True),
                dict(common, request_id="two", conversation=[], answerable=False)]
        judge = SequenceLLMAdapter([{"text": '{"sufficient":true}'}, {"text": '{"abstained":true}'},
                                    {"text": '{"sufficient":false}'}, {"text": '{"abstained":false}'}])
        report = calibrate(rows, judge)
        self.assertEqual(report["rows_with_prior_turns"], 1)
        self.assertEqual(report["outcomes"]["refusal_judged_answer_attempt"]["events"], 1)
        for key in ("observed_refusal_on_answerable", "observed_refusal_on_unanswerable"):
            self.assertEqual(report["outcomes"][key]["events"], 1)
        with self.assertRaises(ValueError):
            calibrate([dict(row, group_id="same", answerable=True) for row in rows], None)

    def test_group_risk_counts_complete_question_groups_once_with_exact_endpoints(self):
        rows = [dict(request_id=f"r{i}", group_id=group, query="q", documents=["doc"], answerable=True)
                for i, group in enumerate(["a", "a", "b", "c"])]
        judge = SequenceLLMAdapter([{"text": '{"sufficient":false}'}, {"text": '{"sufficient":true}'}, {"text": "bad"}])
        results = calibrate(rows, judge, group_intervals=True)["outcomes"]
        risk = results["sufficient_context_rejected"]["groups_with_any_event"]
        self.assertEqual((risk["groups_with_event"], risk["complete_groups"], risk["excluded_incomplete_groups"]), (1, 2, 1))
        self.assertEqual(risk["rate"], 0.5)
        lo, hi = risk["clopper_pearson_95"]
        self.assertAlmostEqual(lo, 1 - math.sqrt(0.975))
        self.assertAlmostEqual(hi, math.sqrt(0.975))
        self.assertIsNone(results["insufficient_context_accepted"]["groups_with_any_event"]["clopper_pearson_95"])

    def test_bad_turns_fail_before_judging_and_oversize_is_unmeasured(self):
        metric = AnswerAbstentionMetric([])
        for turns in ([{"role": "system", "content": "rule"}], "history", [dict(role="user", content=" ")]):
            with self.subTest(turns=turns):
                self.assertEqual(metric.evaluate("q", "a", turns).failure["type"], "invalid_metric_input")
                with self.assertRaises(ValueError):
                    to_ragas_sample(dict(self.event, conversation=turns))
        self.assertEqual(metric.evaluate("q", "a", self.history * 13).failure["type"], "insufficient_input")

    def test_external_formats_preserve_reference_identity_missing_docs_and_turns(self):
        sample = to_ragas_sample(self.event)
        self.assertNotIn("reference", sample)
        self.assertNotIn("retrieved_contexts", sample)
        self.assertEqual(to_ragas_sample(dict(self.event, documents=[]))["retrieved_context_ids"], [])
        self.assertNotIn("retrieved_context_ids", to_ragas_sample(dict(self.event, documents=["text"])))
        multi = dict(self.event, conversation=self.history, documents=[{"source_id": "id", "text": "문서"}])
        with self.assertRaises(ValueError):
            to_ragas_sample(multi)
        standalone = "토스페이먼츠의 다음 절차는?"
        sample = to_ragas_sample(multi, standalone_query=standalone, reference="정답", reference_ids=["gold"])
        self.assertEqual((sample["user_input"], sample["retrieved_context_ids"], sample["reference_context_ids"]),
                         (standalone, ["id"], ["gold"]))
        checker = to_ragchecker_result(multi, reference="정답", standalone_query=standalone)
        self.assertEqual((checker["query_id"], checker["gt_answer"], checker["retrieved_context"]),
                         ("one", "정답", [{"doc_id": "id", "text": "문서"}]))
        with self.assertRaises(ValueError):
            to_ragchecker_result(self.event, reference="정답")
