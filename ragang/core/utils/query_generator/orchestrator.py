"""Test query generation, from loading documents to saving the questions."""

import json
import os
import logging
from typing import List, Union
from pathlib import Path
from datetime import datetime
from collections import Counter

from ragang.core.utils.cli import load_user_config
from ragang.core.utils.query_generator.models import Chunk, Query

from ragang.core.utils.query_generator.document_loader import DocumentProcessor
from ragang.core.utils.query_generator.content_analyzer import ContentAnalyzer
from ragang.core.utils.query_generator.scenario_generator import ScenarioGenerator
from ragang.core.utils.query_generator.query_generator import QueryGenerator

from ragang.adapters.llm_adapter import OpenAIAdapter, GeminiAdapter, OllamaLocalLLMAdapter

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class Orchestrator:
    """Run the query generation pipeline with the project settings."""

    def __init__(self):
        """Create the LLM adapter and the pipeline steps from ``settings.py``.

        Raises:
            ValueError: If ``LLM_PROVIDER`` is unknown or the Ollama host is not a loopback address.
        """
        self.USER_CONFIG = load_user_config()

        provider = getattr(self.USER_CONFIG, 'LLM_PROVIDER', 'gemini')
        if provider == 'ollama':
            from urllib.parse import urlsplit
            endpoint = getattr(self.USER_CONFIG, 'OLLAMA_HOST', '127.0.0.1:11434')
            if urlsplit(f'http://{endpoint}').hostname not in {'localhost', '127.0.0.1', '::1'}:
                raise ValueError('Local query generation requires a loopback endpoint')
            self.llm_adapter = OllamaLocalLLMAdapter(endpoint, self.USER_CONFIG.LLM_MODEL)
        elif provider == 'gemini':
            self.llm_adapter = GeminiAdapter(model_name=self.USER_CONFIG.LLM_MODEL, api_key=self.USER_CONFIG.API_KEY)
        elif provider == 'openai':
            self.llm_adapter = OpenAIAdapter(model_name=self.USER_CONFIG.LLM_MODEL, api_key=self.USER_CONFIG.API_KEY)
        else:
            raise ValueError('LLM_PROVIDER must be ollama, gemini, or openai')

        self.processor = DocumentProcessor()
        self.analyzer = ContentAnalyzer(llm_adapter=self.llm_adapter)
        self.scenario_gen = ScenarioGenerator(llm_adapter=self.llm_adapter)
        self.query_gen = QueryGenerator(llm_adapter=self.llm_adapter)

    def generate_queries(
            self,
            source: Union[str, List[Chunk]],
            output_path: str
    ) -> str:
        """Generate questions from documents and save them.

        Args:
            source: Directory of PDF files, or chunks that were prepared beforehand.
            output_path: JSON file to write.

        Returns:
            ``output_path``, or an empty string when there is nothing to process.

        Raises:
            FileNotFoundError: If the source directory does not exist.
            ValueError: If ``source`` is neither a path nor a list of chunks.
        """

        all_chunks: List[Chunk] = []
        doc_names: List[str] = []

        # 1. Load documents
        if isinstance(source, str):
            logger.info(f"입력이 디렉토리 경로입니다: {source}")
            if not os.path.exists(source):
                raise FileNotFoundError(f"지정된 디렉토리를 찾을 수 없습니다: {source}")

            doc_names = [p.name for p in sorted(list(Path(source).glob('*.[pP][dD][fF]')))]
            all_chunks, lookup_index = self.processor.chunker(
                text_addr=source,
                size=self.USER_CONFIG.CHUNK_SIZE,
                overlap=self.USER_CONFIG.CHUNK_OVERLAP,
                max_workers=self.USER_CONFIG.MAX_WORKERS
            )

        elif isinstance(source, list):
            # The chunks were prepared by the caller, so skip the loader.
            logger.info(f"입력이 청크 리스트({len(source)}개)입니다. DocumentProcessor를 건너뜁니다.")
            all_chunks = source
            unique_doc_indices = sorted(list(set(c.doc_idx for c in all_chunks)))
            doc_names = [f"doc_{i}" for i in unique_doc_indices]

        else:
            raise ValueError("source 인자는 '디렉토리 경로(str)' 또는 'Chunk 리스트(List[Chunk])'여야 합니다.")

        if not all_chunks:
            logger.warning("처리할 청크가 없습니다. 프로세스를 중단합니다.")
            return ""

        # The number of questions follows the number of pages.
        total_pages = len(set((c.doc_idx, c.page_idx) for c in all_chunks))
        num_total_queries = min(total_pages * self.USER_CONFIG.NUM_QUERIES_PER_PAGE, self.USER_CONFIG.MAX_NUM_QUERIES)
        logger.info(f"총 {total_pages} 페이지에 대해 약 {num_total_queries}개의 쿼리를 생성합니다.")

        # 2. Summarize and extract keywords
        logger.info("ContentAnalyzer를 시작합니다 (요약 및 키워드 생성)...")
        summaries = self.analyzer.summarize_chunks(all_chunks, max_workers=self.USER_CONFIG.MAX_WORKERS)
        keyword_index = self.analyzer.build_keyword_index(summaries)

        # 3. Create personas and scenarios
        logger.info("ScenarioGenerator를 시작합니다...")
        scenarios = self.scenario_gen.generate_scenarios(summaries)

        # 4. Generate questions
        logger.info(f"QueryGenerator를 시작합니다 (목표 쿼리 수: {num_total_queries})...")
        all_queries = self.query_gen.generate_all_queries_sync(
            all_chunks=all_chunks,
            summaries=summaries,
            keyword_index=keyword_index,
            scenarios=scenarios,
            num_total_queries=num_total_queries
        )

        # 5. Save the results
        logger.info(f"생성된 {len(all_queries)}개의 쿼리를 저장합니다: {output_path}")
        self._save_results_to_txt(all_queries, doc_names, output_path)

        logger.info("모든 작업이 완료되었습니다.")
        return output_path

    def _save_results_to_txt(self, queries: List[Query], doc_names: List[str], output_path: str):
        """Write the questions and their metadata as one JSON object.

        Args:
            queries: Generated questions.
            doc_names: Names of the source documents.
            output_path: File to write. Missing directories are created.
        """
        output_dir = os.path.dirname(output_path)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        with open(output_path, "w", encoding="utf-8") as f:
            output: dict = {}
            output['metadata'] = dict()
            output['query'] = list()

            output['metadata']['generated_from'] = ', '.join(doc_names)
            output['metadata']['generated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            output['metadata']['n_queries'] = len(queries)

            type_counts = Counter(q.type.value for q in queries)
            output['metadata']['query_types'] = {}
            for q_type, count in sorted(type_counts.items()):
                output['metadata']['query_types'][q_type] = count


            for i, q in enumerate(queries):
                query = {}
                query['idx'] = i + 1
                query['type'] = q.type.value
                query['query'] = q.query.replace('\n', ' ')
                if q.reference:
                    query['reference'] = q.reference
                if q.answer:
                    query['answer'] = q.answer
                output['query'].append(query)

            f.write(json.dumps(output, ensure_ascii=False))
