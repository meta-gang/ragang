from ragang.core.bases.datas.state import State
from ragang.core.decorators.serializable import serializable


@serializable
class FlowStorage:
    """Graph of a flow and the results of its queries.

    Attributes:
        flow_id: Name of the flow.
        flow_graph: Links as ``(source, destination)`` pairs.
        results: Final states keyed by query ID.
    """
    def __init__(self, flow_id: str, flow_graph: list[tuple[str, str]]) -> None:
        self.flow_id: str = flow_id
        self.flow_graph: list[tuple[str, str]] = flow_graph
        self.results: dict[str, State] = {}

    def set_result(self, q_id: str, result: State) -> None:
        """Store the state of a query."""
        self.results[q_id] = result

    def get_result(self, q_id: str) -> State:
        """Return the state of a query."""
        return self.results[q_id]
