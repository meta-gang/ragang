"""Long documents are analyzed completely, in bounded time and only once per request."""

import time
import unittest
from collections import Counter
from unittest.mock import patch

from ragang.metrics.builtin import text_analysis
from ragang.metrics.builtin.retriever.non_llm_based import (
    JaccardSimilarityMetric, KeywordMatchingMetric, QueryTermCoverageMetric,
)
from ragang.metrics.builtin.text_analysis import TextAnalyzer, kiwi_available

SENTENCES = [f"제{n}조 휴가 신청은 사용일 {n}일 전까지 인사팀에 제출해야 하며, 기한이 지나면 반려될 수 있습니다. "
             f"Request {n} is filed before the deadline.\n员工每年享有带薪年假{n}天。\n" for n in range(1, 400)]
DOCUMENT = "".join(SENTENCES)


def fresh_cache(capacity=500_000):
    return patch.object(text_analysis, "_cache", text_analysis._AnalysisCache(capacity))


class LongDocumentTests(unittest.TestCase):
    def test_parts_rebuild_the_text_and_respect_the_limit(self):
        for text in ("", "가", DOCUMENT, "가" * 35_000, "가 " * 20_000, "\n" * 25_000):
            parts = text_analysis._chunks(text)
            self.assertEqual("".join(parts), text)
            self.assertLessEqual(max(map(len, parts)), text_analysis.KIWI_CHUNK_CHARS)
            self.assertTrue(all(parts) or text == "")
        self.assertTrue(all(part.endswith("\n") for part in text_analysis._chunks(DOCUMENT)))

    @unittest.skipUnless(kiwi_available(), "kiwipiepy is optional")
    def test_divided_analysis_equals_the_analysis_of_the_whole_text(self):
        analyzer = TextAnalyzer("auto")
        self.assertGreater(len(DOCUMENT), 4 * text_analysis.KIWI_CHUNK_CHARS)
        with patch.object(text_analysis, "KIWI_CHUNK_CHARS", len(DOCUMENT)):
            whole = analyzer.tokens(DOCUMENT)
        self.assertEqual(analyzer.tokens(DOCUMENT), whole)

    def test_counts_equal_tokens_with_and_without_the_cache(self):
        for backend in ("regex", "auto", "whitespace"):
            for stopwords in (True, False, ["휴가"]):
                analyzer = TextAnalyzer(backend, stopwords=stopwords)
                with fresh_cache():
                    for _ in range(2):
                        self.assertEqual(analyzer.term_counts(DOCUMENT), Counter(analyzer.tokens(DOCUMENT)))

    def test_metrics_of_one_request_analyze_a_document_once(self):
        metrics = [metric([], tokenizer="regex") for metric in
                   (KeywordMatchingMetric, JaccardSimilarityMetric, QueryTermCoverageMetric)]
        metrics.append(JaccardSimilarityMetric([], tokenizer="regex", stopwords=False))
        with fresh_cache(), patch.object(TextAnalyzer, "_pieces", autospec=True, side_effect=TextAnalyzer._pieces) as pieces:
            for metric in metrics:
                self.assertTrue(metric.evaluate("휴가 신청", [DOCUMENT]).did_eval)
        self.assertEqual(pieces.call_count, 2)  # the question and the document

    def test_cache_is_bounded_and_keeps_no_text(self):
        with fresh_cache(100):
            analyzer = TextAnalyzer("regex")
            for index in range(50):
                analyzer.term_counts(f"문서{index} 비밀 내용")
            cache = text_analysis._cache
            self.assertLessEqual(cache._size, 100)
            self.assertEqual(cache._size, sum(size for _, size in cache._entries.values()))
            self.assertNotIn("문서49 비밀 내용", repr(list(cache._entries)))

    def test_a_million_character_document_is_scored_in_full(self):
        document = DOCUMENT * (1_000_000 // len(DOCUMENT) + 1) + " 마지막단서"
        with fresh_cache():
            started = time.monotonic()
            result = QueryTermCoverageMetric([]).evaluate("마지막단서 마지막단서", [document])
            elapsed = time.monotonic() - started
        self.assertEqual(result.score, 100)
        # Takes about three seconds. The limit leaves room for a busy machine.
        self.assertLess(elapsed, 90)

    @unittest.skipUnless(kiwi_available(), "kiwipiepy is optional")
    def test_kiwi_never_receives_a_long_text(self):
        # The time Kiwi needs rises much faster than the length of a text.
        kiwi = text_analysis._kiwi()
        received = []

        class Recorder:
            @staticmethod
            def tokenize(parts):
                received.extend(parts)
                return kiwi.tokenize(parts)

        with patch.object(text_analysis, "_kiwi", return_value=Recorder):
            TextAnalyzer("kiwi").tokens(DOCUMENT)
        self.assertEqual("".join(received), TextAnalyzer._normalize(DOCUMENT))
        self.assertLessEqual(max(map(len, received)), text_analysis.KIWI_CHUNK_CHARS)


if __name__ == "__main__":
    unittest.main()
