"""Offline metric checks with known vectors, judge verdicts, and graph provenance."""

import json
import math
from fractions import Fraction
import unittest
from unittest.mock import Mock, patch

import numpy as np

from ragang.adapters.embedding_adapter import OpenAIEmbeddingAdapter
from ragang.container import RAGContainer
from ragang.core.bases.abstracts.base_engine import FlowEngine
from ragang.core.bases.datas.linker import Linker
from ragang.core.bases.datas.performance import Performance
from ragang.metrics.builtin.e2e import llm_based as e2e_judge
from ragang.metrics.builtin.e2e import non_llm_based as e2e
from ragang.metrics.builtin.generator import llm_based as generation_judge
from ragang.metrics.builtin.generator import non_llm_based as generation
from ragang.metrics.builtin.retriever import non_llm_based as retrieval
from ragang.metrics.builtin.retriever.llm_based import RandomDocumentInjectionEffect
from ragang.metrics.custom import CustomMetric
from ragang.modules.custom import CustomModule
from tests.fakes import ConstantLLMAdapter, MappingEmbeddingAdapter, SequenceLLMAdapter


class MetricAuditTests(unittest.TestCase):
    def setUp(self):
        self.docs = ["east", "north", "west"]
        self.embedding = MappingEmbeddingAdapter({
            "east": [1, 0], "north": [0, 1], "west": [-1, 0],
            "missing": [0, 0], "large": [1e308, 0], "tiny": [1e-310, 0],
        })

    def check_scores(self, cases):
        for metric, inputs, expected in cases:
            with self.subTest(metric=type(metric).__name__):
                result = metric.evaluate(*inputs)
                self.assertTrue(result.did_eval, result.failure)
                self.assertTrue(math.isfinite(result.score))
                self.assertAlmostEqual(result.score, expected)

    def test_retrieval_and_generation_formulas(self):
        def metric(cls, **kwargs):
            return cls([], embedding_adapter=self.embedding, **kwargs)

        self.check_scores([
            # Version 1 (legacy whitespace) formulas.
            (metric(retrieval.KeywordMatchingMetric, tokenizer="whitespace"), ("a b", ["a a", "b c"]), 75),
            (metric(retrieval.JaccardSimilarityMetric, tokenizer="whitespace"), ("a b", ["a a", "b c"]),
             100 * (1/2 + 1/3) / 2),
            # Version 2 keeps the same formulas over analyzed content terms.
            (metric(retrieval.KeywordMatchingMetric, tokenizer="regex"), ("x y", ["x x", "y z"]), 75),
            (metric(retrieval.JaccardSimilarityMetric, tokenizer="regex"), ("x y", ["x x", "y z"]),
             100 * (1/2 + 1/3) / 2),
            (metric(retrieval.QueryTermCoverageMetric, tokenizer="regex"), ("x y w", ["x x", "y z"]), 200/3),
            (metric(retrieval.CosineSimilarityMetric), ("east", self.docs), 0),
            (metric(retrieval.EuclideanDistanceMetric), ("east", self.docs), (2 + math.sqrt(2)) / 3),
            (metric(retrieval.ManhattanDistanceMetric), ("east", self.docs), 4/3),
            (metric(retrieval.NegativeRejectionRateMetric), ("east", self.docs), 200/3),
            (metric(retrieval.PrecisionMetric), (["one", "two"], ["one"]), 0.5),
            (metric(retrieval.PrecisionMetric, mode="embedding"), (self.docs, ["east"]), 1/3),
            (metric(retrieval.RankingConsistencyKendallTau), ([1, 2, 3], [3, 2, 1]), -1),
            (metric(retrieval.DiversityMetric), ("east", self.docs), 4/3),
            (metric(retrieval.GeneralizedEmbeddingCoverageError), ("east", self.docs), (2 + math.sqrt(2)) / 3),
            (metric(retrieval.EmbeddingCosineSimilarityEvaluation), ("east", self.docs), 0.5),
            (metric(retrieval.PairwiseCosineSimilarityVariance), ("east", self.docs), 2/9),
            (metric(generation.AnswerContextSimilarity), (self.docs, "east"), 2/3),
            (metric(generation.AnswerCentricSimilarityVariance), (self.docs, "east"), 1 - math.pi**2 / 6),
            (metric(generation.MutualInformation_KSG, k=2), (self.docs, "east", "east"), 7/6),
            (metric(generation.RetrievalDeviationfromAnswer), (self.docs, "east"), 9/17),
            (metric(generation.RetrievaltopkMeanAnswerSimilarity), (self.docs, "east", "east"), 0.5),
            (metric(e2e.AnswerQuerySimilarity), ("east", "west"), -1),
            (metric(e2e.e2eCosineConsistencyMetric), (None, tuple(self.docs)), -1/3),
            (metric(e2e.e2eCovarianceConsistencyMetric), ("east", tuple(self.docs)), 2/3),
        ])

    def test_judge_scores_are_distinct_from_failed_judgements(self):
        docs, gen = ["east"], "answer"
        claim = {"text": "1. a claim"}
        verdict = {"text": '[{"claim":"a claim","grounded":false}]'}
        grounded = generation_judge.A2RYNFaithfulnessMetric
        truthful = generation_judge.A2RTruthfulFaithfulnessMetric
        cases = [
            (grounded, [claim, {"text": "Groundedness: Not Grounded"}], (docs, gen), 0),
            (truthful, [claim, {"text": "Faithfulness: Truthful"}], (docs, gen), 1),
            (generation_judge.A2RSimpleScoringFaithfulnessMetric, [claim, {"text": "Score: 2"}], (docs, gen), 0.5),
            (generation_judge.A2RHallucinationFaithfulnessMetric, [{"text": "hallucinated"}], ("query", docs, gen), 0),
            (generation_judge.A2RYNFaithfulnessMetricSingleCall, [verdict], (docs, gen), 0),
            (generation_judge.A2RHybridFaithfulnessMetric, [{"text": '["a claim"]'}, verdict], (docs, gen), 0),
            (e2e_judge.E2ESYNRelevancyMetric, [{"text": "N"}], ("east", gen), 0),
            (e2e_judge.E2EScoringRelevancyMetric, [{"text": "1"}], ("east", gen), 0.5),
            (e2e_judge.E2EQGenRelevancyMetric, [{"text": '["east","north","west"]'}], ("east", gen), 0),
        ]
        self.check_scores([
            (cls([], llm_adapter=SequenceLLMAdapter(responses), embedding_adapter=self.embedding), inputs, expected)
            for cls, responses, inputs, expected in cases
        ])
        for cls, field in [(grounded, "Groundedness"), (truthful, "Faithfulness")]:
            adapter = SequenceLLMAdapter([claim, {"text": f"{field}: Unsure"}])
            self.assertFalse(cls([], llm_adapter=adapter).evaluate(docs, gen).did_eval)
        precision = retrieval.PrecisionMetric([], mode="embedding", embedding_adapter=self.embedding)
        injection = RandomDocumentInjectionEffect([], precision, llm_adapter=ConstantLLMAdapter({"text": "west"}))
        self.check_scores([(injection, ("east", ("east",), ("east",)), 0.5)])

    def test_incomplete_or_degenerate_embeddings_never_count_as_cosine(self):
        for raw in ([[1, 0]], [[1, 0], [0, 0]], [[1, 0], [np.nan, 0]],
                    [[1, 0], [1]], [["1", "0"], ["0", "1"]], [1, 0]):
            with self.subTest(raw=raw):
                adapter = Mock()
                adapter.create_embeddings.return_value = raw
                result = retrieval.CosineSimilarityMetric([], embedding_adapter=adapter).evaluate("east", ["north"])
                self.assertFalse(result.did_eval)
                adapter.create_embeddings.assert_called_once_with(["east", "north"])
        self.check_scores([
            (e2e.AnswerQuerySimilarity([], embedding_adapter=self.embedding), ("large", "tiny"), 1),
            (retrieval.EuclideanDistanceMetric([], embedding_adapter=self.embedding), ("large", ["missing"]), 1e308),
        ])
        self.assertFalse(retrieval.EuclideanDistanceMetric([], embedding_adapter=self.embedding)
                         .evaluate("large", ["missing"]).failure)
        self.assertFalse(retrieval.RankingConsistencyKendallTau([]).evaluate(None, [1, 2]).did_eval)

    def test_native_number_serialization_and_explicit_not_evaluated_score(self):
        for score in (np.int64(2), np.float32(2), Fraction(2), np.longdouble(2)):
            with self.subTest(score_type=type(score).__name__):
                result = Performance(score=score)
                self.assertEqual(json.loads(json.dumps(result.serialize(), allow_nan=False))
                                 ["_Performance__score"], 2)
        self.assertIsNone(Performance(score=object(), _eval=False).serialize()["_Performance__score"])
        self.assertIsNone(Performance(score=np.bool_(True)).score)
        self.assertIsNone(Performance(score=10**400).score)

    def test_ksg_constant_marginal_is_not_an_estimate(self):
        metric = generation.MutualInformation_KSG([], embedding_adapter=self.embedding)
        result = metric.evaluate(["east", "east", "east"], "east", "west")
        self.assertFalse(result.did_eval)
        self.assertEqual(result.failure["type"], "degenerate_samples")
        self.assertIsNone(result.score)

    def test_legacy_judges_reject_partial_or_duplicate_claim_lists(self):
        for text in ("1. claim\n3. another claim", "1. claim\n2. claim", "1. claim\nstray text"):
            for cls in (generation_judge.A2RYNFaithfulnessMetric,
                        generation_judge.A2RSimpleScoringFaithfulnessMetric,
                        generation_judge.A2RTruthfulFaithfulnessMetric):
                with self.subTest(metric=cls.__name__, text=text):
                    judge = Mock()
                    judge.request.return_value = {"text": text}
                    result = cls([], llm_adapter=judge).evaluate(["document"], "answer")
                    self.assertFalse(result.did_eval)
                    judge.request.assert_called_once()

    def test_randomized_pair_geometry_agrees_with_reference(self):
        rng = np.random.default_rng(2026)
        for count in (2, 3, 8, 64):
            vectors = rng.standard_normal((count, 7))
            vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
            docs = list(map(str, range(count)))
            embedding = MappingEmbeddingAdapter(dict(zip(docs, vectors)))
            similarities = (vectors @ vectors.T)[np.triu_indices(count, 1)]
            self.check_scores([
                (retrieval.DiversityMetric([], embedding_adapter=embedding), (None, docs), 1 - similarities.mean()),
                (retrieval.PairwiseCosineSimilarityVariance([], embedding_adapter=embedding), (None, docs), similarities.var()),
                (e2e.e2eCosineConsistencyMetric([], embedding_adapter=embedding), (None, docs), similarities.mean()),
            ])

    def test_openai_embedding_batch_is_ordered_and_complete(self):
        adapter = OpenAIEmbeddingAdapter("test-value")
        response = Mock()
        with patch("ragang.adapters.embedding_adapter.requests.post", return_value=response):
            response.json.return_value = {"data": [{"index": 1, "embedding": [2]}, {"index": 0, "embedding": [1]}]}
            np.testing.assert_array_equal(adapter.create_embeddings(["a", "b"]), [[1], [2]])
            response.json.return_value = {"data": [{"index": 0, "embedding": [2]}, {"index": 0, "embedding": [1]}]}
            self.assertEqual(adapter.create_embeddings(["a", "b"]).size, 0)

    def test_persona_branch_join_binds_e2e_outputs_and_isolates_mutating_metric(self):
        class Persona(CustomModule):
            async def execute(self, query):
                label, question = query.split(":", 1)
                return {"question": question, "persona": label, "next": ["technical", "plain"]}

        class Technical(CustomModule):
            async def execute(self, question, persona):
                return {"technical": f"{persona}:{question}"}

        class Plain(CustomModule):
            async def execute(self, question, persona):
                return {"plain": question}

        class Join(CustomModule):
            async def execute(self, technical, plain):
                return {"gens": [technical, plain], "gen": technical}

        class MutatingMetric(CustomMetric):
            def evaluate(self, gens):
                gens.clear()
                return Performance(score=1, metric="Mutating check")

        class PersonaMetric(CustomMetric):
            def evaluate(self, persona, gens):
                return Performance(score=float(gens[0].startswith(persona + ":")), metric="Persona binding")

        consistency = e2e.e2eCosineConsistencyMetric(
            ["start.question", "join.gens"],
            embedding_adapter=MappingEmbeddingAdapter({
                "operator:east": [1, 0], "learner:east": [0, 1], "east": [1, 0],
            }),
        )
        flow = RAGContainer("persona", [
            Persona("start", is_starter=True),
            Technical("technical", linker=Linker("start")),
            Plain("plain", linker=Linker("start")),
            Join("join", linker=Linker("technical") & Linker("plain")),
        ], e2e_metrics=[
            MutatingMetric(["join.gens"]), PersonaMetric(["start.persona", "join.gens"]), consistency,
        ])
        FlowEngine([flow]).invoke_batch(["operator:east", "learner:east"])
        expected = {"operator:east": 1, "learner:east": 0}
        for state in flow.storage.results.values():
            self.assertEqual([p.score for p in state.performances], [1, 1, expected[state.query]])
            self.assertTrue(all(p.did_eval for p in state.performances))
            self.assertEqual(state.get_latest_packet("join").data["gens"], [state.query, "east"])
            self.assertEqual(state.performances[-1].scope["input_execution_ids"],
                             {"start.question": "exec-1", "join.gens": "exec-4"})
