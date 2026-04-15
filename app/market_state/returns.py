from __future__ import annotations

import numpy as np

from app.market_state._common import as_float_series, require_positive_finite, require_same_length
from app.market_state.types import FloatArray


def simple_returns(prices: FloatArray | list[float]) -> FloatArray:
    series = as_float_series(prices, name="prices")
    require_positive_finite(series, name="prices")
    result = np.full(len(series), np.nan, dtype=np.float64)
    if len(series) > 1:
        result[1:] = (series[1:] / series[:-1]) - 1.0
    return result


def log_returns(prices: FloatArray | list[float]) -> FloatArray:
    series = as_float_series(prices, name="prices")
    require_positive_finite(series, name="prices")
    result = np.full(len(series), np.nan, dtype=np.float64)
    if len(series) > 1:
        result[1:] = np.log(series[1:] / series[:-1])
    return result


def overnight_gap_returns(
    opens: FloatArray | list[float],
    previous_closes: FloatArray | list[float],
) -> FloatArray:
    open_series = as_float_series(opens, name="opens")
    close_series = as_float_series(previous_closes, name="previous_closes")
    require_same_length(open_series, close_series)
    require_positive_finite(open_series, name="opens")
    require_positive_finite(close_series, name="previous_closes")
    return (open_series / close_series) - 1.0


def intraday_returns(
    opens: FloatArray | list[float],
    closes: FloatArray | list[float],
) -> FloatArray:
    open_series = as_float_series(opens, name="opens")
    close_series = as_float_series(closes, name="closes")
    require_same_length(open_series, close_series)
    require_positive_finite(open_series, name="opens")
    require_positive_finite(close_series, name="closes")
    return (close_series / open_series) - 1.0


__all__ = [
    "intraday_returns",
    "log_returns",
    "overnight_gap_returns",
    "simple_returns",
]
