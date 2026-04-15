from __future__ import annotations

import numpy as np

from app.market_state._common import as_float_series, require_positive_finite, require_same_length
from app.market_state.types import FloatArray


def adjusted_price(
    raw_prices: FloatArray | list[float],
    adjustment_factors: FloatArray | list[float],
) -> FloatArray:
    raw = as_float_series(raw_prices, name="raw_prices")
    factors = as_float_series(adjustment_factors, name="adjustment_factors")
    require_same_length(raw, factors)
    require_positive_finite(raw, name="raw_prices")
    require_positive_finite(factors, name="adjustment_factors")
    return raw * factors


def select_price_series(
    *,
    raw_prices: FloatArray | list[float],
    adjusted_prices: FloatArray | list[float] | None,
    price_basis: str,
) -> FloatArray:
    if price_basis == "raw":
        prices = as_float_series(raw_prices, name="raw_prices")
    elif price_basis == "adjusted":
        if adjusted_prices is None:
            raise ValueError("adjusted_prices are required when price_basis is adjusted")
        prices = as_float_series(adjusted_prices, name="adjusted_prices")
    else:
        raise ValueError("price_basis must be raw or adjusted")
    require_positive_finite(prices, name=f"{price_basis}_prices")
    return np.array(prices, dtype=np.float64, copy=True)


__all__ = ["adjusted_price", "select_price_series"]
