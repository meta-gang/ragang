"""List and delete saved evaluation runs of a flow."""

from contextlib import closing
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from ragang.core.utils.cli import LockTimeout, file_lock, get_history, history_path, run_started_at

# A re-score or an evaluation holds its lock while the judge answers.
_LOCK_SECONDS = 10


class RunNotFound(LookupError):
    """No saved run, or more than one, matches the given name."""


class HistoryBusy(RuntimeError):
    """An evaluation of this flow is writing its history."""


class RunHasDependents(RuntimeError):
    """Other runs were scored from the answers of this run.

    Attributes:
        dependents: History keys of those runs.
    """

    def __init__(self, dependents: list[str]):
        super().__init__(f"{len(dependents)} re-scored run(s) use the answers of this run.")
        self.dependents = dependents


@dataclass(frozen=True)
class SavedRun:
    """Summary of a saved run.

    Attributes:
        key: History key, which identifies the run within its flow.
        run_id: Engine or observation run ID, if recorded.
        started_at: ISO 8601 start time, if recorded.
        release: Evaluated release, if recorded.
        requests: Number of saved requests.
        source: History key of the run whose answers were re-scored, if any.
    """
    key: str
    run_id: str | None
    started_at: str | None
    release: str | None
    requests: int
    source: str | None = field(default=None)


def _metadata(states) -> dict:
    for state in states.values() if isinstance(states, dict) else ():
        if isinstance(state, dict) and isinstance(state.get("run_metadata"), dict):
            return state["run_metadata"]
    return {}


def list_runs(flow_id: str, *, project_root: Path | None = None) -> list[SavedRun]:
    """Return the saved runs of a flow from the oldest to the newest.

    Args:
        flow_id: Flow to read.
        project_root: Project directory. Defaults to the working directory.

    Returns:
        One summary per run.
    """
    return _summaries(get_history(flow_id, project_root=project_root))


def _summaries(history) -> list[SavedRun]:
    runs = []
    for key, states in history.items():
        metadata = _metadata(states)
        runs.append(SavedRun(key, metadata.get("run_id"), run_started_at(states), metadata.get("release"),
                             len(states) if isinstance(states, dict) else 0, metadata.get("evaluation_source")))
    return sorted(runs, key=lambda run: (run.started_at or "", run.key))


def delete_run(flow_id: str, run: str, *, project_root: Path | None = None, cascade: bool = False) -> list[str]:
    """Delete one saved run for good.

    Args:
        flow_id: Flow of the run.
        run: History key or run ID, in full.
        project_root: Project directory. Defaults to the working directory.
        cascade: Also delete the runs that re-scored the answers of this run.

    Returns:
        History keys of the deleted runs.

    Raises:
        RunNotFound: If the name matches no run or several runs.
        RunHasDependents: If re-scored runs depend on it and ``cascade`` is false. Nothing is deleted.
        HistoryBusy: If an evaluation of the flow does not finish in time. Nothing is deleted.
    """
    path = history_path(flow_id, project_root)
    database = path.with_suffix(".sqlite3")
    if not path.exists() and not database.exists():
        raise RunNotFound("This flow has no saved runs.")
    try:
        # The order is the one in which a re-score takes these locks.
        with file_lock(path.parent / ".evaluators" / (path.name + ".replay.lock"), timeout=_LOCK_SECONDS), \
                file_lock(path.parent / ".observers" / (path.name + ".lock"), timeout=_LOCK_SECONDS), \
                file_lock(path.with_suffix(".lock"), timeout=_LOCK_SECONDS):
            runs = _summaries(get_history(flow_id, project_root=project_root))
            matches = [item for item in runs if item.key == run] or [item for item in runs if item.run_id == run]
            if len(matches) != 1:
                raise RunNotFound("No saved run has this name." if not matches else
                                  "Several saved runs have this ID. Use the history key.")
            target = matches[0]
            dependents = [item.key for item in runs if item.source == target.key and item.key != target.key]
            if dependents and not cascade:
                raise RunHasDependents(dependents)
            keys = [target.key, *dependents]
            # The indexed store first: if it fails, the JSON history is still complete.
            _delete_observations(database, keys)
            _delete_states(path, keys)
            return keys
    except LockTimeout:
        raise HistoryBusy("An evaluation is being saved for this flow. Try again when it has finished.") from None


def _delete_observations(database: Path, keys: list[str]) -> None:
    if not database.exists():
        return
    with closing(sqlite3.connect(database, timeout=30)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='observations'").fetchone():
            return
        # Questions and answers may be confidential. Overwrite them, then rebuild the file, because SQLite
        # leaves older copies of moved rows in unused space.
        db.execute("PRAGMA secure_delete = ON")
        db.execute("PRAGMA synchronous = FULL")
        with db:
            db.executemany("DELETE FROM observations WHERE history_key = ?", [(key,) for key in keys])
        try:
            db.execute("VACUUM")
        except sqlite3.OperationalError:
            pass  # Needs free disk space. The run itself is already deleted.


def _delete_states(path: Path, keys: list[str]) -> None:
    if not path.exists():
        return
    history = json.loads(path.read_text(encoding="utf-8"))
    remaining = {key: states for key, states in history.items() if key not in keys}
    if len(remaining) == len(history):
        return
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.stem}.",
                                         delete=False) as output:
            temporary = output.name
            json.dump(remaining, output, indent=2, ensure_ascii=False, allow_nan=False)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
