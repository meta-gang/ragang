"""Per-execution copies of modules that may hold clients, locks or connections.

Every execution works on its own copy of a module and its metrics, so state written in
``execute()`` or ``evaluate()`` never leaks into a concurrent or repeated execution. Clients,
locks, database connections and similar resources cannot be copied and are meant to be
shared, so the copies refer to the original object.
"""

import copy
import copyreg
from pickle import PicklingError
from typing import Any

from ragang.core.bases.abstracts.base_metric import BaseMetric
from ragang.core.bases.abstracts.base_module import BaseModule
from ragang.exceptions.user.module import ModuleCopyException

_COPY_HOOKS = ("__deepcopy__", "__reduce__", "__reduce_ex__", "__getstate__", "__setstate__")


def _has_plain_state(value: Any) -> bool:
    """Return whether copying ``vars(value)`` reproduces the object."""
    cls = type(value)
    if any(getattr(cls, name, None) is not getattr(object, name, None) for name in _COPY_HOOKS):
        return False
    reduced = value.__reduce_ex__(4)
    return (reduced[0] is copyreg.__newobj__ and reduced[1] == (cls,)
            and (reduced[2] is None or isinstance(reduced[2], dict)) and not any(reduced[3:5]))


def _copy_resource(value: Any, memo: dict) -> Any:
    # A failed deepcopy leaves half-built copies in its memo, so it works on a scratch one.
    attempt = dict(memo)
    try:
        result = copy.deepcopy(value, attempt)
    except MemoryError:
        raise
    except Exception:
        memo[id(value)] = value
        return value
    memo.update(attempt)
    return result


def _copy_value(value: Any, memo: dict) -> Any:
    if id(value) in memo:
        return memo[id(value)]
    if type(value) is dict:
        result = memo[id(value)] = {}
        for key, item in value.items():
            result[key] = _copy_value(item, memo)
        return result
    if type(value) is list:
        result = memo[id(value)] = []
        result.extend(_copy_value(item, memo) for item in value)
        return result
    if type(value) is tuple:
        items = tuple(_copy_value(item, memo) for item in value)
        return memo.setdefault(id(value), items)
    if isinstance(value, (BaseModule, BaseMetric)) and _has_plain_state(value):
        return _copy_component(value, memo)
    return _copy_resource(value, memo)


def _copy_component(component: Any, memo: dict) -> Any:
    result = memo[id(component)] = type(component).__new__(type(component))
    for name, value in vars(component).items():
        result.__dict__[name] = _copy_value(value, memo)
    return result


def isolated_module(module: BaseModule) -> BaseModule:
    """Copy a module for one execution.

    The module, its metrics and their ordinary attributes are copied. An attribute that cannot
    be copied, such as an adapter holding an HTTP client, is shared with the original and has to
    be safe for concurrent use.

    Args:
        module: Configured module of the flow.

    Returns:
        The copy for this execution.

    Raises:
        ModuleCopyException: If the module defines its own copy or pickle behavior and cannot be copied.
    """
    if _has_plain_state(module):
        return _copy_component(module, {})
    try:
        return copy.deepcopy(module)
    except (TypeError, PicklingError) as exc:
        raise ModuleCopyException(module.module_id, type(module).__name__, exc) from exc


def isolated_values(values: dict[str, Any], module_id: str, role: str) -> dict[str, Any]:
    """Copy the inputs or the output of a module.

    Args:
        values: Values by key.
        module_id: Module that receives or returned them.
        role: ``input`` or ``output``, used in the error.

    Returns:
        The copied values.

    Raises:
        ModuleCopyException: If a value cannot be copied. Values are stored with the run, so they
            are never shared.
    """
    if not isinstance(values, dict):
        return copy.deepcopy(values)
    memo: dict = {}
    result = {}
    for key, value in values.items():
        try:
            result[key] = copy.deepcopy(value, memo)
        except (TypeError, PicklingError) as exc:
            raise ModuleCopyException(module_id, f"{role} '{key}'", exc) from exc
    return result
