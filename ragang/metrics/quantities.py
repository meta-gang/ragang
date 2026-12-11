"""Exact business checks for a service field containing one duration or data size."""

from decimal import Decimal, localcontext
from functools import lru_cache
from importlib.metadata import version
import re

from ragang.core.bases.datas.performance import Performance
from ragang.metrics.profiles import ProfileCheck


# Keep the service contract small. In particular, a bare "m" or "KB" does not
# say unambiguously which convention the service used.
_UNITS = {
    "밀리초": "millisecond", "ms": "millisecond",
    "초": "second", "s": "second", "sec": "second", "second": "second", "seconds": "second",
    "분": "minute", "min": "minute", "minute": "minute", "minutes": "minute",
    "시간": "hour", "h": "hour", "hour": "hour", "hours": "hour",
    "일": "day", "day": "day", "days": "day",
    "주": "week", "week": "week", "weeks": "week",
    "비트": "bit", "bit": "bit", "bits": "bit",
    "바이트": "byte", "B": "byte", "byte": "byte", "bytes": "byte",
    "kB": "kilobyte", "MB": "megabyte", "GB": "gigabyte",
    "KiB": "kibibyte", "MiB": "mebibyte", "GiB": "gibibyte",
}
_QUANTITY = re.compile(r"([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)[ \t]*([a-zA-Z가-힣]+)")


@lru_cache(maxsize=1)
def _registry():
    try:
        from pint import UnitRegistry
    except ImportError as exc:
        raise ImportError('ExactQuantityCheck requires the "ragang[units]" extra.') from exc
    return UnitRegistry(non_int_type=Decimal)


def _parse(value):
    if not isinstance(value, str) or len(value) > 64:
        return None
    match = _QUANTITY.fullmatch(value.strip())
    if not match or match[2] not in _UNITS:
        return None
    number, unit = match.groups()
    if "," in number and len(number.partition(",")[0]) > 3:
        return None
    # Use exact decimal magnitudes even when the caller changed their Decimal context.
    with localcontext() as context:
        context.prec = 96
        return _registry().Quantity(Decimal(number.replace(",", "")), _UNITS[unit]).to_base_units()


class ExactQuantityCheck(ProfileCheck):
    """Check one policy value in a structured field or a quantity-only answer.

    The application identifies the field and the approved reference (e.g. a
    token's lifetime). Free-form answers, ranges and unlabeled numbers are
    unmeasured. A passing result applies only to this named criterion.
    """

    def __init__(self, param_src, profile_id, criterion_id, *, expected, rubric_version, project_root=None):
        super().__init__(param_src, profile_id, criterion_id,
                         rubric_version=rubric_version, project_root=project_root)
        self._reference = _parse(expected)
        if self._reference is None:
            raise ValueError("Expected a single explicit policy duration or data size, e.g. '30분' or '1 MiB'.")
        self.expected_quantity = expected.strip()
        self.pint_version = version("pint")

    def evaluate(self, observed) -> Performance:
        actual = _parse(observed)
        if actual is None:
            return Performance(metric=self.criterion_id, unit="binary", _eval=False, scope=self.result_scope(),
                               failure={"type": "insufficient_input",
                                        "message": "숫자와 단위가 하나로 특정된 값이 필요합니다."})
        reference = self._reference
        matches = actual.units == reference.units and actual.magnitude == reference.magnitude
        return Performance(metric=self.criterion_id, unit="binary", score=int(matches), direction="higher",
                           scope=self.result_scope(),
                           evidence=[{"reason": f"기준 {self.expected_quantity} · 확인한 값 {observed.strip()}"}])
