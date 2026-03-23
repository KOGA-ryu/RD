from __future__ import annotations

import csv
from io import StringIO

from experiments.parse.variants.common import CSV_ENCODING, ParseBackend, ParsedRow, read_csv_bytes


class CsvDictReaderParser(ParseBackend):
    def parse_file(self, file_path: str) -> list[ParsedRow]:
        return self.parse_bytes(read_csv_bytes(file_path))

    def parse_bytes(self, raw_bytes: bytes) -> list[ParsedRow]:
        text = raw_bytes.decode(CSV_ENCODING)
        reader = csv.DictReader(StringIO(text, newline=""))
        return [dict(row) for row in reader]


def build() -> CsvDictReaderParser:
    return CsvDictReaderParser()
