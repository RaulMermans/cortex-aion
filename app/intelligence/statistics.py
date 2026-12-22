"""Deterministic statistics over bounded results. Definitions and limits: docs/STATISTICAL_METHODS.md."""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil, sqrt
import statistics as stats
from typing import Optional, Sequence

MIN_DESCRIPTIVE = 5
MIN_TREND = 8
MIN_PAIRS = 10
MIN_BASELINE = 4
BASELINE_POINTS = 6
DRIFT_POINTS = 28
MIN_DRIFT = 10
MIN_RESIDUALS = 14
ANOMALY_THRESHOLD = 3.5
# Scales the median absolute deviation so it matches a standard deviation on normally distributed data.
MAD_TO_SIGMA = 1.4826
MOVING_WINDOW = {"day": 7, "week": 4, "month": 3}


@dataclass(frozen=True)
class Anomaly:
    index: int
    value: float
    expected: float
    times_typical: float


def summary(values: Sequence[float]) -> Optional[dict[str, Optional[float]]]:
    """Sample standard deviation and inclusive percentiles. None below MIN_DESCRIPTIVE values."""
    if len(values) < MIN_DESCRIPTIVE:
        return None
    cuts = stats.quantiles(values, n=20, method="inclusive")
    mean = stats.fmean(values)
    deviation = stats.stdev(values)
    return {
        "count": len(values),
        "min": min(values),
        "p10": cuts[1],
        "q1": cuts[4],
        "median": stats.median(values),
        "q3": cuts[14],
        "p90": cuts[17],
        "max": max(values),
        "mean": mean,
        "standard_deviation": deviation,
        # Relative spread has no meaning around zero or when values change sign.
        "variation": deviation / mean if min(values) >= 0 and mean > 0 else None,
    }


def histogram(values: Sequence[float]) -> list[dict[str, float]]:
    """Equal-width bins by the Freedman-Diaconis rule, held between 5 and 20."""
    if len(values) < MIN_DESCRIPTIVE:
        return []
    low, high = min(values), max(values)
    if low == high:
        return [{"from": low, "to": high, "count": len(values)}]
    quarters = stats.quantiles(values, n=4, method="inclusive")
    width = 2 * (quarters[2] - quarters[0]) / len(values) ** (1 / 3)
    bins = min(20, max(5, ceil((high - low) / width))) if width > 0 else 10
    step = (high - low) / bins
    counts = [0] * bins
    for value in values:
        counts[min(int((value - low) / step), bins - 1)] += 1
    return [{"from": low + step * i, "to": low + step * (i + 1), "count": count} for i, count in enumerate(counts)]


def moving_average(values: Sequence[Optional[float]], window: int) -> list[Optional[float]]:
    """Trailing average. A missing bucket is skipped, never zero; 70% of the window must be recorded."""
    out: list[Optional[float]] = []
    for index in range(len(values)):
        recorded = [item for item in values[max(0, index - window + 1) : index + 1] if item is not None]
        out.append(stats.fmean(recorded) if index + 1 >= window and len(recorded) >= window * 0.7 else None)
    return out


def correlation(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    """Pearson's r, or None for too few pairs or a variable that never changes."""
    if len(xs) != len(ys) or len(xs) < 2 or min(xs) == max(xs) or min(ys) == max(ys):
        return None
    mean_x, mean_y = stats.fmean(xs), stats.fmean(ys)
    shared = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    spread = sqrt(sum((x - mean_x) ** 2 for x in xs) * sum((y - mean_y) ** 2 for y in ys))
    return max(-1.0, min(1.0, shared / spread)) if spread else None


def trend(values: Sequence[Optional[float]]) -> Optional[dict[str, float | str]]:
    """Straight-line fit against position. A direction needs both a visible fit and a change of at least 5%."""
    points = [(float(index), value) for index, value in enumerate(values) if value is not None]
    if len(points) < MIN_TREND:
        return None
    xs, ys = [item[0] for item in points], [item[1] for item in points]
    fit = correlation(xs, ys)
    mean = stats.fmean(ys)
    slope = 0.0 if fit is None else fit * stats.stdev(ys) / stats.stdev(xs)
    change = slope * (xs[-1] - xs[0])
    relative = change / abs(mean) if mean else 0.0
    clear = fit is not None and abs(fit) >= 0.3 and abs(relative) >= 0.05
    return {
        "direction": ("rising" if change > 0 else "falling") if clear else "no clear direction",
        "fit": fit or 0.0,
        "change_over_range": change,
        "relative_change": relative,
    }


def anomalies(values: Sequence[Optional[float]], *, season: int = 1) -> Optional[list[Anomaly]]:
    """Compares each value with the median of the previous 6 at the same position in the season (same weekday for days).

    That expectation lags behind a season that rises or falls, so the recent usual gap is added to it. The typical gap is
    the median over the whole range, so one extreme value cannot hide itself. None means too little history to judge.
    """
    raw: list[tuple[int, float, float]] = []
    for index, value in enumerate(values):
        if value is None:
            continue
        earlier = [values[at] for at in range(index - season, -1, -season) if values[at] is not None][:BASELINE_POINTS]
        if len(earlier) >= MIN_BASELINE:
            expected = stats.median(earlier)
            raw.append((index, value - expected, expected))
    gaps: list[tuple[int, float, float]] = []
    for at, (index, gap, expected) in enumerate(raw):
        recent = [item[1] for item in raw[max(0, at - DRIFT_POINTS) : at]]
        if len(recent) >= MIN_DRIFT:
            drift = stats.median(recent)
            gaps.append((index, gap - drift, expected + drift))
    if len(gaps) < MIN_RESIDUALS:
        return None
    typical = stats.median(abs(gap) for _index, gap, _expected in gaps) * MAD_TO_SIGMA
    if typical == 0:
        return []
    return [
        Anomaly(index=index, value=gap + expected, expected=expected, times_typical=abs(gap) / typical)
        for index, gap, expected in gaps
        if abs(gap) / typical > ANOMALY_THRESHOLD
    ]
