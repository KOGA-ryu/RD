from __future__ import annotations

import math
from datetime import datetime
from typing import Iterable

import numpy as np

from app.market_state.types import FloatArray


def as_float_series(values: Iterable[float] | FloatArray, *, name: str) -> FloatArray:
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1:
        raise ValueError(f"{name} must be one-dimensional")
    return array


def require_same_length(*series: FloatArray) -> None:
    if not series:
        return
    expected = len(series[0])
    for array in series[1:]:
        if len(array) != expected:
            raise ValueError("series must have the same length")


def require_positive_finite(series: FloatArray, *, name: str) -> None:
    if not np.all(np.isfinite(series)):
        raise ValueError(f"{name} must contain only finite values")
    if not np.all(series > 0.0):
        raise ValueError(f"{name} must contain only positive values")


def require_nonnegative_finite(series: FloatArray, *, name: str) -> None:
    if not np.all(np.isfinite(series)):
        raise ValueError(f"{name} must contain only finite values")
    if not np.all(series >= 0.0):
        raise ValueError(f"{name} must contain only nonnegative values")


def require_window(window: int) -> None:
    if not isinstance(window, int) or window <= 0:
        raise ValueError("window must be a positive integer")


def require_ddof(*, window: int, ddof: int) -> None:
    if not isinstance(ddof, int) or ddof < 0:
        raise ValueError("ddof must be a nonnegative integer")
    if window <= ddof:
        raise ValueError("window must be greater than ddof")


def trailing_window_apply(values: FloatArray, *, window: int, func) -> FloatArray:
    require_window(window)
    result = np.full(len(values), np.nan, dtype=np.float64)
    for index in range(window - 1, len(values)):
        segment = values[index - window + 1 : index + 1]
        if np.any(~np.isfinite(segment)):
            continue
        result[index] = float(func(segment))
    return result


def require_timezone_aware(value: datetime, *, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


def safe_divide(numerator: float, denominator: float) -> float:
    if denominator == 0.0 or not math.isfinite(denominator):
        return math.nan
    return numerator / denominator


__all__ = [
    "as_float_series",
    "require_ddof",
    "require_nonnegative_finite",
    "require_positive_finite",
    "require_same_length",
    "require_timezone_aware",
    "require_window",
    "safe_divide",
    "trailing_window_apply",
]
