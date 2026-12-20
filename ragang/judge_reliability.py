"""How far judge scores can be trusted: agreement between judgments, and means corrected by human labels.

The functions take plain values so that they can be used on calibration reports, on exported
judgments, or on scores that an application recorded elsewhere. A missing judgment is ``None``
and is left out; it is never replaced by a guessed value.
"""

import math
from collections import Counter
from itertools import combinations
from statistics import NormalDist

_LEVELS = ("nominal", "interval")


def _measured(value):
    if value is None:
        return False
    if not isinstance(value, (bool, int, float, str)):
        raise ValueError("Judgments must be categories, numbers or None")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Judgments must be finite")
    return True


def cohen_kappa(first, second):
    """Agreement of two raters on the same items, corrected for chance.

    Args:
        first: Category per item from one rater, ``None`` when unmeasured.
        second: Category per item from the other rater, in the same order.

    Returns:
        ``pairs`` (items both measured), ``observed_agreement``, ``expected_agreement`` and
        ``kappa``. Kappa is ``None`` when no pair was measured or when chance agreement is 1
        (both raters always gave one and the same category), because it is undefined then.

    Raises:
        ValueError: If the lists differ in length or hold a value that is not a category.
    """
    if len(first) != len(second):
        raise ValueError("Both raters must judge the same items")
    pairs = [(a, b) for a, b in zip(first, second) if _measured(a) and _measured(b)]
    result = {"pairs": len(pairs), "observed_agreement": None, "expected_agreement": None, "kappa": None}
    if not pairs:
        return result
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[c] * right[c] for c in left) / (n * n)
    result.update(observed_agreement=observed, expected_agreement=expected)
    if expected < 1:
        result["kappa"] = (observed - expected) / (1 - expected)
    return result


def krippendorff_alpha(units, level="nominal"):
    """Krippendorff's alpha for any number of raters with missing judgments.

    Args:
        units: One list per item with the value from each rater (or repeat), ``None`` when missing.
        level: ``nominal`` for categories, ``interval`` for scores on a numeric scale.

    Returns:
        ``units`` (items with at least two values), ``values`` (paired values used) and ``alpha``.
        Alpha is ``None`` when fewer than two values can be paired or when every value is the
        same, since disagreement expected by chance is then zero.

    Raises:
        ValueError: For an unknown level, or a non-numeric value with ``interval``.
    """
    if level not in _LEVELS:
        raise ValueError(f"level must be one of {_LEVELS}")
    pairable = []
    for unit in units:
        values = [value for value in unit if _measured(value)]
        if level == "interval" and any(isinstance(value, (str, bool)) for value in values):
            raise ValueError("Interval alpha needs numeric judgments")
        if len(values) >= 2:
            pairable.append(values)
    total = sum(map(len, pairable))
    result = {"units": len(pairable), "values": total, "alpha": None}
    if total < 2:
        return result

    def distance(a, b):
        return float(a != b) if level == "nominal" else (a - b) ** 2

    observed = 0.0
    for values in pairable:
        observed += sum(distance(a, b) for a, b in combinations(values, 2)) * 2 / (len(values) - 1)
    observed /= total
    pooled = [value for values in pairable for value in values]
    if level == "nominal":
        counts = Counter(pooled)
        expected = (total * total - sum(c * c for c in counts.values())) / (total * (total - 1))
    else:
        expected = sum(distance(a, b) for a, b in combinations(pooled, 2)) * 2 / (total * (total - 1))
    if expected > 0:
        result["alpha"] = 1 - observed / expected
    return result


def repeat_agreement(units):
    """Summarize repeated judgments of the same items by one judge.

    Args:
        units: One list per item with the judgment of each repeat, ``None`` when unmeasured.

    Returns:
        ``items``, ``compared_items`` (at least two measured repeats), ``items_with_disagreement``,
        ``disagreement_rate`` and nominal ``krippendorff_alpha``.
    """
    compared = [[value for value in unit if _measured(value)] for unit in units]
    compared = [values for values in compared if len(values) >= 2]
    disagreeing = sum(len(set(values)) > 1 for values in compared)
    return {"items": len(units), "compared_items": len(compared), "items_with_disagreement": disagreeing,
            "disagreement_rate": disagreeing / len(compared) if compared else None,
            "krippendorff_alpha": krippendorff_alpha(units)["alpha"]}


def _numbers(values, name):
    values = list(values)
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values):
        raise ValueError(f"{name} must be finite numbers")
    return [float(v) for v in values]


def _mean(values):
    return sum(values) / len(values)


def _variance(values):
    mean = _mean(values)
    return sum((v - mean) ** 2 for v in values) / (len(values) - 1)


def _covariance(xs, ys):
    mx, my = _mean(xs), _mean(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (len(xs) - 1)


def ppi_mean(human_labels, judge_on_labeled, judge_on_unlabeled, *, confidence=0.95, tuned=True):
    """Estimate the mean human score from many judge scores and a few human labels.

    This is prediction-powered inference (PPI++; Angelopoulos et al., 2023): the judge mean on
    the unlabeled items is corrected by the judge's average error on the labeled items. The
    labeled items must be a uniformly random sample of the same population as the unlabeled
    items, and the human label must use the same scale and criterion as the judge score. When
    ``tuned`` is true the weight on the judge is chosen from the data and kept within [0, 1],
    so an uninformative judge reduces to the human-only mean.

    Args:
        human_labels: Human score of each labeled item.
        judge_on_labeled: Judge score of the same labeled items, in the same order.
        judge_on_unlabeled: Judge score of each item without a human label.
        confidence: Coverage of the normal-approximation interval.
        tuned: Whether to choose the judge weight from the data, otherwise it is 1 (plain PPI).

    Returns:
        The corrected mean and interval, the human-only mean and interval for comparison, the
        uncorrected judge mean, the weight, and the counts. ``interval`` is ``None`` when the
        variance cannot be estimated. Intervals are cut to the observed range of labels and
        scores (``interval_clipped_to``), and ``warning`` is set below 30 labeled items.

    Raises:
        ValueError: If fewer than two items are labeled, no item is unlabeled, the labeled lists
            differ in length, a score is not a finite number, or ``confidence`` is not in (0, 1).
    """
    y = _numbers(human_labels, "Human labels")
    f = _numbers(judge_on_labeled, "Judge scores")
    unlabeled = _numbers(judge_on_unlabeled, "Judge scores")
    if len(y) != len(f):
        raise ValueError("Each labeled item needs both a human label and a judge score")
    if len(y) < 2 or not unlabeled:
        raise ValueError("Supply at least two labeled items and one unlabeled item")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    n, big_n = len(y), len(unlabeled)
    z = NormalDist().inv_cdf(0.5 + confidence / 2)
    var_f = _variance(f + unlabeled)
    weight = 1.0
    if tuned:
        weight = 0.0 if var_f == 0 else _covariance(y, f) / ((1 + n / big_n) * var_f)
        weight = min(1.0, max(0.0, weight))
    estimate = _mean(y) + weight * (_mean(unlabeled) - _mean(f))
    residuals = [a - weight * b for a, b in zip(y, f)]
    variance = (weight ** 2) * (_variance(unlabeled) if big_n > 1 else 0.0) / big_n + _variance(residuals) / n
    classical_variance = _variance(y) / n

    # A mean cannot leave the range of the scale, but a normal approximation on few labels can.
    low, high = min(y + f + unlabeled), max(y + f + unlabeled)
    clipped = []

    def interval(center, var):
        if var <= 0:
            return None
        bounds = [center - z * math.sqrt(var), center + z * math.sqrt(var)]
        if bounds[0] < low or bounds[1] > high:
            clipped.append(True)
        return [max(low, bounds[0]), min(high, bounds[1])]

    corrected = interval(estimate, variance)
    human = interval(_mean(y), classical_variance)
    return {
        "estimate": estimate, "interval": corrected, "confidence": confidence,
        "human_only": {"estimate": _mean(y), "interval": human},
        "interval_clipped_to": [low, high] if clipped else None,
        "warning": (f"Only {n} labeled items: the normal-approximation interval can be too narrow. "
                    "Label at least 30 items.") if n < 30 else None,
        "judge_only_estimate": _mean(f + unlabeled), "judge_bias_on_labeled": _mean(f) - _mean(y),
        "judge_weight": weight, "labeled": n, "unlabeled": big_n,
        # How many human labels alone would give the same interval width.
        "effective_labeled": n * classical_variance / variance if variance > 0 and classical_variance > 0 else None,
    }
