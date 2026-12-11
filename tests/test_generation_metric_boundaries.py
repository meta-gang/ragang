import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest

import numpy as np

from ragang.core.utils.cli import get_history
from ragang.metrics.builtin.e2e.llm_based import E2EQGenRelevancyMetric
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall, A2RHybridFaithfulnessMetric
from ragang.metrics.builtin.generator.non_llm_based import MutualInformation_KSG, _ksg_mutual_information
from ragang.observations import ObservationEvaluator
from tests.fakes import ConstantLLMAdapter, MappingEmbeddingAdapter, SequenceLLMAdapter


class GenerationMetricBoundaryTests(unittest.TestCase):
    def test_ksg_matches_exhaustive_strict_neighbor_counts(self):
        # For integer arguments the Euler constants cancel in the four digamma terms.
        def psi_without_constant(rank):
            return sum(1 / i for i in range(1, rank))

        rng = np.random.default_rng(2026)
        for x, y in ((rng.normal(size=60), rng.normal(size=60)),
                     (np.arange(7, dtype=float), np.array([0, 0, 2, 3, 4, 4, 1]))):
            for k in (1, 2, len(x) - 1):
                with self.subTest(n=len(x), k=k):
                    sum_terms = []
                    for xi, yi in zip(x, y):
                        dx, dy = np.abs(x - xi), np.abs(y - yi)
                        radius = sorted(np.maximum(dx, dy))[k]
                        nx = np.count_nonzero(dx < radius)
                        ny = np.count_nonzero(dy < radius)
                        sum_terms.append(psi_without_constant(nx) + psi_without_constant(ny))
                    expected = psi_without_constant(k) + psi_without_constant(len(x)) - np.mean(sum_terms)
                    self.assertAlmostEqual(_ksg_mutual_information(x, y, k), expected)

    def test_ksg_zero_radius_from_repeated_documents_is_unmeasured(self):
        metric = MutualInformation_KSG([], embedding_adapter=MappingEmbeddingAdapter(), k=2)
        result = metric.evaluate(["doc-1", "doc-1", "doc-1", "doc-3"], "doc-3", "doc-1")
        self.assertIsNone(result.score)
        self.assertEqual(result.failure["type"], "degenerate_samples")
        self.assertEqual(result.metric_version, "2")
        self.assertEqual(result.scope, {"sample_count": 4, "k_requested": 2, "k_effective": 2})

    def test_invalid_grounding_evidence_does_not_lose_the_observed_request(self):
        for payload in (r'[{"claim":"ok","reason":"\ud800","grounded":true}]',
                        r'[{"claim":"\udfff","grounded":true}]',
                        '[{"claim":"ok","grounded":true,"extra":1e400}]'):
            with self.subTest(payload=payload), TemporaryDirectory() as directory:
                root = Path(directory)
                refs = ["observed.ret_docs", "observed.gen"]
                metrics = [
                    A2RYNFaithfulnessMetricSingleCall(refs, llm_adapter=ConstantLLMAdapter({"text": payload})),
                    A2RHybridFaithfulnessMetric(refs, llm_adapter=SequenceLLMAdapter(
                        [{"text": '["ok"]'}, {"text": payload}])),
                ]
                worker = ObservationEvaluator("support", metrics, project_root=root)
                self.assertTrue(worker.record(dict(query="기한은?", request_id="q1", release="r",
                                                   answer="30일", documents=["30일"])))
                run, = get_history("support", project_root=root).values()
                performances = run["q1"]["snapshots"]["observed"][0]["performances"]
                for performance in performances:
                    self.assertIsNone(performance["_Performance__score"])
                    self.assertEqual(performance["_Performance__failure"]["type"], "invalid_judge_output")

    def test_reverse_questions_require_three_distinct_strings_before_embedding(self):
        class Unused:
            def create_embeddings(self, texts):
                raise AssertionError("Malformed judge output reached the embedding adapter")

        for text in ("질문을 생성할 수 없습니다.", '["하나?", "둘?"]', '["하나?", "둘?", "셋?", "넷?"]',
                     '["하나?", " 하나? ", "셋?"]', '["하나?", 1, "셋?"]', '["하나?", " ", "셋?"]'):
            with self.subTest(text=text):
                metric = E2EQGenRelevancyMetric([], llm_adapter=ConstantLLMAdapter({"text": text}),
                                                embedding_adapter=Unused())
                result = metric.evaluate("기한은?", "30일")
                self.assertIsNone(result.score)
                self.assertEqual(result.failure["type"], "invalid_judge_output")
                self.assertEqual(result.metric_version, "2")

    def test_reverse_questions_keep_signed_multilingual_cosines(self):
        questions = ["반품은 며칠 이내?", "환불 기간을 알려줘", "How long is the window?"]
        vectors = {"기한은?": [1, 0], questions[0]: [1, 0], questions[1]: [-1, 0], questions[2]: [1, 1]}
        metric = E2EQGenRelevancyMetric([], llm_adapter=ConstantLLMAdapter({"text": json.dumps(questions)}),
                                        embedding_adapter=MappingEmbeddingAdapter(vectors))
        result = metric.evaluate("기한은?", "30일")
        self.assertAlmostEqual(result.score, 1 / (3 * math.sqrt(2)))
        self.assertEqual(result.scope["questions_evaluated"], 3)

    def test_observe_cli_saves_custom_metric_unicode_failures_and_following_request(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "metrics.py"
            config.write_text(dedent(r"""
                from ragang.metrics.custom import CustomMetric
                from ragang.core.bases.datas.performance import Performance

                class Check(CustomMetric):
                    def evaluate(self, query):
                        if query == "exception":
                            raise ValueError("\ud800")
                        evidence = {"key": [{"\udfff": "text"}],
                                    "value": [{"messages": ["\udfff"]}]}.get(query, [])
                        return Performance(metric="\ud800" if query == "name" else "Check",
                                           unit="binary", score=0, evidence=evidence)

                def metrics():
                    return [Check(["observed.query"])]
            """), encoding="utf-8")
            requests = ["key", "value", "name", "exception", "normal"]
            events = root / "events.jsonl"
            events.write_text("".join(json.dumps(dict(request_id=query, release="r", query=query, answer="답변"))
                                      + "\n" for query in requests), encoding="utf-8")
            subprocess.run([sys.executable, "-c", "from ragang.cli_script.entry import main; main()",
                            "observe", "-F", "custom", "--input", str(events), "--metrics", str(config)],
                           cwd=root, check=True, capture_output=True)
            self.assertTrue((root / "history" / "custom.sqlite3").is_file())
            run, = get_history("custom", project_root=root).values()
            self.assertEqual(set(run), set(requests))
            for query, state in run.items():
                result, = state["snapshots"]["observed"][0]["performances"]
                if query == "normal":
                    self.assertEqual(result["_Performance__score"], 0)
                    self.assertIsNone(result["_Performance__failure"])
                else:
                    self.assertIsNone(result["_Performance__score"])
                    self.assertEqual(result["_Performance__failure"]["type"], "ValueError")
