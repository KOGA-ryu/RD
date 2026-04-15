from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

import numpy as np
from numpy.typing import NDArray


FloatArray = NDArray[np.float64]

PriceBasis = Literal["raw", "adjusted", "not_applicable"]
SessionBasis = Literal["regular", "extended", "not_applicable"]
AnnualizationBasis = Literal["252_daily", "none", "custom"]
CalculatorUse = Literal["research_and_live", "research_only", "observability"]


@dataclass(frozen=True)
class MarketStateOutput:
    calculator_name: str
    inputs: dict[str, Any]
    parameters: dict[str, Any]
    output_value: Any
    output_timestamp: datetime | None
    window: int | None
    price_basis: PriceBasis
    session_basis: SessionBasis
    annualization_basis: AnnualizationBasis
    quality_flags: tuple[str, ...]


@dataclass(frozen=True)
class CalculatorDefinition:
    name: str
    module: str
    use: CalculatorUse
    causal: bool
    requires_price_basis: bool
    requires_session_basis: bool


def build_market_state_output(
    *,
    calculator_name: str,
    output_value: Any,
    inputs: dict[str, Any] | None = None,
    parameters: dict[str, Any] | None = None,
    output_timestamp: datetime | None = None,
    window: int | None = None,
    price_basis: PriceBasis = "not_applicable",
    session_basis: SessionBasis = "not_applicable",
    annualization_basis: AnnualizationBasis = "none",
    quality_flags: tuple[str, ...] | list[str] | None = None,
) -> MarketStateOutput:
    return MarketStateOutput(
        calculator_name=calculator_name,
        inputs={} if inputs is None else dict(inputs),
        parameters={} if parameters is None else dict(parameters),
        output_value=output_value,
        output_timestamp=output_timestamp,
        window=window,
        price_basis=price_basis,
        session_basis=session_basis,
        annualization_basis=annualization_basis,
        quality_flags=tuple(quality_flags or ()),
    )


__all__ = [
    "AnnualizationBasis",
    "CalculatorDefinition",
    "CalculatorUse",
    "FloatArray",
    "MarketStateOutput",
    "PriceBasis",
    "SessionBasis",
    "build_market_state_output",
]
