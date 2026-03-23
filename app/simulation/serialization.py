from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN


_QUANTIZE_UNIT = Decimal("0.000000000001")


def canonicalize_simulation_float(value: float) -> str:
    decimal_value = Decimal(str(float(value))).quantize(_QUANTIZE_UNIT, rounding=ROUND_HALF_EVEN)
    return format(decimal_value, "f")


__all__ = ["canonicalize_simulation_float"]
