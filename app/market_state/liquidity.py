from __future__ import annotations

import numpy as np

from app.market_state._common import (
    as_float_series,
    require_nonnegative_finite,
    require_positive_finite,
    require_same_length,
    trailing_window_apply,
)
from app.market_state.types import FloatArray


def vwap(prices: FloatArray | list[float], volumes: FloatArray | list[float]) -> float:
    price_series = as_float_series(prices, name="prices")
    volume_series = as_float_series(volumes, name="volumes")
    require_same_length(price_series, volume_series)
    require_positive_finite(price_series, name="prices")
    require_nonnegative_finite(volume_series, name="volumes")
    total_volume = float(np.sum(volume_series))
    if total_volume <= 0.0:
        raise ValueError("total volume must be positive")
    return float(np.sum(price_series * volume_series) / total_volume)


def average_daily_volume(volumes: FloatArray | list[float], *, window: int) -> FloatArray:
    volume_series = as_float_series(volumes, name="volumes")
    require_nonnegative_finite(volume_series, name="volumes")
    return trailing_window_apply(volume_series, window=window, func=np.mean)


def average_daily_dollar_volume(
    prices: FloatArray | list[float],
    volumes: FloatArray | list[float],
    *,
    window: int,
) -> FloatArray:
    price_series = as_float_series(prices, name="prices")
    volume_series = as_float_series(volumes, name="volumes")
    require_same_length(price_series, volume_series)
    require_positive_finite(price_series, name="prices")
    require_nonnegative_finite(volume_series, name="volumes")
    return trailing_window_apply(price_series * volume_series, window=window, func=np.mean)


def share_turnover(
    volumes: FloatArray | list[float],
    shares_outstanding: FloatArray | list[float],
) -> FloatArray:
    volume_series = as_float_series(volumes, name="volumes")
    share_series = as_float_series(shares_outstanding, name="shares_outstanding")
    require_same_length(volume_series, share_series)
    require_nonnegative_finite(volume_series, name="volumes")
    require_positive_finite(share_series, name="shares_outstanding")
    return volume_series / share_series


__all__ = [
    "average_daily_dollar_volume",
    "average_daily_volume",
    "share_turnover",
    "vwap",
]
