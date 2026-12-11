"""Check the inclusive cosine cutoff on identical and distinct KorQuAD TF-IDF vectors."""

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from ragang.metrics.builtin._validation import unit_embedding_rows
from ragang.metrics.builtin.retriever.non_llm_based import PrecisionMetric
from tests.fakes import MappingEmbeddingAdapter
from tests.integration.korean_lexical_retrieval import load_split


def measure(dataset):
    documents, _ = load_split(dataset)
    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 3), max_features=1024)
    vectors = vectorizer.fit_transform(documents).toarray()
    directions = unit_embedding_rows(vectors)
    adapter = MappingEmbeddingAdapter(dict(zip(documents, vectors)))
    precision = PrecisionMetric([], mode="embedding", threshold=1, embedding_adapter=adapter)
    report = {"documents": len(documents), "threshold": 1, "cases": {}}
    for case, offset in (("same_paragraph", 0), ("next_paragraph", 1)):
        legacy_matches = current_matches = 0
        for i, document in enumerate(documents):
            j = (i + offset) % len(documents)
            # Version 1's dot product, with the same one-row batch shape as evaluate().
            similarity = np.clip(directions[j:j + 1] @ directions[i], -1, 1)
            legacy_matches += int(similarity[0] >= 1)
            result = precision.evaluate([document], [documents[j]])
            assert result.did_eval
            current_matches += int(result.score)
        report["cases"][case] = {"legacy_matches": legacy_matches, "current_matches": current_matches}
    assert report["cases"]["same_paragraph"]["current_matches"] == len(documents)
    assert report["cases"]["next_paragraph"]["current_matches"] == 0
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    print(json.dumps(measure(parser.parse_args().dataset), indent=2))
