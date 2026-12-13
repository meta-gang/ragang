class MetricParamSourceException(TypeError):
    """The parameter sources of a metric are missing or malformed."""
    def __init__(self, msg: str):
        super().__init__(msg)
