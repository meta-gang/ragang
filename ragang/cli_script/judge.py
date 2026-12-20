"""Check whether a judge model can be used, how far judges agree, and correct judge means with human labels."""

import json
import locale
import logging
import math
import os
import sys
from pathlib import Path

from ragang.judge_availability import MESSAGES, JudgeUnavailable
from ragang.toolkits.judges import PROVIDERS, probe_judge
from ragang.toolkits.selection import Selection

_KOREAN = {
    "judge_unreachable": "판정 모델 서버에 연결할 수 없습니다. 서버가 켜져 있는지, 주소가 맞는지 확인하세요.",
    "judge_credentials_missing": "판정 모델의 API 키가 없습니다. 환경 변수에 키를 설정하세요.",
    "judge_credentials_rejected": "판정 모델 서버가 API 키나 권한을 거절했습니다. 키와 계정을 확인하세요.",
    "judge_timeout": "판정 모델 서버가 제때 응답하지 않았습니다. 서버 부하를 확인하거나 더 작은 모델을 쓰세요.",
    "judge_rate_limited": "사용량 제한 때문에 요청이 거절되었습니다. 잠시 기다리거나 계정의 한도를 확인하세요.",
    "judge_model_not_found": "서버에 이 모델이 없습니다. 모델 이름과 모델이 올라와 있는지 확인하세요.",
    "judge_address_not_found": "서버는 응답했지만 이 주소에는 아무것도 없습니다. 보통 /v1로 끝나는 주소와 모델 이름을 확인하세요.",
    "judge_incompatible_server": "이 주소의 서버는 OpenAI 호환 형식으로 답하지 않습니다. 포트와 주소를 확인하세요.",
    "judge_format_unsupported": "이 서버는 지표에 필요한 구조화 출력(response_format)을 지원하지 않습니다. "
                                "서버를 업데이트하거나 다른 서버를 쓰세요.",
    "judge_context_exceeded": "요청이 판정 모델의 문맥 길이보다 깁니다. 서버의 문맥 길이를 늘리거나 더 긴 문맥을 지원하는 모델을 쓰세요.",
    "judge_request_rejected": "판정 모델 서버가 요청을 거절했습니다.",
    "judge_server_error": "판정 모델 서버가 요청을 처리하다 실패했습니다. 서버 로그를 확인하세요.",
    "judge_output_truncated": "판정 모델의 답이 길이 제한에서 잘렸습니다. 문맥 길이를 늘리거나 긴 추론 없이 답하는 모델을 쓰세요.",
    "judge_refused": "판정 모델이 이 요청에 답하지 않겠다고 했습니다.",
    "invalid_judge_output": "판정 모델이 답했지만 필요한 형식이 아닙니다. 더 큰 모델이 형식을 잘 지킵니다.",
}
_TEXT = {
    "ko": {"connected": "연결됨: {model} · 응답 시간 {seconds}초", "mode": "구조화 출력 방식: {mode}",
           "unlisted": "서버의 모델 목록에 이 이름이 없습니다. 서버가 이미 올린 다른 모델로 답했을 수 있습니다.",
           "reply": "서버 응답: {reply}", "no_model": "판정 모델 이름을 --model로 입력하세요."},
    "en": {"connected": "Connected: {model}, answered in {seconds} s", "mode": "Structured output: {mode}",
           "unlisted": "The server does not list this name. It may have answered with another model that it loaded.",
           "reply": "Server reply: {reply}", "no_model": "Enter the judge model name with --model."},
}


def _language():
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if value := os.environ.get(name):
            return "ko" if value.lower().startswith("ko") else "en"
    return "ko" if (locale.getlocale()[0] or "").lower().startswith("ko") else "en"


def configure_parser(parser):
    """Add the ``check`` command to a parser."""
    commands = parser.add_subparsers(dest="judge_command", required=True)
    check = commands.add_parser("check", help="Send one tiny request to a judge model")
    check.add_argument("--model", required=True, help="Model name that the server uses")
    check.add_argument("--endpoint", default=Selection.endpoint, help="Base URL of a local server (default: %(default)s)")
    check.add_argument("--provider", choices=tuple(PROVIDERS), default="local",
                       help="A cloud provider reads its API key from the environment and may charge for the request")
    check.set_defaults(func=run_check)
    agreement = commands.add_parser(
        "agreement", help="Compare the judgments that 'ragang calibrate --judgments' wrote for two or more judges")
    agreement.add_argument("files", nargs="+", type=Path, help="Judgment JSONL files, one per judge")
    agreement.set_defaults(func=run_agreement)
    correct = commands.add_parser(
        "correct", help="Estimate the mean human score from judge scores and a random sample of human labels")
    correct.add_argument("--scores", type=Path, required=True,
                         help='JSONL with {"id": ..., "score": number} for every item the judge scored')
    correct.add_argument("--labels", type=Path, required=True,
                         help='JSONL with {"id": ..., "label": number} for a uniformly random sample of those items')
    correct.add_argument("--confidence", type=float, default=0.95, help="Interval coverage (default: %(default)s)")
    correct.set_defaults(func=run_correct)


def run_check(args):
    """Check one judge and print the result.

    Raises:
        SystemExit: If the judge cannot be used.
    """
    logging.getLogger("httpx").setLevel(logging.WARNING)
    language = _language()
    text = _TEXT[language]
    if not args.model.strip():
        # The dashboard refuses an empty name too. A server that answers any name would report success.
        raise SystemExit(text["no_model"])
    try:
        selection = Selection.parse({"metrics": [], "model": args.model, "endpoint": args.endpoint,
                                     "provider": args.provider})
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    try:
        result = probe_judge(selection)
    except JudgeUnavailable as exc:
        problem = exc.problem
        lines = [(_KOREAN if language == "ko" else MESSAGES)[problem.kind]]
        reply = ": ".join(filter(None, (f"HTTP {problem.status}" if problem.status else "", problem.detail)))
        if reply:
            lines.append(text["reply"].format(reply=reply))
        raise SystemExit("\n".join(lines)) from None
    except ImportError:
        raise SystemExit('pip install "ragang[api]"') from None
    print(text["connected"].format(model=selection.model, seconds=result["seconds"]))
    print(text["mode"].format(mode=result["structured_output"]))
    if result["model_listed"] is False:
        print(text["unlisted"])


def _jsonl(path):
    """Read UTF-8 JSONL objects.

    Raises:
        SystemExit: If the file is missing, not UTF-8, or a line is not a JSON object.
    """
    if not path.is_file():
        raise SystemExit(f"File not found: {path}")
    rows = []
    try:
        with path.open(encoding="utf-8-sig") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError as exc:
                    raise SystemExit(f"Line {number} of {path} is not valid JSON: {exc.msg}.") from None
                if not isinstance(row, dict):
                    raise SystemExit(f"Line {number} of {path} is not a JSON object.")
                rows.append((number, row))
    except UnicodeDecodeError:
        raise SystemExit(f"{path} is not UTF-8 text. Save it as UTF-8 and try again.") from None
    return rows


def _key(value):
    return isinstance(value, str) and bool(value.strip())


def _score(value):
    return value is None or (type(value) in (int, float) and math.isfinite(value))


def run_agreement(args):
    """Print the chance-corrected agreement of judges per metric, using each judge's first answer.

    Raises:
        SystemExit: If fewer than two files are given or a row is malformed.
    """
    from ragang.judge_reliability import cohen_kappa, krippendorff_alpha

    if len(args.files) < 2:
        raise SystemExit("Give the judgment files of at least two judges.")
    judges = []
    for path in args.files:
        first = {}
        models = set()
        for number, row in _jsonl(path):
            if not (_key(row.get("metric")) and _key(row.get("item")) and type(row.get("repeat")) is int
                    and _score(row.get("score"))):
                raise SystemExit(f"Line {number} of {path} needs metric, item, repeat and a numeric or null score.")
            models.add(row.get("model"))
            if row["repeat"] == 1:
                if (row["metric"], row["item"]) in first:
                    raise SystemExit(f"Line {number} of {path} repeats a judgment of the same item.")
                first[row["metric"], row["item"]] = row["score"]
        judges.append({"file": str(path), "models": sorted(map(str, filter(None, models))), "first": first})
    report = {"judges": [{"file": judge["file"], "models": judge["models"]} for judge in judges], "metrics": {}}
    for metric in sorted({metric for judge in judges for metric, _ in judge["first"]}):
        items = sorted({item for judge in judges for name, item in judge["first"] if name == metric})
        units = [[judge["first"].get((metric, item)) for judge in judges] for item in items]
        entry = {"items": len(items),
                 "items_judged_by_all": sum(all(value is not None for value in unit) for unit in units),
                 "krippendorff_alpha": krippendorff_alpha(units)["alpha"]}
        if len(judges) == 2:
            entry["cohen"] = cohen_kappa([unit[0] for unit in units], [unit[1] for unit in units])
        report["metrics"][metric] = entry
    if not report["metrics"]:
        raise SystemExit("The files hold no judgments.")
    print(json.dumps(report, ensure_ascii=False, indent=2))


def run_correct(args):
    """Print the prediction-powered estimate of the mean human score.

    Raises:
        SystemExit: If the files are malformed, a labeled item has no judge score, or too few items are labeled.
    """
    from ragang.judge_reliability import ppi_mean

    scores = {}
    for number, row in _jsonl(args.scores):
        if not _key(row.get("id")) or row.get("score") is None or not _score(row.get("score")):
            raise SystemExit(f"Line {number} of {args.scores} needs a text id and a numeric score.")
        if row["id"] in scores:
            raise SystemExit(f"Line {number} of {args.scores} repeats the id {row['id']}.")
        scores[row["id"]] = row["score"]
    labels = {}
    for number, row in _jsonl(args.labels):
        if not _key(row.get("id")) or row.get("label") is None or not _score(row.get("label")):
            raise SystemExit(f"Line {number} of {args.labels} needs a text id and a numeric label.")
        if row["id"] in labels:
            raise SystemExit(f"Line {number} of {args.labels} repeats the id {row['id']}.")
        labels[row["id"]] = row["label"]
    missing = sorted(set(labels) - set(scores))
    if missing:
        raise SystemExit(f"{len(missing)} labeled item(s) have no judge score, for example {missing[0]}. "
                         "Label only items that the judge scored.")
    labeled = sorted(labels)
    try:
        report = ppi_mean([labels[key] for key in labeled], [scores[key] for key in labeled],
                          [score for key, score in scores.items() if key not in labels], confidence=args.confidence)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    report["assumption"] = ("The labeled items are a uniformly random sample of the scored items, and labels and "
                            "scores share one scale and criterion.")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["warning"]:
        print(report["warning"], file=sys.stderr)
