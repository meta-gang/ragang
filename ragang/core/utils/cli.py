import errno
import importlib.util
import json
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4

from ragang.core.bases.datas.state import State
from ragang.core.utils.observation_store import merge_observations
from ragang.exceptions.user.cli import NoConfigFileException


def read_queries(path: Path, *, generated: bool = False) -> list[str]:
    """Use the same input contract for CLI and dashboard batch execution.

    A UTF-8 byte order mark, which Windows editors add, is not part of the first question.

    Raises:
        ValueError: If the file is not UTF-8, the generated JSON is malformed, or no question remains.
    """
    try:
        with open(path, encoding='utf-8-sig') as source:
            text = source.read()
    except UnicodeDecodeError:
        raise ValueError('The query file is not UTF-8 text. Save it as UTF-8 and try again') from None
    if generated:
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise ValueError(f'The generated query file is not valid JSON ({exc.msg} at line {exc.lineno})') from None
        if not isinstance(data, dict) or not isinstance(data.get('query'), list):
            raise ValueError("Generated query JSON must contain a 'query' array")
        values = [item.get('query') if isinstance(item, dict) else item for item in data['query']]
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError('Generated queries must be non-empty strings')
        queries = [value.strip() for value in values]
    else:
        queries = [line.strip() for line in text.split('\n') if line.strip()]
    if not queries:
        raise ValueError('The query file contains no non-empty questions')
    return queries


def history_path(flow_id: str, project_root: Path | None = None) -> Path:
    """Return the history file of a flow.

    Args:
        flow_id: Flow name, which becomes the file name.
        project_root: Project directory. Defaults to the working directory.

    Returns:
        Path to the JSON history. The file may not exist.

    Raises:
        ValueError: If the flow name is not a safe file name.
    """
    if (not isinstance(flow_id, str) or not flow_id.strip() or flow_id in {'.', '..'}
            or any(character in '/\\\x00' or ord(character) < 32 for character in flow_id)):
        raise ValueError("History flow_id must be a safe file name without path separators")
    return (project_root or Path.cwd()) / 'history' / f"{flow_id}.json"


def history_revision(path: Path):
    """Return a value that changes whenever the file does, or ``None`` when it is missing."""
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def run_started_at(states) -> str | None:
    """The first saved state anchors the run, including for numerically named requests."""
    if not isinstance(states, dict):
        return None
    for state in states.values():
        metadata = state.get("run_metadata") if isinstance(state, dict) else None
        started = metadata.get("started_at") if isinstance(metadata, dict) else None
        if isinstance(started, str) and started:
            return started
    return None


class LockTimeout(TimeoutError):
    """Another process kept a lock for too long."""


def _try_lock(lock) -> bool:
    try:
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError as error:
        if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
            raise
        return False


@contextmanager
def file_lock(path: Path, *, timeout: float | None = None):
    """Serialize writers across processes using a dedicated lock file.

    Args:
        path: Lock file. It is created when needed and never removed.
        timeout: Seconds to wait for the lock. ``None`` waits until it is free.

    Raises:
        LockTimeout: If the lock is still taken after ``timeout`` seconds.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a+b') as lock:
        os.chmod(lock.name, 0o600)
        if os.name == 'nt':
            import msvcrt
            if lock.tell() == 0:
                lock.write(b'0')
                lock.flush()
            lock.seek(0)
        if timeout is not None:
            deadline = time.monotonic() + timeout
            while not _try_lock(lock):
                if time.monotonic() >= deadline:
                    raise LockTimeout("The history is in use by another process.")
                time.sleep(0.05)
        elif os.name == 'nt':
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == 'nt':
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def update_history(flow_id: str, ts: float, results: list[State], *, project_root: Path | None = None):
    """Atomically save complete States, grouping calls by engine run_id.

    The timestamp prefix preserves chronological ordering and legacy histories.
    A run UUID prevents independent executions in the same second from merging.

    Args:
        flow_id: Flow that produced the results.
        ts: Time of the run in epoch seconds.
        results: States to save.
        project_root: Project directory. Defaults to the working directory.

    Returns:
        The history key of the last saved state, or ``None`` without results.

    Raises:
        ValueError: If the existing history file is not a mapping. It is left unchanged.
    """
    if not results:
        return None
    path = history_path(flow_id, project_root)
    # Preserve legacy host-local ordering; started_at carries the unambiguous UTC time.
    timestamp = datetime.fromtimestamp(ts).strftime("%y%m%d%H%M%S%f")
    fallback_id = str(uuid4())
    with file_lock(path.with_suffix('.lock')):
        history = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        if not isinstance(history, dict):
            raise ValueError("History must be a mapping of runs; the existing file was preserved")
        last_key = None
        for state in results:
            payload = state.serialize()
            metadata = payload.get('run_metadata')
            if not isinstance(metadata, dict):
                metadata = payload['run_metadata'] = {}
            run_id = metadata.get('run_id')
            if not isinstance(run_id, str) or not run_id.strip():
                run_id = metadata['run_id'] = fallback_id
            metadata.setdefault('started_at', datetime.fromtimestamp(ts, tz=timezone.utc).isoformat())
            # Repeated delivery of the same engine run updates that run only.
            key = next((key for key, states in history.items()
                        if any((item.get('run_metadata') or {}).get('run_id') == run_id
                               for item in states.values() if isinstance(item, dict))), None)
            key = key or f"{timestamp}-{run_id}"
            history.setdefault(key, {})[state.q_id] = payload
            last_key = key
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                             prefix=f'.{flow_id}.', delete=False) as output:
                temporary = output.name
                json.dump(history, output, indent=2, ensure_ascii=False, allow_nan=False)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, path)
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)
    return last_key



def get_history(flow_id: str, *, project_root: Path | None = None, include_observations: bool = True):
    """Read engine and external evaluation history grouped by run and request.

    Args:
        flow_id: Flow to read.
        project_root: Project directory. Defaults to the working directory.
        include_observations: Whether to merge the SQLite observation store.

    Returns:
        ``{run_key: {query_id: state, ...}, ...}``, empty when nothing was saved.
    """
    path = history_path(flow_id, project_root)
    history: dict = dict()
    if path.exists():
        with open(path, 'r', encoding='utf-8') as f:
            history = json.load(f)
    if include_observations:
        merge_observations(path.with_suffix('.sqlite3').absolute(), history)
    return history

def load_user_config():
    """Import ``settings.py`` from the working directory.

    Returns:
        The loaded module.

    Raises:
        NoConfigFileException: If the file does not exist.
    """
    config_path = Path(os.getcwd()) / 'settings.py'

    if not config_path.exists():
        raise NoConfigFileException()

    spec = importlib.util.spec_from_file_location('user_config', config_path)

    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load spec from {config_path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module
