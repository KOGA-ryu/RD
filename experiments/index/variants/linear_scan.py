from __future__ import annotations

from app.models.price_bar import PriceBar
from experiments.index.variants.common import KeyIndex, PriceBarKey, build_price_bar_key


class LinearScanIndex(KeyIndex):
    def __init__(self, rows: list[PriceBar]) -> None:
        self._rows = rows

    def get(self, key: PriceBarKey) -> PriceBar | None:
        for row in self._rows:
            if build_price_bar_key(row) == key:
                return row
        return None

    def contains(self, key: PriceBarKey) -> bool:
        return self.get(key) is not None


def build(rows: list[PriceBar]) -> LinearScanIndex:
    return LinearScanIndex(rows)
