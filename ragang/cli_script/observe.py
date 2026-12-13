"""Import an existing service's JSONL requests once or follow its live output."""

from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import sys
import time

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


def run(args):
    """Run ``ragang observe``: evaluate JSONL records of an external service.

    Raises:
        SystemExit: If at least one record was rejected.
    """
    worker = ObservationEvaluator(args.flow_id, _load_metrics(args.metrics), project_root=Path.cwd(), storage=args.storage)
    saved = skipped = rejected = 0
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
            if worker.record(event):
                saved += 1
            else:
                skipped += 1
        except ObservationError as exc:
            print(f"Line {number} rejected ({exc}).", file=sys.stderr, flush=True)
            rejected += 1
    print(f"{saved} saved, {skipped} already recorded, {rejected} rejected.")
    if rejected:
        raise SystemExit(1)
