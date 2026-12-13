from typing import Any

from ragang.core.bases.datas.performance import Performance
from ragang.core.decorators.serializable import serializable


@serializable
class Packet:
    """Output of one module execution.

    Attributes:
        src: ID of the module.
        execution_id: ID of the execution.
        data: Raw module output.
        formed_output: Parameters prepared for each selected successor.
        performances: Metric results of this execution.
        x_time: Execution time in seconds, without metrics.
        is_starter: Whether the module received the query first.
        evaluator_time: Metric time in seconds.
        is_answer: Whether the output is the final answer.
    """
    def __init__(self, src_mid: str, data: dict[str, object], formed_output: dict[str, dict[str, Any]],
                 performances: list[Performance], x_time: float | None, *,
                 terminal: bool | None = None, evaluator_time: float = 0.0,
                 is_starter: bool = False, execution_id: str | None = None):
        self.src: str = src_mid  # src_mid
        self.execution_id: str | None = execution_id
        self.data: dict[str, Any] = data  # {key: value}
        self.formed_output: dict[str, dict[str, Any]] = formed_output  # {dst_mid: dict}
        self.performances: list[Performance] = performances
        self.x_time: float = x_time  # sec
        self.is_starter: bool = is_starter
        self.evaluator_time: float = evaluator_time
        # A generation with a selected successor is a draft. Leaf generations
        # retain the historical terminal behavior unless explicitly overridden.
        self.is_answer: bool = ('gen' in data and not formed_output) if terminal is None else terminal
