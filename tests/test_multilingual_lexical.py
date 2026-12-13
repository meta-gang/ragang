"""Lexical metrics score every language the same way: shared words count, real text is never empty."""

import contextlib
import io
import unittest
from unittest.mock import patch

from ragang.cli_script.compare.main import _print_report
from ragang.comparison import compare_runs
from ragang.evaluator import evaluator_provenance
from ragang.metrics.builtin import text_analysis
from ragang.metrics.builtin.retriever.non_llm_based import (
    JaccardSimilarityMetric, KeywordMatchingMetric, PrecisionMetric, QueryTermCoverageMetric,
)
from ragang.metrics.builtin.text_analysis import TextAnalyzer, icu_available, kiwi_available, sudachi_available

# (question, matching document, unrelated document)
SAMPLES = {
    "ko": ("휴가 신청 기한", "휴가는 사용일 3일 전까지 신청하며 기한이 지나면 반려된다.", "서버 비밀번호를 분기마다 변경한다."),
    "en": ("vacation request deadline", "Submit the vacation request before the deadline.", "Rotate server passwords."),
    "zh-Hans": ("带薪年假天数", "员工入职满一年后，每年享有带薪年假10天。", "服务器密码应当定期更换。"),
    "zh-Hant": ("退款政策", "臺灣的退款政策：購買後14天內可以申請。", "伺服器密碼必須定期更換。"),
    "ja": ("有給休暇の日数", "有給休暇は入社後6か月で10日付与されます。", "サーバーのパスワードを変更してください。"),
    "de": ("Frist für den Urlaub", "Der Urlaub ist vor Ablauf der Frist zu beantragen.", "Passwörter regelmäßig ändern."),
    "fr": ("délai de remboursement", "Le délai de remboursement est de 14 jours.", "Changez votre mot de passe."),
    "es": ("plazo de devolución", "El plazo de devolución es de 14 días.", "Cambie su contraseña."),
    "ru": ("срок возврата товара", "Срок возврата товара составляет 14 дней.", "Меняйте пароль каждый квартал."),
    "ar": ("مدة استرداد المبلغ", "مدة استرداد المبلغ هي 14 يوما.", "غيّر كلمة المرور بانتظام."),
    "he": ("תקופת החזר כספי", "תקופת החזר כספי היא 14 ימים.", "יש להחליף סיסמה."),
    "hi": ("वापसी की अवधि", "वापसी की अवधि 14 दिन है।", "पासवर्ड नियमित रूप से बदलें।"),
    "th": ("ระยะเวลาคืนเงิน", "ระยะเวลาคืนเงินคือ 14 วัน", "เปลี่ยนรหัสผ่านทุกไตรมาส"),
    "vi": ("lý do từ chối hoàn tiền", "Nêu rõ lý do từ chối hoàn tiền cho khách hàng.", "Đổi mật khẩu thường xuyên."),
    "el": ("προθεσμία επιστροφής", "Η προθεσμία επιστροφής είναι 14 ημέρες.", "Αλλάξτε τον κωδικό."),
    "lo": ("ພະນັກງານ", "ພະນັກງານມີສິດລາພັກປະຈຳປີ", "ປ່ຽນລະຫັດຜ່ານ"),
    "km": ("សេរីភាព", "មនុស្សទាំងអស់កើតមកមានសេរីភាព", "ប្តូរពាក្យសម្ងាត់"),
    "my": ("လွတ်လပ်", "လူတိုင်းသည်တူညီလွတ်လပ်သော", "စကားဝှက်ကိုပြောင်းပါ"),
    "ta": ("பணம் திரும்ப", "பணம் திரும்ப 14 நாட்கள் ஆகும்", "கடவுச்சொல்லை மாற்றவும்"),
}


def backends():
    return ("regex", "auto")


class MultilingualTests(unittest.TestCase):
    def test_every_language_produces_terms_and_rewards_the_matching_document(self):
        for backend in backends():
            for language, (query, relevant, unrelated) in SAMPLES.items():
                with self.subTest(language=language, backend=backend):
                    self.assertTrue(TextAnalyzer(backend).tokens(relevant))
                    for metric in (QueryTermCoverageMetric, JaccardSimilarityMetric, KeywordMatchingMetric):
                        match = metric([], tokenizer=backend).evaluate(query, [relevant])
                        other = metric([], tokenizer=backend).evaluate(query, [unrelated])
                        self.assertTrue(match.did_eval and other.did_eval)
                        self.assertGreater(match.score, other.score)
                    self.assertEqual(
                        PrecisionMetric([], tokenizer=backend).evaluate([relevant, unrelated], [relevant]).score, 0.5)

    def test_combining_marks_stay_inside_words(self):
        analyzer = TextAnalyzer("regex")
        self.assertEqual(analyzer.tokens("हिन्दी में शिक्षा"), ["हिन्दी", "में", "शिक्षा"])
        self.assertEqual(analyzer.tokens("பிறிவியினர் சகலரும்"), ["பிறிவியினர்", "சகலரும்"])
        pairs = analyzer.tokens("การศึกษา")
        self.assertFalse([pair for pair in pairs if text_analysis.unicodedata.category(pair[0]) == "Mn"])

    def test_optional_vowel_signs_do_not_hide_matches(self):
        analyzer = TextAnalyzer("regex")
        self.assertEqual(analyzer.tokens("كَلِمَة"), analyzer.tokens("كلمة"))
        self.assertEqual(analyzer.tokens("שָׁלוֹם"), analyzer.tokens("שלום"))

    def test_function_words_follow_the_language_of_the_compared_texts(self):
        analyzer = TextAnalyzer("regex")
        self.assertIn("do", analyzer.tokens("Lý do từ chối"))
        self.assertNotIn("do", analyzer.tokens("What do you refund"))
        # ``war`` is a noun in English and an auxiliary in German.
        self.assertIn("war", analyzer.tokens("the causes of the war"))
        self.assertNotIn("war", analyzer.tokens("Der Antrag war nicht vollständig und die Frist ist vorbei"))
        # A single ambiguous letter or word is no evidence for a language.
        self.assertEqual(analyzer.tokens("x y w"), ["x", "y", "w"])
        self.assertEqual(analyzer.tokens("la serie"), ["la", "serie"])
        # A short question follows its documents.
        context = analyzer.context(["war Antrag", "Der Antrag war nicht vollständig und die Frist ist vorbei"])
        self.assertEqual(analyzer.tokens("war Antrag", context), ["antrag"])

    def test_mixed_scripts_are_split_consistently(self):
        for backend in backends():
            with self.subTest(backend):
                analyzer = TextAnalyzer(backend)
                tokens = analyzer.tokens("KX-2400B 모델은 1,000원이고 버전은 3.5입니다")
                self.assertTrue({"kx", "2400b", "모델", "1,000", "버전", "3.5"} <= set(tokens), tokens)
                alone = set(analyzer.tokens("KX-2400B"))
                self.assertTrue(alone and alone <= set(tokens))

    def test_korean_backend_choice_is_strict(self):
        with patch.object(text_analysis, "kiwi_available", return_value=False):
            with self.assertRaises(ImportError):
                TextAnalyzer("kiwi")

    @unittest.skipUnless(kiwi_available(), "kiwipiepy is optional")
    def test_kiwi_keeps_negative_prefixes(self):
        analyzer = TextAnalyzer("kiwi")
        self.assertIn("미장착", analyzer.tokens("필터 미장착 제품"))
        self.assertNotIn("장착", analyzer.tokens("필터 미장착 제품"))
        self.assertIn("장착", analyzer.tokens("필터 장착 제품"))

    @unittest.skipUnless(sudachi_available() and icu_available(), "ragang[multilingual] is optional")
    def test_segmenters_return_words_instead_of_character_pairs(self):
        analyzer = TextAnalyzer("auto")
        self.assertEqual(analyzer.tokens("東京都の人口"), ["東京", "都", "人口"])
        self.assertIn("員工", analyzer.tokens("臺灣的員工"))
        self.assertIn("สิทธิ", analyzer.tokens("พนักงานมีสิทธิลา"))
        # Without Kana the question alone looks Chinese; its documents decide.
        question, document = "外国人参政権", "外国人参政権について説明します。"
        context = analyzer.context([question, document])
        self.assertEqual((context.han, context.segmenters), ("ja", ("sudachi",)))
        self.assertTrue(set(analyzer.tokens(question, context)) <= set(analyzer.tokens(document, context)))
        # A long run exceeds the input limit of SudachiPy.
        self.assertEqual(len(analyzer.tokens("東京都の人口" * 5000)) > 10_000, True)

    def test_provenance_names_the_analyzers_without_sensitive_field_names(self):
        metric = JaccardSimilarityMetric([], tokenizer="regex")
        result = metric.evaluate("환불 refund", ["환불 退款政策"])
        self.assertEqual(result.scope["lexical_segmenters"], ["character-pairs", "korean-rules", "words"])
        settings = evaluator_provenance(metric)["settings"]
        self.assertEqual(settings["lexical_analyzer"], "regex/default-stopwords/v2")
        with patch.object(text_analysis, "icu_available", return_value=True), \
                patch.object(text_analysis, "sudachi_available", return_value=True), \
                patch.object(text_analysis, "version", side_effect=lambda name: "9.9"):
            full = JaccardSimilarityMetric([], tokenizer="auto", extra_stopwords=["비밀"])
            self.assertIn("icu4py-9.9", full.lexical_analyzer)
            self.assertNotIn("비밀", full.lexical_analyzer)
            # Longer settings are left out of provenance.
            self.assertLessEqual(len(full.lexical_analyzer), 200)
            self.assertNotIn("icu4py", JaccardSimilarityMetric([], tokenizer="regex").lexical_analyzer)

    def test_text_without_words_is_still_not_evaluated(self):
        result = JaccardSimilarityMetric([]).evaluate("???", ["환불 정책"])
        self.assertEqual(result.failure["type"], "insufficient_input")


class ExcludedSampleTests(unittest.TestCase):
    def test_comparison_counts_questions_that_a_metric_could_not_score(self):
        def run(scores):
            return {str(index): {"query": f"q{index}", "snapshots": {}, "performances": [{
                "metric": "Jaccard", "unit": "%", "score": score, "did_eval": score is not None,
                "failure": None if score is not None else {"type": "insufficient_input", "message": "none"}}]}
                for index, score in enumerate(scores)}

        report = compare_runs(run([50, None, 10, None]), run([60, 20, None, None]))
        paired = report["metrics"][0]["paired"]
        self.assertEqual((paired["evaluated"], paired["excluded"]), (1, 3))
        self.assertEqual(paired["not_evaluated"], {"baseline": 2, "candidate": 2})
        with contextlib.redirect_stdout(io.StringIO()) as output:
            _print_report(report, baseline_label="base", candidate_label="new")
        self.assertIn("제외한 질문 3개 (미평가: 기준 실행 2개, 비교 실행 2개)", output.getvalue())


if __name__ == "__main__":
    unittest.main()
