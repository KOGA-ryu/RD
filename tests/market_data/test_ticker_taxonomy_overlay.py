from __future__ import annotations

import csv
from pathlib import Path

from app.market_data.ticker_taxonomy_overlay import (
    load_ticker_taxonomy_overlay,
    normalize_company_name_for_compare,
    normalize_ticker_taxonomy_cik,
    normalize_ticker_taxonomy_exchange,
    validate_ticker_taxonomy_overlay,
)


def test_validate_ticker_taxonomy_overlay_accepts_valid_overlay(tmp_path: Path) -> None:
    overlay_path = _write_overlay(
        tmp_path / "taxonomy.csv",
        [
            _row(
                ticker="AAPL",
                exchange="NASDAQ Global Select",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
            ),
            _row(
                ticker="ABEV",
                exchange="XNYS",
                instrument_class="adr",
                company_name="Ambev S.A. ADR",
                cik="",
            ),
        ],
    )

    payload = validate_ticker_taxonomy_overlay(overlay_path=str(overlay_path))

    assert payload["valid"] is True
    assert payload["summary"]["row_count"] == 2
    loaded = load_ticker_taxonomy_overlay(overlay_path=str(overlay_path))
    assert ("AAPL", "NASDAQ") in loaded["rows_by_listing"]
    assert ("ABEV", "NYSE") in loaded["rows_by_listing"]
    assert loaded["rows_by_listing"][("AAPL", "NASDAQ")]["cik"] == "0000320193"


def test_validate_ticker_taxonomy_overlay_rejects_duplicate_listing_key(tmp_path: Path) -> None:
    overlay_path = _write_overlay(
        tmp_path / "taxonomy.csv",
        [
            _row(
                ticker="AAPL",
                exchange="NASDAQ",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
            ),
            _row(
                ticker="AAPL",
                exchange="XNAS",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
            ),
        ],
    )

    payload = validate_ticker_taxonomy_overlay(overlay_path=str(overlay_path))

    assert payload["valid"] is False
    assert any("duplicate taxonomy overlay listing key" in issue for issue in payload["issues"])


def test_validate_ticker_taxonomy_overlay_rejects_invalid_formats(tmp_path: Path) -> None:
    overlay_path = _write_overlay(
        tmp_path / "taxonomy.csv",
        [
            {
                "norm_ticker": "AAAU",
                "norm_exchange": "NYSE ARCA",
                "instrument_class": "etf",
                "company_name": "Gold ETF",
                "cik": "",
                "sector": "Financials",
                "industry": "Funds",
                "subindustry": "",
                "taxonomy_source": "Bad-Source",
                "taxonomy_version": "version with spaces",
                "taxonomy_confidence": "certain",
                "default_research_universe_candidate": "maybe",
                "taxonomy_reviewed_by": "pytest",
                "taxonomy_reviewed_at": "2026/04/19",
                "taxonomy_notes": "",
            }
        ],
    )

    payload = validate_ticker_taxonomy_overlay(overlay_path=str(overlay_path))

    assert payload["valid"] is False
    assert any("instrument_class must be common_stock or adr" in issue for issue in payload["issues"])
    assert any("taxonomy_source must be lowercase snake_case" in issue for issue in payload["issues"])
    assert any("taxonomy_version format is invalid" in issue for issue in payload["issues"])
    assert any("taxonomy_confidence is invalid" in issue for issue in payload["issues"])
    assert any("default_research_universe_candidate must be blank, true, or false" in issue for issue in payload["issues"])
    assert any("taxonomy_reviewed_at must be YYYY-MM-DDTHH:MM:SSZ" in issue for issue in payload["issues"])


def test_taxonomy_overlay_normalization_helpers_are_exact() -> None:
    assert normalize_ticker_taxonomy_exchange(" Nasdaq Global Market ") == "NASDAQ"
    assert normalize_ticker_taxonomy_exchange("arcx") == "NYSE ARCA"
    assert normalize_ticker_taxonomy_exchange(" TSX ") == "TSX"
    assert normalize_ticker_taxonomy_cik("320193") == "0000320193"
    assert normalize_ticker_taxonomy_cik("0000320193") == "0000320193"
    assert normalize_ticker_taxonomy_cik("") == ""
    assert normalize_company_name_for_compare("Airbnb, Inc.") == "AIRBNB"
    assert normalize_company_name_for_compare("Ambev S.A. ADR") == "AMBEV SA ADR"
    assert normalize_company_name_for_compare("Apple Incorporated") == "APPLE"


def _write_overlay(path: Path, rows: list[dict[str, str]]) -> Path:
    fieldnames = [
        "norm_ticker",
        "norm_exchange",
        "instrument_class",
        "company_name",
        "cik",
        "sector",
        "industry",
        "subindustry",
        "taxonomy_source",
        "taxonomy_version",
        "taxonomy_confidence",
        "default_research_universe_candidate",
        "taxonomy_reviewed_by",
        "taxonomy_reviewed_at",
        "taxonomy_notes",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _row(*, ticker: str, exchange: str, instrument_class: str, company_name: str, cik: str) -> dict[str, str]:
    return {
        "norm_ticker": ticker,
        "norm_exchange": exchange,
        "instrument_class": instrument_class,
        "company_name": company_name,
        "cik": cik,
        "sector": "Information Technology" if instrument_class == "common_stock" else "Consumer Staples",
        "industry": "Technology Hardware" if instrument_class == "common_stock" else "Beverages",
        "subindustry": "Consumer Electronics" if instrument_class == "common_stock" else "Brewers",
        "taxonomy_source": "curated_current_market_taxonomy",
        "taxonomy_version": "current_v1",
        "taxonomy_confidence": "high",
        "default_research_universe_candidate": "true" if instrument_class == "common_stock" else "",
        "taxonomy_reviewed_by": "pytest",
        "taxonomy_reviewed_at": "2026-04-19T00:00:00Z",
        "taxonomy_notes": "",
    }
