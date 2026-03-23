from __future__ import annotations

import sys
import time
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.models.price_bar import PriceBar
from experiments.index.variants.common import PriceBarKey, build_price_bar_key
from experiments.index.variants.dict_index import build as build_dict_index
from experiments.index.variants.linear_scan import build as build_linear_scan_index
from experiments.index.variants.sorted_bisect import build as build_sorted_bisect_index


def main() -> None:
    rows = build_synthetic_rows(20_000)
    keys = [build_price_bar_key(row) for row in rows]
    present_keys = keys[::10]
    missing_keys: list[PriceBarKey] = [
        ("MISS", "1d", f"2099-01-{(index % 28) + 1:02d}T00:00:00Z")
        for index in range(len(present_keys))
    ]
    lookup_keys = present_keys + missing_keys

    run_benchmark("linear_scan", build_linear_scan_index, rows, lookup_keys)
    run_benchmark("dict_index", build_dict_index, rows, lookup_keys)
    run_benchmark("sorted_bisect", build_sorted_bisect_index, rows, lookup_keys)


def run_benchmark(name: str, builder, rows: list[PriceBar], lookup_keys: list[PriceBarKey]) -> None:
    build_start = time.perf_counter()
    index = builder(rows)
    build_duration = time.perf_counter() - build_start

    lookup_start = time.perf_counter()
    found = 0
    for key in lookup_keys:
        if index.get(key) is not None:
            found += 1
    lookup_duration = time.perf_counter() - lookup_start

    print(
        {
            "name": name,
            "rows": len(rows),
            "lookups": len(lookup_keys),
            "found": found,
            "build_seconds": round(build_duration, 6),
            "lookup_seconds": round(lookup_duration, 6),
        }
    )


def build_synthetic_rows(count: int) -> list[PriceBar]:
    seed = PriceBar(
        ticker="AAPL",
        timeframe="1d",
        ts="2024-01-01T00:00:00Z",
        open=100.0,
        high=101.0,
        low=99.0,
        close=100.5,
        volume=1_000_000,
        source="synthetic",
        import_batch_id="bench-batch",
    )
    rows: list[PriceBar] = []
    for index in range(count):
        day = (index % 28) + 1
        month = ((index // 28) % 12) + 1
        year = 2024 + (index // (28 * 12))
        rows.append(
            replace(
                seed,
                ticker=f"T{index % 50:03d}",
                ts=f"{year:04d}-{month:02d}-{day:02d}T00:00:00Z",
                open=100.0 + index,
                high=101.0 + index,
                low=99.0 + index,
                close=100.5 + index,
                volume=1_000_000 + index,
            )
        )
    return rows


if __name__ == "__main__":
    main()
