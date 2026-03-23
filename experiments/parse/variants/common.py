from __future__ import annotations

from pathlib import Path
from typing import Protocol, TypeAlias

ParsedRow: TypeAlias = dict[str, str]


class ParseBackend(Protocol):
    def parse_file(self, file_path: str) -> list[ParsedRow]: ...

    def parse_bytes(self, raw_bytes: bytes) -> list[ParsedRow]: ...


CSV_ENCODING = "utf-8"


def read_csv_bytes(file_path: str) -> bytes:
    return Path(file_path).read_bytes()
