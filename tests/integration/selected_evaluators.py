"""Exercise real Haystack and LlamaIndex RAGs with the dashboard's evaluator selection.

Use a framework environment for 'prepare' and a RAGANG evaluator environment for 'check'.
"""

import argparse
import json
from pathlib import Path

from observed_frameworks import make_graph
from ragang.core.utils.cli import get_history
from ragang.observations import append_observation, ObservationEvaluator
from ragang.toolkits.catalog import METRICS
from ragang.toolkits.replay import evaluate_run
from ragang.toolkits.selection import Selection, SelectionStore


def prepare(root):
    root.mkdir(parents=True, exist_ok=True)
    feed = root / "requests.jsonl"
    if feed.exists():
        raise ValueError("Choose a directory without requests.jsonl")
    corpus = {"travel": "출장 식비의 한도는 하루 5만 원입니다.", "leave": "휴가 신청 기한은 출발 3일 전입니다.",
              "delivery": "배송에는 2일이 걸립니다."}
    graph = make_graph(corpus, document_version="example-v1")
    for framework, doc, query in (("haystack", "travel", "출장 식비의 한도는 얼마인가요?"),
                                  ("llamaindex", "leave", "휴가 신청 기한은 언제인가요?")):
        output = graph.invoke({"query": query, "search": query, "framework": framework})
        append_observation(feed, request_id=framework, release=framework, query=query, answer=output["answer"],
                           documents=output["documents"], reference_ids=[doc], reference=corpus[doc])


def check(root, endpoint, model):
    selection = Selection.parse(dict(metrics=list(METRICS), endpoint=endpoint, model=model))
    SelectionStore(root, "support").save(selection)
    worker = ObservationEvaluator("support", [], project_root=root)
    events = [json.loads(line) for line in (root / "requests.jsonl").read_text().splitlines()]
    for row in events:
        worker.record(row)
    history = get_history("support", project_root=root)
    for key, states in history.items():
        state = next(iter(states.values()))
        if state["run_metadata"].get("evaluation_source"):
            continue
        results = {p["_Performance__metric"]: p for p in state["snapshots"]["observed"][0]["performances"]}
        assert set(results) == {m.name for m in METRICS.values()}
        assert results["Ragas · Exact Match"]["_Performance__score"] == 1
        assert results["Ragas · ID Context Recall"]["_Performance__score"] == 1
        assert results["Ragas · ID Context Precision"]["_Performance__score"] == 0.5
        for p in results.values():
            if not p["_Performance__did_eval"]:
                assert p["_Performance__score"] is None and p["_Performance__failure"]["type"] == "insufficient_input", p
        assert results["RAGChecker · Faithfulness"]["_Performance__evidence"]
        print(state["q_id"], {name: p["_Performance__score"] for name, p in results.items()})
        # Historical replay shares the same adapter and does not call either RAG again.
        ids = Selection.parse({"metrics": ["ragas.id_precision"]})
        first = evaluate_run(root, "support", key, ids)
        again = evaluate_run(root, "support", key, ids)
        assert again["run_id"] == first["run_id"] and again["saved"] == 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["prepare", "check"])
    p.add_argument("root", type=Path)
    p.add_argument("--endpoint", default="http://127.0.0.1:11434/v1")
    p.add_argument("--model")
    args = p.parse_args()
    if args.command == "prepare":
        prepare(args.root)
    else:
        check(args.root, args.endpoint, args.model)
