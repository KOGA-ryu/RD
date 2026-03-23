from __future__ import annotations

from bisect import bisect_left

from app.models.price_bar import PriceBar
from experiments.index.variants.common import KeyIndex, PriceBarKey, build_price_bar_key


class SortedBisectIndex(KeyIndex):
    def __init__(self, rows: list[PriceBar]) -> None:
        keyed_rows = [(build_price_bar_key(row), row) for row in rows]
        keyed_rows.sort(key=lambda item: item[0])
        self._keys = [item[0] for item in keyed_rows]
        self._rows = [item[1] for item in keyed_rows]

    def get(self, key: PriceBarKey) -> PriceBar | None:
        position = bisect_left(self._keys, key)
        if position >= len(self._keys):
            return None
        if self._keys[position] != key:
            return None
        return self._rows[position]

    def contains(self, key: PriceBarKey) -> bool:
        return self.get(key) is not None


def build(rows: list[PriceBar]) -> SortedBisectIndex:
    return SortedBisectIndex(rows)
