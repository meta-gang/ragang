from abc import ABCMeta, abstractmethod

from ragang.core.bases.datas.performance import Performance
from ragang.exceptions.user.metric import MetricParamSourceException


class BaseMetric(metaclass=ABCMeta):
    """Base class of every metric.

    Attributes:
        param_refs: Parameter sources, resolved in the order of the ``evaluate()`` arguments.
    """
    def __init__(self, param_src: list[str]):
        """Keep the parameter sources.

        Args:
            param_src: Sources in the form ``module_id.key``.

        Raises:
            MetricParamSourceException: If the sources are missing or malformed.
        """
        if param_src is None:
            raise MetricParamSourceException(f"Metric '{self.__class__.__name__}' parameter source is not defined.")
        for r in param_src:
            if '.' not in r:  # TODO: use pattern match via regex
                raise MetricParamSourceException(
                    f"{self.__class__.__name__} got invalid ref '{r}'. Expected 'module_id.key'")
        self.param_refs: list[str] = param_src

    @abstractmethod
    def evaluate(self, *args, **kwargs) -> Performance:
        """Score the resolved parameters.

        Returns:
            The score, or an unscored ``Performance`` with a failure reason.
        """
        raise NotImplementedError(f"Please implement '{self.__class__.__name__}.evaluate()'")
