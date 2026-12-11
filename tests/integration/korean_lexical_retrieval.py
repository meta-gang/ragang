"""Rank KorQuAD 1.0 dev paragraphs by RAGANG's single-document lexical Jaccard.

Usage: python tests/integration/korean_lexical_retrieval.py KorQuAD_v1.0_dev.json
The optional ragang[ko] extra is required to measure the Kiwi backend.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.metrics.builtin.text_analysis import TextAnalyzer


DATA_SHA256 = "25ffeb51e6c51ec02c071b60a10188e10005c144110f0d876b26079d80a35bdf"
DATA_URL = ("https://github.com/korquad/korquad.github.io/raw/"
            "61d7d6682948375dd8f06ef27e788fd19982af38/dataset/KorQuAD_v1.0_dev.json")


def load_split(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DATA_SHA256:
        raise ValueError(f"Use the pinned development split from {DATA_URL}")
    documents = []
    indices = {}
    questions = []
    for article in json.loads(raw)["data"]:
        for paragraph in article["paragraphs"]:
            context = paragraph["context"]
            if context not in indices:
                indices[context] = len(documents)
                documents.append(context)
            # Use one question per source paragraph so paragraphs with many annotations
            # don't dominate the benchmark. Selection is independent of retrieval scores.
            if not paragraph["qas"]:
                continue
            qa = paragraph["qas"][0]
            assert any(context[a["answer_start"]:a["answer_start"] + len(a["text"])] == a["text"]
                       for a in qa["answers"])
            questions.append((qa["question"], indices[context]))
    return documents, questions


def evaluate(backend, documents, questions):
    analyzer = TextAnalyzer(backend)
    metric = JaccardSimilarityMetric([], tokenizer=backend)
    index = [analyzer.terms(doc) for doc in documents]
    counts = Counter()
    ranks = []
    for i, (question, correct) in enumerate(questions):
        query = analyzer.terms(question)
        # Cache document terms and compute the same IoU as evaluate(query, [doc]).
        scores = []
        for terms in index:
            common = len(terms & query)
            scores.append(common / (len(terms) + len(query) - common) if terms and query else None)
        gold = scores[correct]
        if i % 32 == 0:
            for j in (correct, (correct + 1) % len(documents)):
                measured = metric.evaluate(question, [documents[j]]).score
                expected = scores[j]
                assert ((measured is None and expected is None) or
                        (expected is not None and abs(measured - 100 * expected) < 1e-10))
        if gold is None or gold == 0:
            counts["unmeasured" if gold is None else "no_gold_overlap"] += 1
            ranks.append(len(index) + 1)
            continue
        higher = sum(score is not None and score > gold for score in scores)
        equal = scores.count(gold)
        ranks.append(1 + higher + (equal - 1) / 2)
        if higher == 0:
            counts["unique_top_1" if equal == 1 else "tied_at_top"] += 1
        if higher + equal <= 5:
            counts["guaranteed_top_5"] += 1
    return {"analyzer": analyzer.describe(), **{name: counts[name] for name in
            ("unique_top_1", "tied_at_top", "guaranteed_top_5", "no_gold_overlap", "unmeasured")}}, ranks


def main(path):
    documents, questions = load_split(path)
    report = {"questions": len(questions), "unique_paragraphs": len(documents), "metrics": {}}
    ranks = {}
    for backend in ("whitespace", "regex", "kiwi"):
        report["metrics"][backend], ranks[backend] = evaluate(backend, documents, questions)
    for previous in ("whitespace", "regex"):
        paired = list(zip(ranks[previous], ranks["kiwi"]))
        report[f"kiwi_vs_{previous}"] = {
            "improved_rank": sum(b < a for a, b in paired),
            "same_rank": sum(b == a for a, b in paired),
            "worse_rank": sum(b > a for a, b in paired),
        }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    main(parser.parse_args().dataset)
