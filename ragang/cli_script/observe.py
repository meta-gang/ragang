"""Import an existing service's JSONL requests once or follow its live output."""

from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import sys
import time

from ragang.judge_availability import MAX_CONSECUTIVE_OUTAGES, TRANSIENT, JudgeUnavailable
from ragang.metrics.builtin.retriever.non_llm_based import JaccardSimilarityMetric
from ragang.observations import ObservationError, ObservationEvaluator


def _load_metrics(path):
    if path is None:
        return [JaccardSimilarityMetric(["observed.query", "observed.ret_docs"])]
    path = Path(path).resolve()
    spec = spec_from_file_location("ragang_observation_config", path)
    if spec is None or spec.loader is None:
        raise ValueError("--metrics requires a Python file defining metrics()")
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
        return module.metrics()
    finally:
        sys.path.pop(0)


def _lines(path: Path, follow: bool):
    while True:
        try:
            source = path.open("rb")
        except FileNotFoundError:
            if not follow:
                raise
            time.sleep(0.25)
            continue
        with source:
            number = 0
            while True:
                position = source.tell()
                line = source.readline()
                if line.endswith(b"\n") or (line and not follow):
                    number += 1
                    yield number, line
                    continue
                if not follow:
                    return
                # A producer may still be writing a UTF-8 character or the rest of the line.
                source.seek(position)
                time.sleep(0.25)
                try:
                    current = path.stat()
                except FileNotFoundError:
                    continue
                if not os.path.samestat(os.fstat(source.fileno()), current):
                    # A renamed file is sealed like a batch import. Drain its final bytes.
                    for pending in source:
                        number += 1
                        yield number, pending
                    break
                if current.st_size < position:
                    break


# Seconds between attempts while following a live feed.
_FIRST_DELAY, _LONGEST_DELAY = 2, 60


def _record_when_available(worker, event, number):
    """Record one event of a live feed, waiting for as long as the judge is unavailable.

    Raises:
        JudgeUnavailable: If the judge repeatedly runs out of time or fails on this request, which may
            concern this request only.
    """
    delay, transient = _FIRST_DELAY, 0
    waiting = False
    while True:
        try:
            result = worker.record(event)
        except JudgeUnavailable as exc:
            transient = transient + 1 if exc.kind in TRANSIENT else 0
            if transient == MAX_CONSECUTIVE_OUTAGES:
                raise
            waiting = True
            print(f"Line {number} is waiting: {exc} Next attempt in {delay} s.", file=sys.stderr, flush=True)
            time.sleep(delay)
            delay = min(2 * delay, _LONGEST_DELAY)
            continue
        if waiting:
            print(f"The judge is available again. Line {number} was evaluated.", file=sys.stderr, flush=True)
        return result


def run(args):
    """Run ``ragang observe``: evaluate JSONL records of an external service.

    A request whose judge is unavailable is not saved. A batch skips it, and ``--follow`` waits.

    Raises:
        SystemExit: If at least one record was rejected or skipped.
    """
    worker = ObservationEvaluator(args.flow_id, _load_metrics(args.metrics), project_root=Path.cwd(), storage=args.storage)
    saved = known = rejected = skipped = consecutive = 0
    reason = None
    for number, raw in _lines(Path(args.input), args.follow):
        if not raw.strip():
            continue
        try:
            event = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            print(f"Line {number} rejected (invalid UTF-8 JSON).", file=sys.stderr, flush=True)
            rejected += 1
            continue
        try:
            # After repeated failures a batch only looks up the rest, so a hanging judge is not asked each time.
            new = (_record_when_available(worker, event, number) if args.follow
                   else worker.record(event, evaluate=consecutive < MAX_CONSECUTIVE_OUTAGES))
            if new:
                saved += 1
                consecutive = 0
            else:
                known += 1
        except ObservationError as exc:
            print(f"Line {number} rejected ({exc}).", file=sys.stderr, flush=True)
            rejected += 1
        except JudgeUnavailable as exc:
            reason = reason or exc
            skipped += 1
            consecutive += 1
            if consecutive <= MAX_CONSECUTIVE_OUTAGES:
                print(f"Line {number} skipped, not saved: {exc}", file=sys.stderr, flush=True)
            if consecutive == MAX_CONSECUTIVE_OUTAGES and not args.follow:
                print("The judge is still unavailable. The remaining new requests are skipped.",
                      file=sys.stderr, flush=True)
    print(f"{saved} saved, {known} already recorded, {rejected} rejected" + (f", {skipped} skipped." if skipped else "."))
    if skipped:
        print(f"Skipped requests were not saved. {reason} Then run the same command again.")
    if rejected or skipped:
        raise SystemExit(1)
