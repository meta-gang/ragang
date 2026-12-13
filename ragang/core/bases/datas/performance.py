from numbers import Real

from ragang.core.decorators.serializable import serializable


@serializable
class Performance:
    """Result of one metric: a score, or the reason why there is none.

    The private field names are part of the saved history format.
    """
    def __init__(self, score: float = 0, unit: str = '%', metric: str = 'Accuracy', _eval: bool = True,
                 evaluator: dict | None = None, failure: dict | None = None,
                 evidence: list[dict] | None = None, scope: dict | None = None,
                 direction: str | None = None, metric_version: str | None = None):
        """Create a result. A failure always makes it unscored.

        Args:
            score: Metric score.
            unit: Unit shown after the score.
            metric: Display name.
            _eval: Whether the metric produced a score.
            evaluator: Evaluator provenance, normally attached by the engine.
            failure: Reason for a missing score, with ``type`` and ``message``.
            evidence: Items that support the score.
            scope: What was evaluated, e.g. the number of documents.
            direction: ``higher`` or ``lower`` when one is better.
            metric_version: Version of the calculation.
        """
        self.__score: float | None = None
        if _eval is True and isinstance(failure, dict) and failure:
            _eval = False
        if _eval is True and isinstance(score, Real) and not isinstance(score, bool):
            try:
                self.__score = float(score)
            except (OverflowError, TypeError, ValueError):
                pass
        self.__unit: str = unit
        self.__metric: str = metric
        self.__did_eval: bool = _eval
        self.__evaluator: dict = {} if evaluator is None else evaluator
        self.__failure: dict | None = failure
        self.__evidence: list[dict] = [] if evidence is None else evidence
        self.__scope: dict = {} if scope is None else scope
        self.__direction: str | None = direction
        self.__metric_version: str | None = metric_version

    @property
    def score(self) -> float | None:
        """Score as a float, or ``None`` when there is none."""
        return self.__score

    @property
    def unit(self) -> str:
        """Unit of the score."""
        return self.__unit

    @property
    def metric(self) -> str:
        """Display name of the metric."""
        return self.__metric

    @property
    def did_eval(self) -> bool:
        """Whether the metric produced a score."""
        return self.__did_eval

    @property
    def evaluator(self) -> dict:
        """Provenance of the evaluator."""
        return self.__evaluator

    @property
    def failure(self) -> dict | None:
        """Reason for a missing score."""
        return self.__failure

    @property
    def evidence(self) -> list[dict]:
        """Items that support the score."""
        return self.__evidence

    @property
    def scope(self) -> dict:
        """What was evaluated."""
        return self.__scope

    @property
    def direction(self) -> str | None:
        """Whether a higher or a lower score is better."""
        return self.__direction

    @property
    def metric_version(self) -> str | None:
        """Version of the calculation."""
        return self.__metric_version

    def attach_context(self, evaluator: dict, failure: dict | None = None):
        """Attach safe evaluator provenance after a metric has executed."""
        self.__evaluator = evaluator
        if failure is not None:
            self.__failure = failure
            if isinstance(failure, dict) and failure:
                self.__did_eval = False
                self.__score = None

    def __str__(self):
        # light blue colored score text
        if self.__did_eval:
            unit_separator = "" if self.__unit == "%" else " "
            return f'{self.__metric}: {self.__score:.2f}{unit_separator}{self.__unit}'
        failure = self.__failure if isinstance(self.__failure, dict) else {}
        reason = failure.get("message") or failure.get("type")
        reply = ": ".join(str(value) for value in (
            f"HTTP {failure['http_status']}" if failure.get("http_status") else None, failure.get("server_message")) if value)
        if reason and reply:
            reason = f"{reason} Server reply: {reply}"
        return f"{self.__metric}: not evaluated" + (f" ({reason})" if reason else "")
