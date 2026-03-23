from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN


_QUANTIZER = Decimal("0.000000000001")


def canonicalize_prediction_float(value: float) -> str:
    decimal_value = Decimal(str(value)).quantize(_QUANTIZER, rounding=ROUND_HALF_EVEN)
    return format(decimal_value, "f")


__all__ = ["canonicalize_prediction_float"]

