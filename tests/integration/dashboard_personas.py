"""Opt-in browser acceptance for operators, support, knowledge owners and release reviewers."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
from shutil import copy2
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


DEMO = Path(__file__).resolve().parents[2] / "examples" / "observed_support"


@contextmanager
def dashboard(browser, cli, root, flow, port):
    env = dict(os.environ, BROWSER="/bin/true")
    server = subprocess.Popen([cli, "show", "-F", flow, "--history-only", "--port", str(port)], cwd=root, env=env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}/"
    page = browser.new_page(locale="ko-KR")
    errors, bad_responses = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("response", lambda r: bad_responses.append((r.status, r.url.split("?")[0])) if r.status >= 400 else None)
    try:
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError("Dashboard exited before startup")
            try:
                with urlopen(url, timeout=1):
                    break
            except OSError:
                time.sleep(.1)
        page.goto(url)
        page.wait_for_function("navigator.serviceWorker.getRegistration().then(r => !!r?.active)", timeout=15000)
        yield page
        assert not errors and not bad_responses, (errors, bad_responses)
    finally:
        page.close()
        server.terminate()
        server.wait(timeout=8)


def verify_refund(browser, cli, graph_python, root, port):
    for file in ("evaluation_profiles.json", "metrics.py"):
        copy2(DEMO / file, root / file)
    inbox = root / "events.jsonl"
    consumer = subprocess.Popen([cli, "observe", "-F", "refund", "--metrics", "metrics.py", "--input", str(inbox),
                                 "--follow"], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with dashboard(browser, cli, root, "refund", port) as page:
            expect(page.get_by_text("서비스 요청을 기다리는 중")).to_be_visible()
            for release in ("baseline", "candidate"):
                subprocess.run([graph_python, str(DEMO / "langgraph_demo.py"), release, "--output", str(inbox)],
                               cwd=root, check=True, capture_output=True)
                expect(page.get_by_role("combobox", name="실행 선택").locator("option:checked")).to_contain_text(release)
            baseline = page.get_by_role("combobox", name="비교 기준 실행").locator("option:checked")
            expect(baseline).to_contain_text("baseline")
            wrong = page.locator("summary").filter(has_text="환불 가능 기간").first
            expect(wrong).to_contain_text("기준 미충족 1건")
            expect(wrong).to_contain_text("업무 기준상 실패")
            wrong.click()
            expect(page.get_by_text("구매 후 90일 이내에 환불할 수 있습니다.", exact=True).first).to_be_visible()
            evidence = page.locator("summary").filter(has_text="refund-kr").first
            expect(evidence).to_contain_text("버전 v3")
            evidence.click()
            expect(page.get_by_text("환불 가능 기간 30일", exact=True).first).to_be_visible()
            seed = json.loads((DEMO / "requests.jsonl").read_text().splitlines()[1])
            extra = [
                dict(seed, request_id="archived", sample_id="old", query="만료된 근거를 쓴 요청", answer="구매 후 30일 이내에 환불할 수 있습니다.",
                     documents=[{"text":"과거 정책", "source_id":"refund-kr", "version":"v2"}]),
                dict(seed, request_id="exception", sample_id="conditional", query="예외 조건이 붙은 요청",
                     answer="개봉 여부를 확인한 뒤 안내하겠습니다."),
                dict(seed, request_id="judge-failed", sample_id="judge", query="검수기가 실패한 요청",
                     answer="구매 후 30일 이내에 환불할 수 있습니다.", checks={"resolution_allowed":{"status":"error"}}),
                dict(seed, request_id="duplicate", query=seed["query"]),
            ]
            with inbox.open("a", encoding="utf-8") as output:
                for row in extra:
                    print(json.dumps(row,ensure_ascii=False), file=output)
            expect(page.get_by_text("비교에서 제외된 중복 표본 ID 1개 · 질문이 바뀐 표본 ID 0개", exact=True)).to_be_visible(timeout=10000)
            search = page.get_by_role("searchbox", name="질문 또는 요청 ID 찾기")
            search.fill("archived")
            archived = page.locator("summary").filter(has_text="만료된 근거를 쓴 요청").first
            expect(archived).to_contain_text("기준 미충족 1건")
            expect(archived).to_contain_text("업무 기준상 실패")
            archived.click()
            expect(page.locator("summary").filter(has_text="버전 v2").first).to_be_visible()
            search.fill("exception")
            expect(page.locator("summary").filter(has_text="예외 조건이 붙은 요청").first).to_contain_text("미평가 1건")
            expect(page.locator("summary").filter(has_text="예외 조건이 붙은 요청").first).to_contain_text("성공 여부 미확인")
            search.fill("judge-failed")
            expect(page.locator("summary").filter(has_text="검수기가 실패한 요청").first).to_contain_text("측정 실패 1건")
            expect(page.locator("summary").filter(has_text="검수기가 실패한 요청").first).to_contain_text("성공 여부 판정 오류")
            page.get_by_role("combobox", name="언어").select_option("en")
            expect(page.get_by_role("searchbox", name="Find by question or request ID")).to_be_visible()
            page.reload()
            expect(page.get_by_text("Service requests and retrieved sources", exact=True)).to_be_visible()
            page.set_viewport_size({"width": 390,"height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    finally:
        consumer.terminate()
        consumer.wait(timeout=8)


def verify_operator(browser, cli, load, port):
    start = time.monotonic()
    with dashboard(browser, cli, load, "load", port) as page:
        expect(page.get_by_text("1–50 / 2000건", exact=True)).to_be_visible(timeout=20000)
        page.get_by_role("button", name="다음 요청 페이지").click()
        expect(page.get_by_text("51–100 / 2000건", exact=True)).to_be_visible()
        query = page.get_by_role("searchbox", name="질문 또는 요청 ID 찾기")
        query.fill("producer-3-499")
        expect(page.get_by_text("1–1 / 1건", exact=True)).to_be_visible()
        page.locator("summary").filter(has_text="환불 가능 기간").first.click()
        expect(page.get_by_text("producer-3-499", exact=True).first).to_be_visible()
        query.fill("no-such-request")
        expect(page.get_by_text("일치하는 요청 없음", exact=True)).to_be_visible()
        cards = page.locator("h3").evaluate_all("(ns)=>ns.map(n=>[n.innerText,n.nextElementSibling?.innerText])")
        assert ["평가 완료","8000"] in cards
        print("2000 requests processed, paged and searched in", round(time.monotonic()-start,2),"seconds")


def verify_release_review(browser, cli, project, port):
    for index, flow in enumerate(("haystack", "llamaindex")):
        report = json.loads(subprocess.check_output([cli, "compare", "-F", flow, "--json"], cwd=project))
        metric = next(m for m in report["metrics"] if m["metric"] == "Annotated passage at rank 1")
        assert report["pairing"]["paired_query_count"] == 96 and metric["delta"] < 0
        with dashboard(browser, cli, project, flow, port + 2 * index) as page:
            expect(page.get_by_role("combobox", name="실행 선택").locator("option:checked")).to_contain_text("wrong-query")
            expect(page.get_by_role("combobox", name="비교 기준 실행").locator("option:checked")).to_contain_text("baseline")
            row = page.get_by_role("row").filter(has_text="Annotated passage at rank 1")
            expect(row).to_contain_text("96 / 96")
            expect(row).to_contain_text(f'{metric["delta"]:.4f}')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cli", required=True)
    parser.add_argument("--graph-python", default=sys.executable)
    parser.add_argument("--chromium", required=True)
    parser.add_argument("--load-project", type=Path, required=True)
    parser.add_argument("--public-project", type=Path, required=True)
    parser.add_argument("--port", type=int, default=19240)
    args = parser.parse_args()
    with sync_playwright() as playwright, TemporaryDirectory() as temp:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        try:
            verify_refund(browser, args.cli, args.graph_python, Path(temp), args.port)
            verify_operator(browser, args.cli, args.load_project, args.port + 2)
            verify_release_review(browser, args.cli, args.public_project, args.port + 4)
        finally:
            browser.close()
    print("Support, knowledge manager, release reviewer and operator decisions verified in Chromium.")
