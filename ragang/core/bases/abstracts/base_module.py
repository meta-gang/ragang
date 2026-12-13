import warnings
from abc import ABCMeta, abstractmethod
from typing import Any
import inspect

from ragang.core.bases.abstracts.base_metric import BaseMetric
from ragang.core.bases.datas.linker import Direction, Dependency, Linker
from ragang.core.bases.datas.performance import Performance
from ragang.core.bases.datas.state import State


class BaseModule(metaclass=ABCMeta):  # observer
    """Base class of every step in a flow.

    The parameter names of ``execute()`` define which upstream outputs the module receives.

    Attributes:
        module_id: Name of the module inside its flow.
        dependency: Incoming links.
        direction: Outgoing links, filled in by the container.
        metrics: Metrics evaluated after each execution.
        is_starter: Whether the module receives the query first.
        param_keys: Parameter names of ``execute()``.
        lazy_state: State of the current query, available only while ``execute()`` runs.
    """
    def __init__(self, module_id: str, linker: Linker = None, metrics: list[BaseMetric] | None = None,
                 is_starter: bool = False):
        """Configure the module.

        Args:
            module_id: Name made of letters, digits and underscores.
            linker: Modules this one depends on.
            metrics: Metrics evaluated after each execution.
            is_starter: Whether the module receives the query first.
        """
        self.module_id: str = module_id
        self.dependency: Dependency = linker.build(module_id) if linker else Dependency([], False)
        self.direction: Direction = Direction()
        self.metrics: list[BaseMetric] | None = metrics
        self.is_starter: bool = is_starter
        self.param_keys: list[str] = self.__required_params()
        self.lazy_state: State = None  # lazy injection, inject when call execute()

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-ready description of the module."""
        return {
            "module_id": self.module_id,
            "direction": self.direction.directions,
            "dependency": self.dependency.dependencies,
            "metrics": [m.__class__.__name__ for m in (self.metrics or [])],
            "is_starter": self.is_starter,
        }

    def __required_params(self) -> list[str]:
        return list(inspect.signature(self.execute).parameters.keys())

    # callable in execute only
    def get_performance(self, target_mid: str) -> list[Performance]:
        """Read the latest metric results of another module. Usable only inside ``execute()``.

        Args:
            target_mid: ID of the module to read.

        Returns:
            The results of its latest execution, or ``None`` when there is none.
        """
        if self.lazy_state is not None:
            if (packet := self.lazy_state.get_latest_packet(target_mid)) is not None:
                return packet.performances
            warnings.warn(f"Trying to get performance for module '{target_mid}' which is not yet executed or not exists", RuntimeWarning)
        return None

    @abstractmethod
    async def execute(self, *args, **kwargs):
        """Do the work of this module.

        Returns:
            A dictionary of output values. ``gen`` holds the answer, ``next`` selects successors and
            ``terminal`` ends the flow.
        """
        raise NotImplementedError(f"Please implement '{self.__class__.__name__}.execute()'")
