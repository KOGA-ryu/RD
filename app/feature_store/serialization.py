from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_EVEN


_FEATURE_QUANT = Decimal("0.000000000001")


def canonicalize_feature_float(value: float) -> str:
    if not math.isfinite(value):
        raise ValueError("feature value must be finite")
    quantized = Decimal(str(value)).quantize(_FEATURE_QUANT, rounding=ROUND_HALF_EVEN)
    return format(quantized, "f")


__all__ = ["canonicalize_feature_float"]
