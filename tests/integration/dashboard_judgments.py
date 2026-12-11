"""Exercise judgment details through the observed-request CLI and its packaged dashboard."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


class RecordedJudge:
    """Replay fixed judgments to test presentation independently of an external model."""

    def request(self, prompt, query):
        if '"sufficient"' in prompt:
            verdict = {"sufficient": False}
        elif "excerpt IDs" in prompt:
            verdict = {"1": [1], "2": []}
        elif '"abstained"' in prompt:
            verdict = {"abstained": False, "reason": "고객에게 환불 기한을 안내했습니다."}
        else:
            assert '"grounded"' in prompt
            verdict = [{"claim": "구매 후 90일 이내에 환불할 수 있습니다.", "grounded": False,
                        "reason": "안내한 기한이 정책의 30일과 다릅니다.", "source_document_indices": [0]}]
        return {"text": json.dumps(verdict, ensure_ascii=False)}


def metrics():
    from ragang.metrics.builtin.e2e.coverage import SubquestionCoverageMetric
    from ragang.metrics.builtin.e2e.llm_based import AnswerAbstentionMetric
    from ragang.metrics.builtin.generator.llm_based import A2RYNFaithfulnessMetricSingleCall
    from ragang.metrics.builtin.retriever.llm_based import ContextSufficiencyMetric
    from ragang.metrics.builtin.retriever.ranking import RankedRetrievalMetric
    from ragang.metrics.builtin.retriever.non_llm_based import QueryTermCoverageMetric

    judge = RecordedJudge()
    return [
        SubquestionCoverageMetric(["observed.sample_id", "observed.gen"], llm_adapter=judge, target="answer",
                                  checklists={"refund": ["환불 기한은?", "개봉한 제품도 가능한가요?"]}),
        RankedRetrievalMetric(["observed.sample_id", "observed.documents"], measure="Recall", k=1,
                              qrels={"refund": {"refund": 1, "opened": 1}}),
        ContextSufficiencyMetric(["observed.query", "observed.ret_docs", "observed.conversation"], llm_adapter=judge, max_docs=1),
        AnswerAbstentionMetric(["observed.query", "observed.gen"], llm_adapter=judge),
        A2RYNFaithfulnessMetricSingleCall(["observed.ret_docs", "observed.gen"], llm_adapter=judge),
        QueryTermCoverageMetric(["observed.query", "observed.ret_docs"], tokenizer="regex"),
    ]


def verify(cli, chromium, port):
    from dashboard_personas import dashboard
    from playwright.sync_api import expect, sync_playwright

    def details(page, metric, range_name):
        name = (r"^View " + re.escape(metric)) if range_name == "Score range" else (
            r"^" + re.escape(metric) + r".*상세 보기$")
        page.get_by_role("button", name=re.compile(name)).click()
        dialog = page.get_by_role("dialog")
        dialog.get_by_role("combobox", name=range_name).select_option("")
        return dialog

    with TemporaryDirectory() as temp, sync_playwright() as playwright:
        root = Path(temp)
        event = {
            "request_id": "refund", "sample_id": "refund",
            "conversation": [{"role": "user", "content": "개봉한 제품을 반품하려고 합니다."}],
            "query": "개봉한 제품의 환불 기한은?", "release": "policy",
            "answer": "구매 후 90일 이내에 환불할 수 있습니다.",
            "documents": [{"text": "환불 기한은 30일입니다.", "source_id": "refund", "version": "v3"},
                          {"text": "개봉한 제품은 대상에서 제외합니다.", "source_id": "opened"}],
        }
        inbox = root / "requests.jsonl"
        inbox.write_text(json.dumps(event, ensure_ascii=False) + "\n", encoding="utf-8")
        subprocess.run([cli, "observe", "-F", "judgments", "--metrics", str(Path(__file__).resolve()),
                        "--input", str(inbox)], cwd=root, check=True)
        browser = playwright.chromium.launch(executable_path=chromium)
        try:
            with dashboard(browser, cli, root, "judgments", port) as page:
                context = details(page, "Context Sufficiency", "점수 구간 선택")
                expect(context.get_by_text("답변에 필요한 근거가 부족함", exact=True)).to_be_visible()
                expect(context.get_by_text("판정 이유가 기록되지 않았습니다.")).to_be_visible()
                expect(context.get_by_text(re.compile("일부 입력만 평가"))).to_be_visible()
                expect(context.get_by_text("주장 1", exact=True)).to_have_count(0)
                page.keyboard.press("Escape")
                answer = details(page, "Answer Abstention", "점수 구간 선택")
                expect(answer.get_by_text(re.compile("고객에게 환불 기한을 안내했습니다"))).to_be_visible()
                expect(answer.get_by_text("주장 1", exact=True)).to_have_count(0)
                page.keyboard.press("Escape")
                claim = details(page, "Faithfulness (Single Call)", "점수 구간 선택")
                expect(claim.get_by_text("주장 1", exact=True)).to_be_visible()
                expect(claim.get_by_text(re.compile("안내한 기한이 정책의 30일과 다릅니다"))).to_be_visible()
                claim.locator("summary").filter(has_text="판정자가 인용한 문서").click()
                cited_claim = claim.get_by_label("주장 1의 근거")
                expect(cited_claim.get_by_text(event["documents"][0]["text"], exact=True)).to_be_visible()
                page.keyboard.press("Escape")
                coverage = details(page, "Subquestion Coverage in Answer", "점수 구간 선택")
                expect(coverage.get_by_text(re.compile("틀린 내용도 질문에 답했다면"))).to_be_visible()
                expect(coverage.get_by_text(re.compile("개봉한 제품도 가능한가요.*답변에서 빠짐"))).to_be_visible()
                expect(coverage.get_by_text(re.compile("환불 기한은.*구매 후 90일"))).to_be_visible()
                page.keyboard.press("Escape")
                ranked = details(page, "Retrieval Recall@1", "점수 구간 선택")
                expect(ranked.get_by_text(re.compile("기준 문서 2개 중 1개"))).to_be_visible()
                page.keyboard.press("Escape")
                request = page.locator("summary").filter(has_text="개봉한 제품의 환불 기한은?").first
                request.click()
                page.locator("summary").filter(has_text="앞선 대화 보기").click()
                expect(page.get_by_text("개봉한 제품을 반품하려고 합니다.", exact=False).last).to_be_visible()
                lexical = details(page, "Query Term Coverage", "점수 구간 선택")
                expect(lexical.get_by_text(re.compile("겹치는 단어를 셉니다"))).to_be_visible()
                page.keyboard.press("Escape")
                page.get_by_role("combobox", name="언어").select_option("en")
                page.set_viewport_size({"width": 390, "height": 844})
                dialog = details(page, "Context Sufficiency", "Score range")
                expect(dialog.get_by_text("No reason was recorded for this verdict.")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", required=True)
    parser.add_argument("--chromium", required=True)
    parser.add_argument("--port", type=int, default=19740)
    args = parser.parse_args()
    verify(str(Path(args.cli).resolve()), args.chromium, args.port)
