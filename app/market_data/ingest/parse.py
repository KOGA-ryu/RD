from __future__ import annotations

import csv
from pathlib import Path


def parse_csv_file(file_path: str) -> list[dict[str, str]]:
    with Path(file_path).open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        return list(reader)


__all__ = ["parse_csv_file"]
