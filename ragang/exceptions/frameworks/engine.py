class FlowIdNotFoundException(Exception):
    """The engine has no flow with this ID."""


class FlowExecutionLimitException(RuntimeError):
    """A flow reached ``max_steps`` without an answer."""
