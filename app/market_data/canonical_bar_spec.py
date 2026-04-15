from __future__ import annotations

from dataclasses import dataclass

from app.market_data.ids import build_canonical_bar_spec_id, sha256_json


@dataclass(frozen=True)
class CanonicalBarSpec:
    timeframe: str
    source: str
    canonical_price_basis: str = "raw"
    adjustment_input_field: str = "none"
    adjustment_source_semantics: str = "none_raw"
    volume_adjustment_rule: str = "none"
    version: str = "v1"

    @property
    def canonical_bar_spec_id(self) -> str:
        return build_canonical_bar_spec_id(self.payload)

    @property
    def content_hash(self) -> str:
        return sha256_json(self.payload)

    @property
    def payload(self) -> dict[str, str]:
        return {
            "source": self.source,
            "timeframe": self.timeframe,
            "canonical_price_basis": self.canonical_price_basis,
            "adjustment_input_field": self.adjustment_input_field,
            "adjustment_source_semantics": self.adjustment_source_semantics,
            "volume_adjustment_rule": self.volume_adjustment_rule,
        }


def canonical_bar_spec_from_payload(payload: dict[str, str], *, version: str = "v1") -> CanonicalBarSpec:
    return CanonicalBarSpec(
        timeframe=payload["timeframe"],
        source=payload["source"],
        canonical_price_basis=payload.get("canonical_price_basis", "raw"),
        adjustment_input_field=payload.get("adjustment_input_field", "none"),
        adjustment_source_semantics=payload.get("adjustment_source_semantics", "none_raw"),
        volume_adjustment_rule=payload.get("volume_adjustment_rule", "none"),
        version=version,
    )


__all__ = [
    "CanonicalBarSpec",
    "canonical_bar_spec_from_payload",
]
