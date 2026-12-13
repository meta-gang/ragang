"""Indexed, crash-recoverable storage for observations from a running service."""

from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3


@contextmanager
def open_observations(path: Path):
    """Open the store for one writing transaction, creating it when needed.

    Args:
        path: SQLite file. A new file is readable by its owner only.

    Yields:
        The database connection. The transaction commits on success and rolls back on an error.
    """
    # The per-flow observer lock serializes writers and deduplicates paid evaluations.
    if not path.exists():
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    with closing(sqlite3.connect(path, timeout=30)) as db:
        db.execute("PRAGMA synchronous = FULL")
        db.execute("""
            CREATE TABLE IF NOT EXISTS observations (
                run_id TEXT NOT NULL, request_id TEXT NOT NULL, digest TEXT NOT NULL,
                history_key TEXT NOT NULL, payload TEXT NOT NULL,
                UNIQUE (run_id, request_id)
            )""")
        with db:
            yield db


def merge_observations(path: Path, history: dict):
    """Read a consistent snapshot without creating or modifying the store."""
    if not path.exists():
        return
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=30)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='observations'").fetchone():
            return
        for key, request_id, payload in db.execute(
            "SELECT history_key, request_id, payload FROM observations ORDER BY rowid"
        ):
            history.setdefault(key, {})[request_id] = json.loads(payload)
