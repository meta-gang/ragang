"""Convert a captured request into the single-turn input formats used by Ragas and RAGChecker."""

from ragang.metrics.builtin._validation import valid_text, valid_texts
from ragang.observations import _normalize


def _single_turn(event, standalone_query):
    row = _normalize(event)
    if standalone_query is not None and not valid_text(standalone_query):
        raise ValueError("standalone_query must be nonblank text")
    if row.get("conversation") and standalone_query is None:
        raise ValueError("Supply a standalone_query that resolves this follow-up for a single-turn evaluator")
    return row, standalone_query or row["query"]


def to_ragas_sample(event, *, reference=None, reference_ids=None, standalone_query=None):
    """Return keyword arguments for ragas.SingleTurnSample. Unobserved fields stay absent."""
    row, query = _single_turn(event, standalone_query)
    sample = {"user_input": query}
    if row["answer"] is not None:
        sample["response"] = row["answer"]
    if "documents" in row:
        docs = row["documents"]
        sample["retrieved_contexts"] = [doc["text"] for doc in docs]
        if all("source_id" in doc for doc in docs):
            sample["retrieved_context_ids"] = [doc["source_id"] for doc in docs]
    if reference is not None:
        if not valid_text(reference):
            raise ValueError("reference must be nonblank text")
        sample["reference"] = reference
    if reference_ids is not None:
        if not valid_texts(reference_ids, minimum=0) or len(set(reference_ids)) != len(reference_ids):
            raise ValueError("reference_ids must contain distinct, nonblank document IDs")
        sample["reference_context_ids"] = list(reference_ids)
    return sample


def to_ragchecker_result(event, *, reference, standalone_query=None):
    """Return one result for RAGChecker's results array using an independently supplied reference answer."""
    row, query = _single_turn(event, standalone_query)
    if not valid_text(reference) or row["answer"] is None or "documents" not in row:
        raise ValueError("RAGChecker requires a reference answer, a response and recorded retrieved documents")
    docs = [{"doc_id": doc.get("source_id"), "text": doc["text"]} for doc in row["documents"]]
    return {"query_id": row["request_id"], "query": query, "gt_answer": reference,
            "response": row["answer"], "retrieved_context": docs}
