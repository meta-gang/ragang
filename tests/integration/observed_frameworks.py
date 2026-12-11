"""Opt-in release check using public SQuAD labels, Haystack, LlamaIndex and LangGraph."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import TypedDict

from ragang.core.bases.abstracts.base_metric import BaseMetric
from ragang.core.bases.datas.performance import Performance
from ragang.core.utils.cli import get_history
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.observations import append_observation


DATA_SHA256 = "95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9"
TITLES = ("Super_Bowl_50", "Warsaw", "Teacher", "Victoria_(Australia)", "Steam_engine", "Prime_number")


def words(text):
    return re.findall(r"\w+", text.casefold())


def contains_answer(answer, alternatives):
    phrase = " " + " ".join(words(answer)) + " "
    return any(" " + " ".join(words(value)) + " " in phrase for value in alternatives if words(value))


class ReferenceCheck(BaseMetric):
    metric_version = "squad-dev-v1.1-first8x2"
    direction = "higher"
    result_unit = "binary"

    def __init__(self, field, labels, name):
        super().__init__(["observed.query", field])
        self._labels = labels
        self.result_name = name

    def evaluate(self, query, value):
        reference = self._labels[query]
        if self.result_name == "Annotated passage at rank 1":
            passed = bool(value) and value[0]["source_id"] == reference["passage"]
        else:
            passed = contains_answer(value, reference["answers"])
        return Performance(metric=self.result_name, unit="binary", direction=self.direction, score=int(passed))


def metrics():
    labels = json.loads(Path("squad-labels.json").read_text())
    return [
        ReferenceCheck("observed.documents", labels, "Annotated passage at rank 1"),
        ReferenceCheck("observed.gen", labels, "Answer contains annotated span"),
        JaccardSimilarityMetric(["observed.query", "observed.ret_docs"]),
    ]


class Request(TypedDict, total=False):
    query: str
    search: str
    framework: str
    documents: list[dict]
    answer: str


def make_graph(corpus, *, document_version="squad-1.1", indexed_corpus=None):
    from haystack import Document, Pipeline
    from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
    from haystack.document_stores.in_memory import InMemoryDocumentStore
    from langgraph.graph import END, START, StateGraph
    from llama_index.core import VectorStoreIndex
    from llama_index.core.embeddings import BaseEmbedding
    from llama_index.core.schema import TextNode
    from sklearn.feature_extraction.text import TfidfVectorizer

    indexed = corpus if indexed_corpus is None else indexed_corpus
    store = InMemoryDocumentStore()
    store.write_documents([Document(id=key, content=text) for key, text in indexed.items()])
    pipeline = Pipeline()
    pipeline.add_component("retriever", InMemoryBM25Retriever(document_store=store, top_k=2))
    vectorizer = TfidfVectorizer(stop_words="english").fit(indexed.values())

    class LocalTfidf(BaseEmbedding):
        def _get_text_embedding(self, text):
            return vectorizer.transform([text]).toarray()[0].tolist()

        def _get_query_embedding(self, query):
            return self._get_text_embedding(query)

        async def _aget_query_embedding(self, query):
            return self._get_query_embedding(query)

    index = VectorStoreIndex([TextNode(id_=key, text=text) for key, text in indexed.items()], embed_model=LocalTfidf())
    vector_search = index.as_retriever(similarity_top_k=2)

    def as_document(key, text):
        assert indexed[key] == text
        return {"text": corpus[key], "source_id": key, "version": document_version}

    def haystack_search(request):
        result = pipeline.run({"retriever": {"query": request["search"]}})
        return {"documents": [as_document(doc.id, doc.content) for doc in result["retriever"]["documents"]]}

    def llama_search(request):
        if vectorizer.transform([request["search"]]).nnz == 0:
            return {"documents": []}
        result = vector_search.retrieve(request["search"])
        return {"documents": [as_document(item.node.node_id, item.node.get_content()) for item in result]}

    def answer(request):
        if not request["documents"]:
            return {"answer": "No supporting passage was retrieved."}
        question = set(words(request["query"])) - {"the", "of", "is", "a", "which", "what", "in"}
        sentences = re.split(r"(?<=[.!?])\s+", request["documents"][0]["text"])
        best = max(sentences, key=lambda s: len(set(words(s)) & question))
        return {"answer": best}

    graph = StateGraph(Request)
    graph.add_node("haystack", haystack_search)
    graph.add_node("llamaindex", llama_search)
    graph.add_node("answer", answer)
    graph.add_conditional_edges(START, lambda state: state["framework"], ["haystack", "llamaindex"])
    for name in ("haystack", "llamaindex"):
        graph.add_edge(name, "answer")
    graph.add_edge("answer", END)
    return graph.compile()


def run(dataset, root):
    raw = dataset.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DATA_SHA256:
        raise ValueError("Expected the pinned SQuAD 1.1 development split")
    root.mkdir(parents=True, exist_ok=False)
    corpus, labels, questions = {}, {}, []
    for article in json.loads(raw)["data"]:
        if article["title"] not in TITLES:
            continue
        for i, paragraph in enumerate(article["paragraphs"][:8]):
            passage = f'{article["title"]}/{i}'
            corpus[passage] = paragraph["context"]
            for qa in paragraph["qas"][:2]:
                questions.append((qa["id"], qa["question"]))
                labels[qa["question"]] = {"passage": passage, "answers": [a["text"] for a in qa["answers"]]}
    assert len(questions) == len(labels)
    (root / "squad-labels.json").write_text(json.dumps(labels))
    graph = make_graph(corpus)
    results = {}
    for framework in ("haystack", "llamaindex"):
        path = root / f"{framework}.jsonl"
        for release in ("baseline", "wrong-query"):
            for i, (sample, question) in enumerate(questions):
                # Search with a question from a different article to model a routing defect.
                other = questions[(i + len(questions) // 2) % len(questions)][1]
                assert labels[other]["passage"].split("/")[0] != labels[question]["passage"].split("/")[0]
                result = graph.invoke({"framework": framework, "query": question,
                                       "search": question if release == "baseline" else other})
                append_observation(path, release=release, request_id=sample, sample_id=sample, query=question,
                                   answer=result["answer"], documents=result["documents"])
        cli = [sys.executable, "-c", "from ragang.cli_script.entry import main; main()"]
        subprocess.run(cli + ["observe", "-F", framework, "--input", str(path), "--metrics", str(Path(__file__).resolve())],
                       cwd=root, check=True, capture_output=True)
        report = json.loads(subprocess.check_output(cli + ["compare", "-F", framework, "--json"], cwd=root))
        assert report["pairing"]["paired_query_count"] == len(questions)
        totals = {}
        for states in get_history(framework, project_root=root).values():
            assert len(states) == len(questions)
            counts = Counter()
            for state in states.values():
                release = state["run_metadata"]["release"]
                packet = state["snapshots"]["observed"][0]
                reference = labels[state["query"]]
                sources = packet["data"]["sources"]
                correct_passage = bool(sources) and sources[0]["source_id"] == reference["passage"]
                contains = contains_answer(state["gen"], reference["answers"])
                scores = {p["_Performance__metric"]: p["_Performance__score"] for p in packet["performances"]}
                assert scores["Annotated passage at rank 1"] == int(correct_passage)
                assert scores["Answer contains annotated span"] == int(contains)
                counts.update({"correct_passage": int(correct_passage), "contains_answer": int(contains)})
            totals[release] = dict(counts)
        deltas = {m["metric"]:m["delta"] for m in report["metrics"]}
        for metric, count in [("Annotated passage at rank 1", "correct_passage"), ("Answer contains annotated span", "contains_answer")]:
            difference = totals["wrong-query"][count] - totals["baseline"][count]
            assert difference < 0 and deltas[metric] == round(difference / len(questions), 6)
        results[framework] = totals
    print(json.dumps({"questions": len(questions), "passages": len(corpus), "frameworks": results}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("new_project", type=Path)
    args = parser.parse_args()
    run(args.dataset, args.new_project.resolve())
