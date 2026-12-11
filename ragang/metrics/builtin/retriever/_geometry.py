"""Numerical operations for retrieval metrics on finite, nonzero embeddings."""

import numpy as np


def _integer_direction(vector):
    # Binary floats have power-of-two denominators. A positive common scale
    # retains the exact direction and permits integer dot products.
    ratios = [float(value).as_integer_ratio() for value in vector]
    common_denominator = max(denominator for _, denominator in ratios)
    return [numerator * (common_denominator // denominator) for numerator, denominator in ratios]


def _exact_cosine_at_least(vector, other, threshold):
    dot = sum(x * y for x, y in zip(vector, other))
    if threshold == 0:
        return dot >= 0
    if dot >= 0 and threshold < 0:
        return True
    if dot <= 0 and threshold > 0:
        return False
    numerator, denominator = float(threshold).as_integer_ratio()
    dot_squared = (dot * denominator) ** 2
    target_squared = numerator ** 2 * sum(x * x for x in vector) * sum(y * y for y in other)
    return dot_squared >= target_squared if dot > 0 else dot_squared <= target_squared


def cosine_at_least(vector, others, direction, other_directions, threshold):
    """Compare cosines inclusively, resolving near-boundary dot products exactly."""
    if threshold == -1:
        return np.ones(len(others), dtype=bool)
    similarities = other_directions @ direction
    matches = similarities >= threshold
    # The error in normalization and a length-d dot product grows with d.
    # This margin only selects exact recomputation; it never relaxes the cutoff.
    margin = 8 * len(vector) * np.finfo(float).eps
    uncertain = np.flatnonzero(np.abs(similarities - threshold) <= margin)
    integers = None
    for index in uncertain:
        other = others[index]
        if np.array_equal(vector, other):
            matches[index] = True
            continue
        if threshold == 0:
            # Sparse embeddings commonly have disjoint support. Resolve cases
            # without cancellation directly, without multiplying tiny components.
            shared = (vector != 0) & (other != 0)
            opposite = np.signbit(vector) != np.signbit(other)
            if not np.any(shared & opposite):
                matches[index] = True
                continue
            if not np.any(shared & ~opposite):
                matches[index] = False
                continue
        if integers is None:
            integers = _integer_direction(vector)
        matches[index] = _exact_cosine_at_least(integers, _integer_direction(other), threshold)
    return matches


def mean_cosine_distance(directions):
    """Mean half squared distance over distinct pairs of unit vectors, in O(nd)."""
    # Center relative to one document to retain small differences between near duplicates.
    centered = directions - directions[0]
    centered -= centered.mean(axis=0)
    total = np.einsum("ij,ij->", centered, centered)
    return float(np.clip(total / (len(directions) - 1), 0, 2))
