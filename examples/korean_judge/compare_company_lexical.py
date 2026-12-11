"""Check how RAGANG lexical metrics rank correct and incorrect answer variants."""

from collections import Counter
import json

from export_company_cases import CORPUS
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric


def compare(cases, tokenizer):
    metric = JaccardSimilarityMetric([], tokenizer=tokenizer)
    counts = Counter()
    examples = []
    for case in cases:
        scores = [
            metric.evaluate(case[answer], [case["document"]]).score
            for answer in ("correct", "wrong")
        ]
        correct, wrong = scores
        if correct is None or wrong is None:
            outcome = "unmeasured"
        elif correct == wrong:
            outcome = "tied"
        elif correct > wrong:
            outcome = "correct_ranked_higher"
        else:
            outcome = "wrong_ranked_higher"
        counts[outcome] += 1
        examples.append({"case": case["id"], "correct": correct, "wrong": wrong, "outcome": outcome})
    return {"analyzer": metric.lexical_analyzer, "counts": dict(counts), "cases": examples}


if __name__ == "__main__":
    cases = json.loads(CORPUS.read_text(encoding="utf-8"))["cases"]
    print(json.dumps([compare(cases, name) for name in ("whitespace", "regex", "kiwi")],
                     indent=2, ensure_ascii=False))
