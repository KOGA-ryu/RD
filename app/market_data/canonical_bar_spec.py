from __future__ import annotations

from dataclasses import dataclass

from app.market_data.ids import build_canonical_bar_spec_id, sha256_json


@dataclass(frozen=True)
class CanonicalBarSpec:
    timeframe: str
    source: str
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
        }


def canonical_bar_spec_from_payload(payload: dict[str, str], *, version: str = "v1") -> CanonicalBarSpec:
    return CanonicalBarSpec(
        timeframe=payload["timeframe"],
        source=payload["source"],
        version=version,
    )


__all__ = [
    "CanonicalBarSpec",
    "canonical_bar_spec_from_payload",
]
