from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.market_data.import_runner import run_import
from app.market_data.retrieval.price_bars import get_price_bar, get_price_bars
from app.models.price_bar import PriceBar


def test_get_price_bars_returns_ordered_filtered_pricebars_and_is_deterministic(tmp_path: Path) -> None:
    db_path = _build_populated_db(tmp_path)

    first_rows = get_price_bars(
        db_path=str(db_path),
        ticker="valid",
        timeframe="1d",
        start_ts="2024-01-03T00:00:00Z",
        end_ts="2024-01-05T00:00:00Z",
    )
    second_rows = get_price_bars(
        db_path=str(db_path),
        ticker="VALID",
        timeframe="1d",
        start_ts="2024-01-03T00:00:00Z",
        end_ts="2024-01-05T00:00:00Z",
    )

    assert all(isinstance(row, PriceBar) for row in first_rows)
    assert [row.ts for row in first_rows] == [
        "2024-01-03T00:00:00Z",
        "2024-01-04T00:00:00Z",
        "2024-01-05T00:00:00Z",
    ]
    assert first_rows == second_rows

    limited_rows = get_price_bars(
        db_path=str(db_path),
        ticker="VALID",
        timeframe="1d",
        start_ts=None,
        end_ts=None,
        limit=2,
    )
    assert [row.ts for row in limited_rows] == [
        "2024-01-02T00:00:00Z",
        "2024-01-03T00:00:00Z",
    ]


def test_get_price_bars_multi_ticker_reads_use_stable_ts_then_ticker_order(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()

    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / "bbb_daily.csv")
    shutil.copy(fixture_path, input_dir / "aaa_daily.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-retrieval-multi-ticker-001",
    )

    rows = get_price_bars(
        db_path=str(db_path),
        ticker=None,
        timeframe="1d",
        start_ts="2024-01-02T00:00:00Z",
        end_ts="2024-01-03T00:00:00Z",
    )

    assert [(row.ts, row.ticker) for row in rows] == [
        ("2024-01-02T00:00:00Z", "AAA"),
        ("2024-01-02T00:00:00Z", "BBB"),
        ("2024-01-03T00:00:00Z", "AAA"),
        ("2024-01-03T00:00:00Z", "BBB"),
    ]


def test_get_price_bar_returns_one_row_or_none(tmp_path: Path) -> None:
    db_path = _build_populated_db(tmp_path)

    existing = get_price_bar(
        db_path=str(db_path),
        ticker="valid",
        timeframe="1d",
        ts="2024-01-04T00:00:00Z",
    )
    missing = get_price_bar(
        db_path=str(db_path),
        ticker="VALID",
        timeframe="1d",
        ts="2024-02-01T00:00:00Z",
    )

    assert isinstance(existing, PriceBar)
    assert existing.ticker == "VALID"
    assert existing.ts == "2024-01-04T00:00:00Z"
    assert missing is None


def test_get_price_bars_raises_for_invalid_timeframe_and_missing_database(tmp_path: Path) -> None:
    db_path = _build_populated_db(tmp_path)

    with pytest.raises(ValueError, match="timeframe is required"):
        get_price_bars(
            db_path=str(db_path),
            ticker="VALID",
            timeframe="",
            start_ts=None,
            end_ts=None,
        )

    with pytest.raises(ValueError, match="ticker must be a non-empty string when provided"):
        get_price_bars(
            db_path=str(db_path),
            ticker="   ",
            timeframe="1d",
            start_ts=None,
            end_ts=None,
        )

    with pytest.raises(ValueError, match="limit must be > 0"):
        get_price_bars(
            db_path=str(db_path),
            ticker="VALID",
            timeframe="1d",
            start_ts=None,
            end_ts=None,
            limit=0,
        )

    missing_db_path = tmp_path / "missing" / "stock_data.sqlite3"
    with pytest.raises(Exception):
        get_price_bars(
            db_path=str(missing_db_path),
            ticker="VALID",
            timeframe="1d",
            start_ts=None,
            end_ts=None,
        )


def _build_populated_db(tmp_path: Path) -> Path:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-retrieval-import-001",
    )
    return db_path
