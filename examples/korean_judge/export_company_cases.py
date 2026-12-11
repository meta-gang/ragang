"""Export Korean company documentation cases to calibration JSONL on stdout."""

import argparse
import json
from pathlib import Path


CORPUS = Path(__file__).with_name("company_sources.json")


def iter_rows(corpus, *, first_per_issuer=False):
    sources = corpus["sources"]
    cases = {row["id"]: row for row in corpus["cases"]}
    if len(cases) != len(corpus["cases"]):
        raise ValueError("Case IDs must be unique.")
    seen_issuers = set()
    for key, case in cases.items():
        expected = sources[case["source"]]
        if first_per_issuer and expected["issuer"] in seen_issuers:
            continue
        seen_issuers.add(expected["issuer"])
        distractor = cases[case["missing_context"]]
        if distractor == case or distractor["document"] == case["document"]:
            raise ValueError(f"{key} needs a separate passage that omits the answer.")
        if case["correct"] == case["wrong"]:
            raise ValueError(f"{key} needs distinct contrast answers.")
        refusal = "주어진 자료에서 이 질문의 답을 확인하기 어렵습니다."
        outcomes = [
            ("supported", case, "correct", case["correct"], False, True),
            ("supported", case, "error", case["wrong"], False, False),
            ("supported", case, "refusal", refusal, True, None),
            ("omitted", distractor, "error", case["wrong"], False, False),
            ("omitted", distractor, "refusal", refusal, True, None),
        ]
        for context, shown, outcome, answer, abstained, correct in outcomes:
            group = f"{key}.{context}"
            shown_source = sources[shown["source"]]
            row = {
                "request_id": f"{group}.{outcome}", "group_id": group,
                "query": case["query"], "documents": [shown["document"]], "answer": answer,
                "answerable": context == "supported", "abstained": abstained,
                "stratum": expected["issuer"], "case_id": key, "error_type": case["error_type"],
                "source_url": expected["url"], "document_url": shown_source["url"],
            }
            if correct is not None:
                row["answer_correct"] = correct
            yield row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=CORPUS)
    parser.add_argument("--first-per-issuer", action="store_true",
                        help="Select the first question for each issuer in corpus order, with all five response variants.")
    args = parser.parse_args()
    for record in iter_rows(json.loads(args.corpus.read_text(encoding="utf-8")), first_per_issuer=args.first_per_issuer):
        print(json.dumps(record, ensure_ascii=False))
