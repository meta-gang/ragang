"""Exercise the real retrievers on the labeled Korean company passages, then check saved observations."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path

from observed_frameworks import make_graph
from ragang.core.utils.cli import get_history
from ragang.metrics.builtin.retriever.ranking import RankedRetrievalMetric
from ragang.metrics.builtin.text_analysis import TextAnalyzer
from ragang.observations import ObservationEvaluator


CORPUS = Path(__file__).resolve().parents[2] / "examples/korean_judge/company_sources.json"


def run(path, project):
    snapshot = path.read_bytes()
    fixture = json.loads(snapshot)
    version = sha256(snapshot).hexdigest()
    project.mkdir(parents=True, exist_ok=False)
    labels, corpus = {}, {}
    for case in fixture["cases"]:
        source = fixture["sources"][case["source"]]
        assert source["url"] and source["snapshot"] and case["lines"]
        key = f"{case['source']}/{case['id']}"
        corpus[key] = case["document"]
        labels[case["id"]] = {key: 1}
    n = len(fixture["cases"])
    assert len(labels) == len(corpus) == len({row["id"] for row in fixture["cases"]}) == n
    report = {"corpus_sha256": version, "questions": n, "retrieval": {}}
    saved_ranks = {}
    settings = [("Recall", 1), ("Recall", 2), ("RR", 2), ("nDCG", 2)]
    metrics = [RankedRetrievalMetric(["observed.sample_id", "observed.documents"], qrels=labels, measure=name, k=k)
               for name, k in settings]
    kiwi = TextAnalyzer("kiwi")
    for processing in ("native", "kiwi"):
        indexed = corpus if processing == "native" else {key: " ".join(kiwi.tokens(text)) for key, text in corpus.items()}
        graph = make_graph(corpus, indexed_corpus=indexed, document_version=version)
        for framework in ("haystack", "llamaindex"):
            expected = {}
            flow = f"{framework}-{processing}"
            evaluator = ObservationEvaluator(flow, metrics, project_root=project)
            for case in fixture["cases"]:
                query = case["query"]
                search = query if processing == "native" else " ".join(kiwi.tokens(query))
                result = graph.invoke({"framework": framework, "query": query, "search": search})
                documents = result["documents"]
                assert len(documents) <= 2 and len({d["source_id"] for d in documents}) == len(documents)
                for document in documents:
                    assert document["version"] == version
                    assert document["text"] == corpus[document["source_id"]]
                assert evaluator.record(dict(request_id=case["id"], sample_id=case["id"], release=processing,
                                             query=query, documents=documents, answer=result["answer"]))
                expected[case["id"]] = (documents, result["answer"])

            states, = get_history(flow, project_root=project).values()
            assert set(states) == expected.keys()
            counts = Counter()
            ranks = {}
            for case in fixture["cases"]:
                key = case["id"]
                state = states[key]
                packet = state["snapshots"]["observed"][0]
                data = packet["data"]
                documents = [dict(source, text=text) for source, text in zip(data["sources"], data["ret_docs"], strict=True)]
                assert (documents, state["gen"]) == expected[key]
                assert state["query"] == case["query"] and state["sample_id"] == key
                ids = [d["source_id"] for d in documents]
                gold, = labels[key]
                rank = ids.index(gold) + 1 if gold in ids else 3
                ranks[key] = rank
                scores = [float(rank == 1), float(rank <= 2), 1 / rank if rank <= 2 else 0,
                          1 / math.log2(rank + 1) if rank <= 2 else 0]
                for metric, score, performance in zip(metrics, scores, packet["performances"], strict=True):
                    assert performance["_Performance__metric"] == metric.result_name
                    assert performance["_Performance__did_eval"] and math.isclose(performance["_Performance__score"], score)
                for k in (1, 2):
                    counts[f"top_{k}"] += rank <= k
                counts["same_source_but_wrong_first_passage"] += bool(
                    ids and rank != 1 and ids[0].split("/")[0] == case["source"])
                counts["requests_with_sources_checked"] += 1
                counts["returned_sources_checked"] += len(documents)
            report["retrieval"][flow] = dict(counts)
            saved_ranks[flow] = ranks
    report["kiwi"] = kiwi.describe()
    report["paired_rank_within_top_two"] = {}
    for framework in ("haystack", "llamaindex"):
        baseline, candidate = (saved_ranks[f"{framework}-{p}"] for p in ("native", "kiwi"))
        report["paired_rank_within_top_two"][framework] = {
            "better": sum(candidate[key] < rank for key, rank in baseline.items()),
            "same": sum(candidate[key] == rank for key, rank in baseline.items()),
            "worse": sum(candidate[key] > rank for key, rank in baseline.items()),
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_project", type=Path)
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    args = parser.parse_args()
    run(args.corpus, args.new_project.resolve())
