from __future__ import annotations

import math

import numpy as np

from app.market_state._common import (
    as_float_series,
    require_ddof,
    require_positive_finite,
    require_same_length,
    require_window,
    trailing_window_apply,
)
from app.market_state.types import FloatArray


def rolling_mean_return(returns: FloatArray | list[float], *, window: int) -> FloatArray:
    series = as_float_series(returns, name="returns")
    return trailing_window_apply(series, window=window, func=np.mean)


def realized_volatility(
    returns: FloatArray | list[float],
    *,
    window: int,
    annualization_factor: float = 252.0,
    ddof: int = 1,
) -> FloatArray:
    require_window(window)
    require_ddof(window=window, ddof=ddof)
    if annualization_factor <= 0.0:
        raise ValueError("annualization_factor must be positive")
    series = as_float_series(returns, name="returns")
    annualizer = math.sqrt(annualization_factor)
    return trailing_window_apply(
        series,
        window=window,
        func=lambda segment: np.std(segment, ddof=ddof) * annualizer,
    )


def ewma_volatility(
    returns: FloatArray | list[float],
    *,
    decay: float = 0.94,
    annualization_factor: float = 252.0,
) -> FloatArray:
    if decay <= 0.0 or decay >= 1.0:
        raise ValueError("decay must be greater than 0 and less than 1")
    if annualization_factor <= 0.0:
        raise ValueError("annualization_factor must be positive")
    series = as_float_series(returns, name="returns")
    result = np.full(len(series), np.nan, dtype=np.float64)
    variance: float | None = None
    annualizer = math.sqrt(annualization_factor)
    for index, value in enumerate(series):
        if not math.isfinite(float(value)):
            continue
        squared_return = float(value) ** 2
        variance = squared_return if variance is None else decay * variance + (1.0 - decay) * squared_return
        result[index] = math.sqrt(variance) * annualizer
    return result


def true_range(
    highs: FloatArray | list[float],
    lows: FloatArray | list[float],
    closes: FloatArray | list[float],
) -> FloatArray:
    high_series = as_float_series(highs, name="highs")
    low_series = as_float_series(lows, name="lows")
    close_series = as_float_series(closes, name="closes")
    require_same_length(high_series, low_series, close_series)
    require_positive_finite(high_series, name="highs")
    require_positive_finite(low_series, name="lows")
    require_positive_finite(close_series, name="closes")
    if np.any(high_series < low_series):
        raise ValueError("highs must be greater than or equal to lows")

    result = np.empty(len(high_series), dtype=np.float64)
    if len(result) == 0:
        return result
    result[0] = high_series[0] - low_series[0]
    for index in range(1, len(result)):
        previous_close = close_series[index - 1]
        result[index] = max(
            high_series[index] - low_series[index],
            abs(high_series[index] - previous_close),
            abs(low_series[index] - previous_close),
        )
    return result


def average_true_range(
    highs: FloatArray | list[float],
    lows: FloatArray | list[float],
    closes: FloatArray | list[float],
    *,
    window: int,
) -> FloatArray:
    ranges = true_range(highs, lows, closes)
    return trailing_window_apply(ranges, window=window, func=np.mean)


def drawdown(values: FloatArray | list[float]) -> FloatArray:
    series = as_float_series(values, name="values")
    require_positive_finite(series, name="values")
    peaks = np.maximum.accumulate(series)
    return (series / peaks) - 1.0


__all__ = [
    "average_true_range",
    "drawdown",
    "ewma_volatility",
    "realized_volatility",
    "rolling_mean_return",
    "true_range",
]
