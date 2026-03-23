from __future__ import annotations

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments.parse.variants.csv_dict_reader import build as build_csv_dict_reader
from experiments.parse.variants.manual_split import build as build_manual_split


def main() -> None:
    raw_bytes = build_synthetic_csv_bytes(50_000)
    benchmark("csv_dict_reader", build_csv_dict_reader(), raw_bytes)
    benchmark("manual_split", build_manual_split(), raw_bytes)


def benchmark(name: str, parser, raw_bytes: bytes) -> None:
    start = time.perf_counter()
    rows = parser.parse_bytes(raw_bytes)
    duration = time.perf_counter() - start
    print(
        {
            "name": name,
            "rows": len(rows),
            "seconds": round(duration, 6),
        }
    )


def build_synthetic_csv_bytes(row_count: int) -> bytes:
    lines = ["date,open,high,low,close,volume"]
    for index in range(row_count):
        day = (index % 28) + 1
        month = ((index // 28) % 12) + 1
        year = 2024 + (index // (28 * 12))
        open_value = 100.0 + index
        high_value = open_value + 1.25
        low_value = open_value - 1.0
        close_value = open_value + 0.5
        volume = 1_000_000 + index
        lines.append(
            f"{year:04d}-{month:02d}-{day:02d},{open_value:.2f},{high_value:.2f},{low_value:.2f},{close_value:.2f},{volume}"
        )
    return ("\n".join(lines) + "\n").encode("utf-8")


if __name__ == "__main__":
    main()
