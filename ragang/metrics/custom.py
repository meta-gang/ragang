from ragang.core.bases.abstracts.base_metric import BaseMetric


class CustomMetric(BaseMetric):
    """Base class for user-defined metrics. Implement ``evaluate()`` in a subclass."""
    def __init__(self, param_src: list[str]):
        super().__init__(param_src)
