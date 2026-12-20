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
    """Return the metrics of a trusted local Python file, or the default lexical metric.

    Raises:
        SystemExit: If the file is missing or does not define ``metrics()`` returning a list of metrics.
    """
    if path is None:
        return [JaccardSimilarityMetric(["observed.query", "observed.ret_docs"])]
    path = Path(path).resolve()
    if not path.is_file():
        raise SystemExit(f"Metrics file not found: {path}")
    spec = spec_from_file_location("ragang_observation_config", path)
    if spec is None or spec.loader is None:
        raise SystemExit("--metrics requires a Python file defining metrics()")
    module = module_from_spec(spec)
    sys.modules[spec.name] = module
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
        if not callable(getattr(module, "metrics", None)):
            raise SystemExit(f"{path.name} must define a function metrics() that returns a list of metrics.")
        metrics = module.metrics()
    finally:
        sys.path.pop(0)
    if not isinstance(metrics, (list, tuple)):
        raise SystemExit(f"metrics() in {path.name} returned {type(metrics).__name__}; return a list of metrics.")
    return list(metrics)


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


# Same split as the dashboard's measurementStatus (frontend/src/pages/Dashboard/analysis.ts): these
# reasons mean a prerequisite was missing, every other reason means the evaluation itself failed.
_UNMEASURED = frozenset({"not_evaluated", "insufficient_input", "missing_input", "degenerate_samples"})


class _MeasurementTally:
    """Count scored, failed and unmeasured results of each metric over the requests saved by one command."""

    def __init__(self):
        self.metrics = {}

    def add(self, number, results):
        """Count the results of one saved request and announce the first failure of each metric.

        Args:
            number: Input line of the request.
            results: Results of the request, in metric order.
        """
        for position, result in enumerate(results):
            entry = self.metrics.setdefault((position, result.metric), {"scored": 0, "unmeasured": 0, "failed": {}})
            if result.did_eval:
                entry["scored"] += 1
                continue
            failure = result.failure if isinstance(result.failure, dict) else {}
            kind = failure.get("type") if isinstance(failure.get("type"), str) else "not_evaluated"
            if kind in _UNMEASURED:
                entry["unmeasured"] += 1
                continue
            if not entry["failed"]:
                message = str(failure.get("message") or "").strip()[:200]
                print(f"Line {number}: {result.metric} could not be measured ({kind}" + (f": {message}" if message else "")
                      + ").", file=sys.stderr, flush=True)
            entry["failed"][kind] = entry["failed"].get(kind, 0) + 1

    def report(self, flow_id):
        """Print the metrics that failed to measure.

        Returns:
            True when a metric failed on at least one request and produced no score at all.
        """
        failing = [(name, entry) for (_, name), entry in self.metrics.items() if entry["failed"]]
        if not failing:
            return False
        print("Measurement failed on some saved requests. They are saved as failed and this command does not "
              "evaluate them again.")
        for name, entry in failing:
            reasons = ", ".join(f"{kind} {count}" for kind, count in sorted(entry["failed"].items()))
            print(f"  {name}: {entry['scored']} scored, {sum(entry['failed'].values())} failed ({reasons}), "
                  f"{entry['unmeasured']} not evaluated")
        unscored = [name for name, entry in failing if not entry["scored"]]
        if unscored:
            print(f"No score at all for: {', '.join(unscored)}. Check the judge with 'ragang judge check', fix the "
                  f"cause, delete the run shown by 'ragang history list -F {flow_id}' with 'ragang history delete', "
                  "and run the same command again.")
        return bool(unscored)


_BOM = b"\xef\xbb\xbf"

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
        SystemExit: If the input or metrics file is unusable, at least one record was rejected or skipped,
            or a metric failed to measure every saved request it was attempted on (status 1), or the user stopped it with Ctrl+C (status 130).
    """
    source = Path(args.input)
    if source.is_dir() or (not args.follow and not source.is_file()):
        raise SystemExit(f"Observation file not found: {source}")
    try:
        worker = ObservationEvaluator(args.flow_id, _load_metrics(args.metrics), project_root=Path.cwd(),
                                      storage=args.storage)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    saved = known = rejected = skipped = consecutive = 0
    tally = _MeasurementTally()
    reason = None
    interrupted = False
    lines = _lines(source, args.follow)
    try:
        for number, raw in lines:
            if not raw.strip():
                continue
            if number == 1 and raw.startswith(_BOM):
                # Windows editors start a UTF-8 file with a byte order mark.
                raw = raw[len(_BOM):]
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                print(f"Line {number} rejected (not UTF-8 text; save the file as UTF-8).", file=sys.stderr, flush=True)
                rejected += 1
                continue
            try:
                event = json.loads(text)
            except (ValueError, RecursionError):
                print(f"Line {number} rejected (invalid JSON).", file=sys.stderr, flush=True)
                rejected += 1
                continue
            try:
                # After repeated failures a batch only looks up the rest, so a hanging judge is not asked each time.
                new = (_record_when_available(worker, event, number) if args.follow
                       else worker.record(event, evaluate=consecutive < MAX_CONSECUTIVE_OUTAGES))
                if new:
                    saved += 1
                    consecutive = 0
                    tally.add(number, worker.last_results)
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
    except KeyboardInterrupt:
        # Ctrl+C is how a live feed is stopped. Every saved request is already on disk.
        interrupted = True
    finally:
        lines.close()
    print(f"{saved} saved, {known} already recorded, {rejected} rejected" + (f", {skipped} skipped." if skipped else "."))
    if skipped:
        print(f"Skipped requests were not saved. {reason} Then run the same command again.")
    unscored = tally.report(args.flow_id)
    if interrupted:
        print("Stopped. Run the same command again to continue; saved requests are not evaluated twice.")
        raise SystemExit(130)
    if rejected or skipped or unscored:
        raise SystemExit(1)
