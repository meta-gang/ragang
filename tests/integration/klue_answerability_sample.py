"""Prepare a reproducible, balanced human-annotated Korean context-answerability sample.

The KLUE-MRC development split must be supplied locally. The emitted JSONL
contains original passages and labels; only the selection code belongs in Git.
"""

import argparse
import hashlib
import json
from pathlib import Path


DATA_SHA256 = "b31bb073e47cdeb19f2f1bae03d916ecabf945140334c75842d6994f700d4f47"
DATA_URL = ("https://github.com/KLUE-benchmark/KLUE/raw/"
            "3efd98708a40ff49251fddde35453f8fbb11f536/"
            "klue_benchmark/klue-mrc-v1.1/klue-mrc-v1.1_dev.json")


def prepare(dataset: Path, output: Path, *, size: int, max_context_chars: int):
    if size < 4 or size % 4 or max_context_chars < 1:
        raise ValueError("size must be a positive multiple of four and the length limit must be positive")
    raw = dataset.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DATA_SHA256:
        raise ValueError(f"Use the pinned KLUE-MRC v1.1 development split at {DATA_URL}")
    groups = {1: [], 2: [], 3: []}
    for article in json.loads(raw)["data"]:
        for paragraph in article["paragraphs"]:
            context = paragraph["context"]
            if len(context) > max_context_chars:
                continue
            for question in paragraph["qas"]:
                kind = question["question_type"]
                if question["is_impossible"] is not (kind == 3):
                    raise ValueError("Inconsistent KLUE-MRC annotation")
                groups[kind].append({
                    "request_id": question["guid"],
                    "query": question["question"],
                    "documents": [context],
                    "answerable": not question["is_impossible"],
                    "stratum": f"klue-mrc-type-{kind}",
                })
    selected = []
    used = set()
    for kind, target in ((1, size // 4), (2, size // 4), (3, size // 2)):
        group = sorted(groups[kind], key=lambda row: hashlib.sha256(row["request_id"].encode()).digest())
        added = 0
        for row in group:
            passage = row["documents"][0]
            if passage in used:
                continue
            used.add(passage)
            selected.append(row)
            added += 1
            if added == target:
                break
        if added < target:
            raise ValueError(f"Too few eligible distinct passages in stratum {kind}")
    with output.open("x", encoding="utf-8") as destination:
        for row in selected:
            print(json.dumps(row, ensure_ascii=False), file=destination)
    print(f"Wrote {len(selected)} questions with {len(used)} distinct complete passages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--size", type=int, default=12)
    parser.add_argument("--max-context-chars", type=int, default=1000,
                        help="Exclude longer passages before sampling; no answer text or context is truncated")
    args = parser.parse_args()
    prepare(args.dataset, args.output, size=args.size, max_context_chars=args.max_context_chars)
