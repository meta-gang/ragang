"""Exercise durable capture, a killed observer and full replay on a fresh local disk."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from ragang.core.utils.cli import get_history
from ragang.observations import append_observation


DEMO = Path(__file__).resolve().parents[2] / "examples" / "observed_support"


def produce(path, worker, count, delay):
    seed = json.loads((DEMO / "requests.jsonl").read_text().splitlines()[0])
    timings = {}
    for i in range(count):
        key = f"producer-{worker}-{i}"
        start = time.time_ns()
        append_observation(path, **dict(seed, request_id=key, sample_id=key,
                                        observed_at=datetime.now(timezone.utc).isoformat()))
        timings[key] = (start, time.time_ns())
        time.sleep(delay)
    return timings


def percentiles(durations):
    ordered = sorted(durations)
    return {f"p{p}": round(ordered[math.ceil(len(ordered) * p / 100) - 1] / 1e6, 2) for p in (50, 95, 99)}


def exercise(root, total, writers, rate):
    root.mkdir(parents=True, exist_ok=False)
    feed = root / "requests.jsonl"
    database = root / "history" / "load.sqlite3"
    command = [sys.executable, "-c", "from ragang.cli_script.entry import main; main()", "observe",
               "-F", "load", "--input", str(feed), "--metrics", str(DEMO / "metrics.py")]

    def launch():
        return subprocess.Popen(command + ["--follow"], cwd=root, stdout=subprocess.DEVNULL)

    observed = {}
    last_row = 0
    restarted = False
    cursor_sql = "SELECT rowid, request_id FROM observations WHERE rowid > ? ORDER BY rowid"
    with ProcessPoolExecutor(max_workers=writers) as pool:
        producer_results = [pool.submit(produce, feed, w, len(range(w, total, writers)), writers / rate)
                            for w in range(writers)]
        observer = launch()
        deadline = time.monotonic() + 180
        try:
            while len(observed) < total:
                if observer.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError(f"Observer stopped early or timed out after {len(observed)} results")
                if database.exists():
                    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
                        if db.execute("SELECT 1 FROM sqlite_master WHERE name='observations'").fetchone():
                            for last_row, key in db.execute(cursor_sql, (last_row,)):
                                assert key not in observed
                                observed[key] = time.time_ns()
                if not restarted and len(observed) >= total // 5:
                    observer.kill()
                    observer.wait(timeout=10)
                    time.sleep(0.35)
                    observer = launch()
                    restarted = True
                time.sleep(0.025)
        finally:
            observer.terminate()
            observer.wait(timeout=10)
        captured = {k: timing for result in producer_results for k, timing in result.result().items()}
    assert restarted and observed.keys() == captured.keys()
    persisted = next(iter(get_history("load", project_root=root).values()))
    assert persisted.keys() == captured.keys()
    assert all(s["evaluation_summary"]["evaluated"] == 4 for s in persisted.values())
    replay = subprocess.run(command, cwd=root, check=True, capture_output=True, text=True)
    assert f"0 saved, {total} already recorded, 0 rejected." in replay.stdout
    start = min(a for a, _ in captured.values())
    capture_end = max(b for _, b in captured.values())
    deltas = [(b, 1) for _, b in captured.values()] + [(ts, -1) for ts in observed.values()]
    backlog = peak = 0
    for _, delta in sorted(deltas):
        backlog += delta
        peak = max(peak, backlog)
    return {
        "unique_requests": len(persisted), "writers": writers, "lost": 0, "duplicates": 0,
        "capture_requests_per_second": round(total * 1e9 / (capture_end - start), 1),
        "capture_ms": percentiles(b-a for a, b in captured.values()),
        "capture_start_to_visible_ms": percentiles(observed[k]-a for k, (a, _) in captured.items()),
        "peak_backlog_at_poll": peak, "drain_after_last_capture_seconds": round(max(0, max(observed.values())-capture_end)/1e9, 3),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=2000)
    parser.add_argument("--writers", type=int, default=4)
    parser.add_argument("--rate", type=float, default=200, help="Combined offered requests per second before capture overhead")
    parser.add_argument("--project", type=Path, help="Keep a new project for dashboard verification")
    options = parser.parse_args()
    if options.count < 10 or options.writers < 1 or options.rate <= 0:
        parser.error("Use at least 10 requests, one writer and a positive rate")
    with TemporaryDirectory() as directory:
        root = options.project.resolve() if options.project else Path(directory) / "project"
        print(json.dumps(exercise(root, options.count, options.writers, options.rate), indent=2))
