from __future__ import annotations

import math

import numpy as np

from app.market_state._common import (
    as_float_series,
    require_ddof,
    require_same_length,
    require_window,
)
from app.market_state.types import FloatArray


def rolling_covariance(
    x_returns: FloatArray | list[float],
    y_returns: FloatArray | list[float],
    *,
    window: int,
    ddof: int = 1,
) -> FloatArray:
    require_window(window)
    require_ddof(window=window, ddof=ddof)
    x_series = as_float_series(x_returns, name="x_returns")
    y_series = as_float_series(y_returns, name="y_returns")
    require_same_length(x_series, y_series)
    result = np.full(len(x_series), np.nan, dtype=np.float64)
    for index in range(window - 1, len(x_series)):
        x_segment = x_series[index - window + 1 : index + 1]
        y_segment = y_series[index - window + 1 : index + 1]
        if np.any(~np.isfinite(x_segment)) or np.any(~np.isfinite(y_segment)):
            continue
        result[index] = float(np.cov(x_segment, y_segment, ddof=ddof)[0, 1])
    return result


def rolling_correlation(
    x_returns: FloatArray | list[float],
    y_returns: FloatArray | list[float],
    *,
    window: int,
    ddof: int = 1,
) -> FloatArray:
    covariance = rolling_covariance(x_returns, y_returns, window=window, ddof=ddof)
    x_series = as_float_series(x_returns, name="x_returns")
    y_series = as_float_series(y_returns, name="y_returns")
    result = np.full(len(x_series), np.nan, dtype=np.float64)
    for index in range(window - 1, len(x_series)):
        x_segment = x_series[index - window + 1 : index + 1]
        y_segment = y_series[index - window + 1 : index + 1]
        if np.any(~np.isfinite(x_segment)) or np.any(~np.isfinite(y_segment)):
            continue
        x_std = float(np.std(x_segment, ddof=ddof))
        y_std = float(np.std(y_segment, ddof=ddof))
        denominator = x_std * y_std
        if denominator == 0.0 or not math.isfinite(denominator):
            continue
        result[index] = covariance[index] / denominator
    return result


def beta(
    asset_returns: FloatArray | list[float],
    benchmark_returns: FloatArray | list[float],
    *,
    window: int,
    ddof: int = 1,
) -> FloatArray:
    covariance = rolling_covariance(asset_returns, benchmark_returns, window=window, ddof=ddof)
    benchmark_series = as_float_series(benchmark_returns, name="benchmark_returns")
    result = np.full(len(benchmark_series), np.nan, dtype=np.float64)
    for index in range(window - 1, len(benchmark_series)):
        benchmark_segment = benchmark_series[index - window + 1 : index + 1]
        if np.any(~np.isfinite(benchmark_segment)):
            continue
        variance = float(np.var(benchmark_segment, ddof=ddof))
        if variance == 0.0 or not math.isfinite(variance):
            continue
        result[index] = covariance[index] / variance
    return result


__all__ = ["beta", "rolling_correlation", "rolling_covariance"]
