from __future__ import annotations

from app.models.price_bar import PriceBar
from experiments.index.variants.common import KeyIndex, PriceBarKey, build_price_bar_key


class DictIndex(KeyIndex):
    def __init__(self, rows: list[PriceBar]) -> None:
        index: dict[PriceBarKey, PriceBar] = {}
        for row in rows:
            index[build_price_bar_key(row)] = row
        self._index = index

    def get(self, key: PriceBarKey) -> PriceBar | None:
        return self._index.get(key)

    def contains(self, key: PriceBarKey) -> bool:
        return key in self._index


def build(rows: list[PriceBar]) -> DictIndex:
    return DictIndex(rows)
