from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.market_data.import_runner import run_import
from app.market_data.retrieval.rejected_rows import list_rejected_rows_for_run
from app.models.rejected_row import RejectedRow


def test_list_rejected_rows_for_run_returns_typed_rows_in_stable_order(tmp_path: Path) -> None:
    db_path = _build_invalid_run_db(tmp_path)

    rows = list_rejected_rows_for_run(str(db_path), "test-rejected-run-001")

    assert len(rows) == 1
    assert isinstance(rows[0], RejectedRow)
    assert rows[0].import_batch_id == "test-rejected-run-001"
    assert rows[0].ticker == "INVALID"
    assert rows[0].raw_row_json == '{"date": "2024-01-02", "open": "187.15", "high": "180.00", "low": "183.89", "close": "185.64", "volume": "82488700"}'
    assert rows[0].issues_json == '["high must be >= low", "open must be between low and high", "close must be between low and high"]'
    assert rows[0].created_at


def test_list_rejected_rows_for_run_uses_execution_order_columns_available_in_schema(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True)
    broken_rows = input_dir / "invalid_many.csv"
    broken_rows.write_text(
        "date,open,high,low,close,volume\n"
        "2024-01-02,10,9,11,10,100\n"
        "2024-01-03,20,19,21,20,200\n",
        encoding="utf-8",
    )

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-rejected-run-order-001",
    )

    rows = list_rejected_rows_for_run(str(db_path), "test-rejected-run-order-001")

    assert len(rows) == 2
    assert [row.id for row in rows] == sorted(row.id for row in rows)
    assert [row.created_at for row in rows] == sorted(row.created_at for row in rows)


def test_list_rejected_rows_for_run_returns_empty_list_for_clean_run_and_honors_limit(tmp_path: Path) -> None:
    clean_db_path = _build_clean_run_db(tmp_path / "clean")
    invalid_db_path = _build_invalid_run_db(tmp_path / "invalid")

    assert list_rejected_rows_for_run(str(clean_db_path), "test-rejected-clean-001") == []

    limited_rows = list_rejected_rows_for_run(
        str(invalid_db_path),
        "test-rejected-run-001",
        limit=1,
    )
    assert len(limited_rows) == 1


def test_rejected_row_retrieval_raises_for_invalid_input_and_missing_database(tmp_path: Path) -> None:
    db_path = _build_invalid_run_db(tmp_path)

    with pytest.raises(ValueError, match="import_batch_id is required"):
        list_rejected_rows_for_run(str(db_path), "")

    missing_db_path = tmp_path / "missing" / "stock_data.sqlite3"
    with pytest.raises(Exception):
        list_rejected_rows_for_run(str(missing_db_path), "test-rejected-run-001")


def _build_invalid_run_db(tmp_path: Path) -> Path:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True)
    fixture_path = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-rejected-run-001",
    )
    return db_path


def _build_clean_run_db(tmp_path: Path) -> Path:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True)
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-rejected-clean-001",
    )
    return db_path
