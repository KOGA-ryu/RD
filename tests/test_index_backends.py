from __future__ import annotations

from app.models.price_bar import PriceBar
from experiments.index.variants.common import build_price_bar_key
from experiments.index.variants.dict_index import build as build_dict_index
from experiments.index.variants.linear_scan import build as build_linear_scan_index
from experiments.index.variants.sorted_bisect import build as build_sorted_bisect_index


def test_index_backends_agree_on_present_and_missing_keys() -> None:
    rows = [
        PriceBar(
            ticker="AAPL",
            timeframe="1d",
            ts="2024-01-02T00:00:00Z",
            open=100.0,
            high=101.0,
            low=99.0,
            close=100.5,
            volume=1_000,
            source="fixture",
            import_batch_id="batch-001",
        ),
        PriceBar(
            ticker="AAPL",
            timeframe="1d",
            ts="2024-01-03T00:00:00Z",
            open=101.0,
            high=102.0,
            low=100.0,
            close=101.5,
            volume=1_100,
            source="fixture",
            import_batch_id="batch-001",
        ),
    ]

    indexes = [
        build_linear_scan_index(rows),
        build_dict_index(rows),
        build_sorted_bisect_index(rows),
    ]

    present_key = build_price_bar_key(rows[1])
    missing_key = ("AAPL", "1d", "2024-02-01T00:00:00Z")

    for index in indexes:
        found = index.get(present_key)
        missing = index.get(missing_key)

        assert found == rows[1]
        assert missing is None
        assert index.contains(present_key) is True
        assert index.contains(missing_key) is False
