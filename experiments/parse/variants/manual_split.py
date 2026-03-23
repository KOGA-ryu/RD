from __future__ import annotations

from experiments.parse.variants.common import CSV_ENCODING, ParseBackend, ParsedRow, read_csv_bytes


class ManualSplitParser(ParseBackend):
    def parse_file(self, file_path: str) -> list[ParsedRow]:
        return self.parse_bytes(read_csv_bytes(file_path))

    def parse_bytes(self, raw_bytes: bytes) -> list[ParsedRow]:
        text = raw_bytes.decode(CSV_ENCODING)
        stripped = text.strip()
        if not stripped:
            return []

        lines = stripped.splitlines()
        headers = lines[0].split(",")
        rows: list[ParsedRow] = []

        for line in lines[1:]:
            if not line:
                continue

            values = line.split(",")
            if len(values) != len(headers):
                raise ValueError(
                    f"expected {len(headers)} columns but found {len(values)} in line: {line}"
                )
            rows.append(dict(zip(headers, values, strict=True)))

        return rows


def build() -> ManualSplitParser:
    return ManualSplitParser()
