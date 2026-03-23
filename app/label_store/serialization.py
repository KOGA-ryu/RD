from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_EVEN


_LABEL_QUANT = Decimal("0.000000000001")


def canonicalize_label_float(value: float) -> str:
    if not math.isfinite(value):
        raise ValueError("label value must be finite")
    quantized = Decimal(str(value)).quantize(_LABEL_QUANT, rounding=ROUND_HALF_EVEN)
    return format(quantized, "f")


__all__ = ["canonicalize_label_float"]
