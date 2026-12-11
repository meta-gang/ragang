"""A real LangGraph with offline retrieval and generation. Run once per demo release."""

import argparse
from pathlib import Path
from typing import TypedDict
from uuid import uuid4

from langchain_core.documents import Document
from langgraph.graph import END, START, StateGraph

from ragang.observations import append_observation


class SupportRequest(TypedDict, total=False):
    query: str
    release: str
    documents: list[Document]
    answer: str


def retrieve(state: SupportRequest):
    return {"documents": [Document(page_content="환불 가능 기간 30일",
                                   metadata={"source_id": "refund-kr", "version": "v3"})]}


def generate(state: SupportRequest):
    # The candidate intentionally gives the wrong duration for the same evidence.
    days = 30 if state["release"] == "baseline" else 90
    return {"answer": f"구매 후 {days}일 이내에 환불할 수 있습니다."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("release", choices=["baseline", "candidate"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    graph = StateGraph(SupportRequest)
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", END)
    result = graph.compile().invoke({"query": "환불 가능 기간", "release": args.release})

    append_observation(
        args.output, request_id=str(uuid4()), release=args.release, sample_id="refund-period",
        query=result["query"], answer=result["answer"],
        documents=[{"text": doc.page_content, **doc.metadata} for doc in result["documents"]],
    )
    print(result["answer"])


if __name__ == "__main__":
    main()
