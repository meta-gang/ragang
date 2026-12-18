import importlib
import sys
from pathlib import Path

from ragang.core.bases.abstracts.base_engine import FlowEngine
from ragang.exceptions.frameworks.general import RagangLoadError
from ragang.exceptions.user.cli import NoEntryPointException, InvalidFlowIdException
from ragang.exceptions.user.structure import RagangStructureException


def load_user_containers(proj_root: str):
    """Import ``containers()`` from the project's ``manager.py``.

    Args:
        proj_root: Project directory. It is added to ``sys.path``.

    Returns:
        The ``containers`` function.

    Raises:
        NoEntryPointException: If ``manager.py`` does not exist.
        RagangStructureException: If it does not define ``containers()``.
        RagangLoadError: If importing it fails.
    """
    root = Path(proj_root).resolve()
    sys.path.insert(0, str(root))
    try:
        entry_path = root / 'manager.py'
        if not entry_path.exists():
            raise NoEntryPointException()

        module = importlib.import_module("manager")  # import user_root/manager.py

        if not hasattr(module, "containers"):  # if containers() is not exist in user_root/manager.py
            raise RagangStructureException("manager.py must define a 'containers()' function")

        return module.containers
    except (NoEntryPointException, RagangStructureException):
        raise  # these already say what the user has to do; do not bury them
    except Exception as e:
        raise RagangLoadError(f"Failed to load containers() from {proj_root}/manager.py") from e


def create_engine(root_path: str, flow_id: str) -> FlowEngine:
    """Create an engine for the flows of a project.

    Args:
        root_path: Project directory.
        flow_id: Flow to load, or ``None`` for all.

    Returns:
        The engine.

    Raises:
        InvalidFlowIdException: If the flow does not exist.
    """
    load_containers = load_user_containers(root_path)  # load entrypoint
    containers = load_containers()
    target_containers = []

    if flow_id is None:
        return FlowEngine(containers, project_root=root_path)

    for container in containers:
        if container.flow_id == flow_id:
            target_containers.append(container)

    if len(target_containers) == 0:
        available = ", ".join(sorted(str(container.flow_id) for container in containers)) or "none"
        raise InvalidFlowIdException(f"Flow id '{flow_id}' is not defined in manager.py. Available flow ids: {available}")


    return FlowEngine(target_containers, project_root=root_path)
