from __future__ import annotations

import pytest

from app.market_data.ingest.parse import parse_csv_file
from experiments.parse.variants.csv_dict_reader import build as build_csv_dict_reader
from experiments.parse.variants.manual_split import build as build_manual_split


def test_parse_backends_match_trusted_path_on_fixture_file() -> None:
    expected_rows = parse_csv_file("tests/fixtures/valid_daily.csv")
    parsers = [build_csv_dict_reader(), build_manual_split()]

    for parser in parsers:
        assert parser.parse_file("tests/fixtures/valid_daily.csv") == expected_rows


def test_parse_backends_match_on_raw_bytes_input() -> None:
    raw_bytes = (
        b"date,open,high,low,close,volume\n"
        b"2024-01-02,187.15,188.44,183.89,185.64,82488700\n"
        b"2024-01-03,184.22,185.88,183.43,184.25,58414500\n"
    )
    expected_rows = [
        {
            "date": "2024-01-02",
            "open": "187.15",
            "high": "188.44",
            "low": "183.89",
            "close": "185.64",
            "volume": "82488700",
        },
        {
            "date": "2024-01-03",
            "open": "184.22",
            "high": "185.88",
            "low": "183.43",
            "close": "184.25",
            "volume": "58414500",
        },
    ]

    assert build_csv_dict_reader().parse_bytes(raw_bytes) == expected_rows
    assert build_manual_split().parse_bytes(raw_bytes) == expected_rows


def test_manual_split_parser_rejects_shape_mismatch() -> None:
    raw_bytes = (
        b"date,open,high,low,close,volume\n"
        b"2024-01-02,187.15,188.44,183.89,185.64\n"
    )

    with pytest.raises(ValueError, match="expected 6 columns but found 5"):
        build_manual_split().parse_bytes(raw_bytes)
