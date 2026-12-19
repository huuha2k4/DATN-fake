"""Pure robust statistics shared by anomaly_engine (AI 4) and the analysis core. No numpy needed."""
from __future__ import annotations

from statistics import median
from typing import Sequence

# Robust gate thresholds (unchanged from anomaly_engine): ratio to the category median and the
# MAD-based robust z with the 0.6745 consistency factor (Iglewicz & Hoaglin).
RATIO_OUTLIER, Z_OUTLIER, EXTREME = 3.0, 3.5, 6.0


def robust_gate(amount: float, median_value: float, mad: float) -> dict:
    """statistical = ratio >= 3 or z >= 3.5; extreme = ratio >= 6 or z >= 6. An outlier is not fraud."""
    ratio = float(amount) / max(float(median_value or 0.0), 1.0)
    robust_z = 0.6745 * abs(float(amount) - float(median_value or 0.0)) / mad if mad and mad > 0 else 0.0
    return {"ratio": ratio, "robustZ": robust_z,
            "statistical": ratio >= RATIO_OUTLIER or robust_z >= Z_OUTLIER,
            "extreme": ratio >= EXTREME or robust_z >= EXTREME}


def mad(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    center = median(values)
    return float(median([abs(v - center) for v in values]))


def theil_sen_slope(values: Sequence[float]) -> float | None:
    """Median of pairwise slopes over equally spaced points; robust to one odd month."""
    pairs = [(values[j] - values[i]) / (j - i) for i in range(len(values)) for j in range(i + 1, len(values))]
    return float(median(pairs)) if pairs else None


def cv(values: Sequence[float]) -> float | None:
    """Sample coefficient of variation; None when the mean is not positive or fewer than 2 values."""
    if len(values) < 2:
        return None
    mean = sum(values) / len(values)
    if mean <= 0:
        return None
    var = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
    return var ** 0.5 / mean


RECURRING_TOLERANCE, RECURRING_MIN, MIN_ROWS = 0.10, 2, 5


def one_off_flags(amounts: Sequence[float]) -> list[bool]:
    """True for an amount that is extreme for its category (robust gate) and not recurring
    (fewer than 2 other amounts within ±10%). Needs ≥ 5 amounts; otherwise nothing is flagged."""
    if len(amounts) < MIN_ROWS:
        return [False] * len(amounts)
    center, spread = median(amounts), mad(amounts)
    flags = []
    for x in amounts:
        similar = sum(1 for y in amounts if abs(y - x) <= RECURRING_TOLERANCE * x) - 1
        flags.append(robust_gate(x, center, spread)["extreme"] and similar < RECURRING_MIN)
    return flags
