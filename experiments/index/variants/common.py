from __future__ import annotations

from typing import Protocol, TypeAlias

from app.models.price_bar import PriceBar

PriceBarKey: TypeAlias = tuple[str, str, str]


class KeyIndex(Protocol):
    def get(self, key: PriceBarKey) -> PriceBar | None: ...

    def contains(self, key: PriceBarKey) -> bool: ...


def build_price_bar_key(bar: PriceBar) -> PriceBarKey:
    return (bar.ticker, bar.timeframe, bar.ts)
