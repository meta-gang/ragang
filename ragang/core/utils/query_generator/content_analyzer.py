"""Summaries and keywords extracted from document chunks with an LLM."""

from ragang.core.utils.cli import load_user_config
from ragang.core.utils.query_generator.prompts import prompt_summarize_chunks, prompt_summarize_summaries
from ragang.adapters.llm_adapter import BaseLLMAdapter
from ragang.core.utils.query_generator.models import Chunk, DocSummary, Explanation
import asyncio
import logging
import re
from collections import defaultdict
from typing import List, Dict, Set, Tuple

logger = logging.getLogger(__name__)


class ContentAnalyzer:
    """Summarize chunks and index their keywords.

    Chunks go through the LLM page by page, and the page summaries are then combined into
    one summary per document.
    """
    def __init__(self, llm_adapter: BaseLLMAdapter):
        """Load the user settings and keep the adapter.

        Args:
            llm_adapter: Adapter that answers the summary prompts.
        """
        self.llm_adapter = llm_adapter
        self.USER_CONFIG = load_user_config()
        pass

    async def _call_llm(self, prompts: List[str], max_workers: int = None) -> List[dict]:
        """Send a batch of prompts concurrently.

        Args:
            prompts: Prompts to send.
            max_workers: Number of concurrent requests. ``None`` uses ``MAX_WORKERS`` from the settings.

        Returns:
            One response per prompt, in order.
        """
        if max_workers is None:
            max_workers = self.USER_CONFIG.MAX_WORKERS
        queries = [""] * len(prompts)
        results = await self.llm_adapter.request_async_batch(prompts, queries, max_workers=max_workers)
        return results

    def _process_answers(self, responses: List[dict]) -> List[Tuple[str, List[str]]]:
        """Parse the summary and the keywords out of each response.

        Args:
            responses: Adapter responses. Failed calls may appear as exceptions.

        Returns:
            A ``(summary, keywords)`` pair per response, or ``("", [])`` when it failed or could not be parsed.
        """
        parsed_results: List[Tuple[str, List[str]]] = []
        for response_dict in responses:
            if isinstance(response_dict, Exception):
                logger.error("LLM 호출이 실패했습니다. 응답 본문은 기록하지 않습니다.")
                parsed_results.append(("", []))
                continue

            response_text = response_dict.get("text", "")

            summary_match = re.search(r"요약:\s*(.*?)(?=\n키워드:|$)", response_text, re.DOTALL)
            keywords_match = re.search(r"키워드:\s*\[(.*?)\]", response_text)

            if summary_match and keywords_match:
                summary = summary_match.group(1).strip()
                keywords_str = keywords_match.group(1)
                keywords = [k.strip() for k in keywords_str.split(',') if k.strip()]
                parsed_results.append((summary, keywords))
            else:
                logger.error("LLM 응답 파싱에 실패했습니다. 응답 본문은 기록하지 않습니다.")
                parsed_results.append(("", []))

        return parsed_results

    def summarize_chunks(self, all_chunks: List[Chunk], max_workers: int = 10) -> List[DocSummary]:
        """Summarize every page and every document.

        Runs the asynchronous LLM calls to completion, so it must not be called from a running event loop.

        Args:
            all_chunks: Chunks produced by ``DocumentProcessor``.
            max_workers: Number of concurrent LLM requests.

        Returns:
            One summary per document, ordered by document index.
        """
        if not all_chunks:
            return []

        grouped_chunks: Dict[int, Dict[int, List[Chunk]]] = defaultdict(lambda: defaultdict(list))
        for chunk in all_chunks:
            grouped_chunks[chunk.doc_idx][chunk.page_idx].append(chunk)

        doc_summaries: List[DocSummary] = []

        for doc_idx in sorted(grouped_chunks.keys()):
            page_explanations: List[Explanation] = []
            page_prompts: List[str] = []
            page_chunk_indices_map: Dict[int, List[int]] = {}

            for page_idx in sorted(grouped_chunks[doc_idx].keys()):
                chunks_on_page = sorted(grouped_chunks[doc_idx][page_idx], key=lambda c: c.chunk_idx)

                all_sentences = []
                for chunk in chunks_on_page:
                    # Split sentences on a period followed by a space.
                    sentences = [s.strip() for s in chunk.text.split('. ') if s.strip()]
                    all_sentences.extend(sentences)

                # dict.fromkeys drops duplicates while keeping the order.
                unique_sentences = list(dict.fromkeys(all_sentences))
                page_text = ". ".join(unique_sentences)
                if page_text:  # split() removed the final period
                    page_text += "."

                page_chunk_indices_map[page_idx] = [chunk.chunk_idx for chunk in chunks_on_page]
                page_prompts.append(prompt_summarize_chunks.format(text=page_text))

            page_llm_responses = asyncio.run(self._call_llm(page_prompts, max_workers=max_workers))
            parsed_page_results = self._process_answers(page_llm_responses)

            for i, (page_idx, chunk_indices) in enumerate(sorted(page_chunk_indices_map.items())):
                summary, keywords = parsed_page_results[i]
                page_explanations.append(
                    Explanation(index=page_idx, explanation=summary, keywords=keywords, related_chunks=chunk_indices))

            combined_page_summaries_text = "\n".join([exp.explanation for exp in page_explanations])
            doc_level_prompt = prompt_summarize_summaries.format(text=combined_page_summaries_text)

            doc_llm_response = asyncio.run(self._call_llm([doc_level_prompt], max_workers=1))
            parsed_doc_result = self._process_answers(doc_llm_response)[0]

            doc_summary_text, doc_keywords = parsed_doc_result

            all_doc_chunks_indices = [chunk.chunk_idx for page_idx in sorted(grouped_chunks[doc_idx].keys()) for chunk
                                      in grouped_chunks[doc_idx][page_idx]]

            doc_explanation = Explanation(index=doc_idx, explanation=doc_summary_text, keywords=doc_keywords,
                                          related_chunks=sorted(list(set(all_doc_chunks_indices))))

            doc_summaries.append(DocSummary(docExplanation=doc_explanation, pageExplanations=page_explanations))

        return doc_summaries

    def build_keyword_index(self, summaries: List[DocSummary]) -> Dict[str, List[int]]:
        """Build an inverted index from keyword to chunk indices.

        Keywords are lowercased and stripped before they are indexed.

        Args:
            summaries: Result of ``summarize_chunks``.

        Returns:
            A mapping such as ``{"keyword": [1, 5, 10]}`` with sorted chunk indices.
        """

        keywordSearch_set: Dict[str, Set[int]] = defaultdict(set)

        for docSummary in summaries:

            # Index page summaries only. A document summary relates to every chunk of
            # the document, which is too broad to be useful.
            for explanation in docSummary.pageExplanations:
                keywords = explanation.keywords
                related_chunks = explanation.related_chunks

                for keyword in keywords:
                    normalized_keyword = keyword.lower().strip()

                    if normalized_keyword:
                        keywordSearch_set[normalized_keyword].update(related_chunks)

        # Sort so the result does not depend on set ordering.
        keywordSearch_list: Dict[str, List[int]] = {
            keyword: sorted(list(chunks_set))
            for keyword, chunks_set in keywordSearch_set.items()
        }

        return keywordSearch_list
