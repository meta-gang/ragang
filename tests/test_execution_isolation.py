"""Modules that hold clients, locks or connections run without losing isolation."""

import asyncio
import copy
import io
import threading
import unittest
import warnings
from contextlib import redirect_stdout

import httpx

from ragang.calibration import LoopbackJudge
from ragang.container import RAGContainer
from ragang.core.bases.abstracts.base_engine import FlowEngine
from ragang.core.bases.datas.linker import Linker
from ragang.core.bases.datas.performance import Performance
from ragang.core.bases.isolation import isolated_module
from ragang.exceptions.user.module import ModuleCopyException
from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall
from ragang.metrics.custom import CustomMetric
from ragang.modules.custom import CustomModule
from ragang.toolkits.judges import PROVIDERS, OpenAICompatibleJudge


class Holder(CustomModule):
    """Keeps a connection next to mutable state, like a typical database-backed retriever."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.client = httpx.Client()
        self.lock = threading.RLock()
        self.seen = []

    async def execute(self, query):
        with self.lock:
            self.seen.append(query)
        await asyncio.sleep(0)
        return {"query": query, "ret_docs": ["문서"], "gen": f"{query}:{len(self.seen)}", "terminal": True}


class Answer(CustomModule):
    async def execute(self, query):
        return {"gen": query}


class CountingMetric(CustomMetric):
    """Breaks visibly when its state leaks between executions."""

    def __init__(self, param_src, client):
        super().__init__(param_src)
        self.client = client
        self.calls = 0

    def evaluate(self, query):
        self.calls += 1
        return Performance(self.calls, "count", "Calls")


class ExecutionIsolationTests(unittest.TestCase):
    def test_module_with_client_and_lock_runs_and_keeps_state_per_execution(self):
        module = Holder("holder", is_starter=True)
        module.metrics = [CountingMetric(["holder.query"], module.client)]
        container = RAGContainer("held", [module])
        FlowEngine([container]).invoke_batch([f"q{i}" for i in range(5)])
        states = list(container.storage.results.values())
        self.assertEqual({state.gen for state in states}, {f"q{i}:1" for i in range(5)})
        self.assertEqual([state.snapshots["holder"][0].performances[0].score for state in states], [1] * 5)
        self.assertEqual(module.seen, [])
        self.assertEqual(module.metrics[0].calls, 0)

    def test_resources_are_shared_and_aliases_survive(self):
        module = Holder("holder")
        module.metrics = [CountingMetric(["holder.query"], module.client)]
        module.alias = module.seen
        clone = isolated_module(module)
        self.assertIs(clone.client, module.client)
        self.assertIs(clone.lock, module.lock)
        self.assertIs(clone.metrics[0].client, clone.client)
        self.assertIsNot(clone.metrics[0], module.metrics[0])
        self.assertIsNot(clone.seen, module.seen)
        self.assertIs(clone.alias, clone.seen)

    def test_judges_holding_http_clients_can_be_used_in_module_metrics(self):
        judges = [LoopbackJudge("http://127.0.0.1:9/v1", "m"),
                  OpenAICompatibleJudge(PROVIDERS["openai"], "m", "test-key")]
        for judge in judges:
            with self.subTest(type(judge).__name__):
                metric = A2RYNFaithfulnessMetricSingleCall(["starter.query_docs", "gen.gen"], llm_adapter=judge)
                clone = isolated_module(Answer("gen", Linker("starter"), metrics=[metric]))
                self.assertIs(clone.metrics[0].llm_adapter, judge)

    def test_unreachable_judge_leaves_a_not_evaluated_metric_instead_of_stopping_the_run(self):
        metric = A2RYNFaithfulnessMetricSingleCall(
            ["holder.ret_docs", "holder.gen"], llm_adapter=LoopbackJudge("http://127.0.0.1:9/v1", "m"))
        container = RAGContainer("judged", [Holder("holder", is_starter=True, metrics=[metric])])
        with warnings.catch_warnings(), redirect_stdout(io.StringIO()):
            warnings.simplefilter("ignore")
            FlowEngine([container]).invoke_batch(["a", "b"])
        for state in container.storage.results.values():
            self.assertTrue(state.execution_summary["success"])
            self.assertFalse(state.snapshots["holder"][0].performances[0].did_eval)

    def test_custom_copy_support_is_respected(self):
        class Custom(CustomModule):
            async def execute(self, query):
                return {"gen": query}

            def __deepcopy__(self, memo):
                clone = copy.copy(self)
                clone.copied = True
                return clone

        self.assertTrue(isolated_module(Custom("custom")).copied)

    def test_uncopyable_output_names_the_module_and_key_and_keeps_the_rest_of_the_batch(self):
        class Leaky(CustomModule):
            async def execute(self, query):
                return {"gen": query, **({"handle": threading.RLock()} if query == "bad" else {})}

        container = RAGContainer("leaky", [Leaky("leaky", is_starter=True)])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            result = FlowEngine([container]).invoke_batch(["good", "bad"])
        self.assertEqual([item["answer"] for item in result["leaky"].values()], ["good"])
        failed = next(s for s in container.storage.results.values() if s.query == "bad")
        self.assertEqual(failed.execution_trace[-1]["failure"]["type"], "ModuleCopyException")
        self.assertIn("'leaky'", failed.execution_trace[-1]["failure"]["message"])
        self.assertIn("'handle'", failed.execution_trace[-1]["failure"]["message"])

    def test_unpicklable_custom_state_is_reported_by_module(self):
        class Stateful(CustomModule):
            def __getstate__(self):
                raise TypeError("cannot pickle this")

            async def execute(self, query):
                return {"gen": query}

        with self.assertRaisesRegex(ModuleCopyException, "'stateful'"):
            isolated_module(Stateful("stateful"))


if __name__ == "__main__":
    unittest.main()
