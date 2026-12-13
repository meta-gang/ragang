"""Data objects passed between the query generation steps."""

from dataclasses import dataclass
from typing import List
from enum import Enum


class QueryType(Enum):
    """Kinds of test questions that can be generated."""
    SIMPLE_SEARCH = "simple_search"  # look up a fact, e.g. "Which three risks did the latest Project Zeus report mention?"
    SIMPLE_EXPLN = "simple_expln"  # look up and explain, e.g. "What did firmware 2.1 improve on the Alpha-7 camera?"
    SIMPLE_TF = "simple_tf"  # check a statement, e.g. "Apple's latest smartphone is the iPhone 15, right?"
    COMPLEX_MULTI = "complex_multi"  # combine several steps, e.g. "Which campaign had the best ROI in Q3 2025, and why?"
    COMPLEX_COMP = "complex_comp"  # compare sources, e.g. "Compare the features of X-Widget and our Y-Widget."
    COMPLEX_INFER = "complex_infer"  # look up and infer, e.g. "Which news events moved company A's stock price?"
    COMPLEX_COND = "complex_cond"  # filter by a condition, e.g. "Explain only the Docker installation steps of the manual."


@dataclass
class Chunk:
    """A window of consecutive sentences and its position in the source.

    Attributes:
        chunk_idx: Index across all documents, or ``-1`` until it is assigned.
        doc_idx: Document index.
        page_idx: Page index inside the document.
        para_idx: Paragraph index inside the page.
        sentence_idx: Index of the first sentence inside the paragraph.
        text: Chunk text.
    """
    chunk_idx: int
    doc_idx: int
    page_idx: int
    para_idx: int
    sentence_idx: int
    text: str


@dataclass
class Query:
    """A generated question.

    Attributes:
        query: Question text.
        answer: Expected answer, or ``None`` for questions generated without a reference.
        type: Kind of question.
        reference: Indices of the chunks the question is based on, if any.
    """
    query: str
    answer: str | None
    type: QueryType
    reference: list[int] | None


@dataclass
class Scenario:
    """A persona and the tasks it wants to finish.

    Attributes:
        persona: Description of the asking person.
        scenarios: Tasks of that person.
    """
    persona: str
    scenarios: List[str]


@dataclass
class Explanation:
    """Summary of one page or one document.

    Attributes:
        index: Page or document index.
        explanation: Summary text.
        keywords: Extracted keywords.
        related_chunks: Indices of the summarized chunks.
    """
    index: int
    explanation: str
    keywords: List[str]
    related_chunks: List[int]


@dataclass
class DocSummary:
    """Summaries of one document.

    Attributes:
        docExplanation: Summary of the whole document.
        pageExplanations: Summary of each page.
    """
    docExplanation: Explanation
    pageExplanations: list[Explanation]
