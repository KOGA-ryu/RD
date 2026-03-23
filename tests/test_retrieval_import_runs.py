from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from app.market_data.import_runner import run_import
from app.market_data.retrieval.import_runs import get_import_run, list_import_runs
from app.models.import_run import ImportRun


def test_get_import_run_returns_typed_row_or_none(tmp_path: Path) -> None:
    db_path = _build_completed_run_db(tmp_path)

    existing = get_import_run(str(db_path), "test-import-run-001")
    missing = get_import_run(str(db_path), "missing-batch")

    assert isinstance(existing, ImportRun)
    assert existing.import_batch_id == "test-import-run-001"
    assert existing.status == "completed"
    assert existing.rows_inserted == 4
    assert missing is None


def test_list_import_runs_returns_descending_started_at_and_status_filter(tmp_path: Path) -> None:
    db_path = _build_mixed_run_db(tmp_path)

    all_runs = list_import_runs(str(db_path))
    failed_runs = list_import_runs(str(db_path), status="failed")
    limited_runs = list_import_runs(str(db_path), limit=1)

    assert [run.import_batch_id for run in all_runs] == [
        "test-import-run-failed-003",
        "test-import-run-002",
        "test-import-run-001",
    ]
    assert [run.import_batch_id for run in failed_runs] == ["test-import-run-failed-003"]
    assert failed_runs[0].failure_reason is not None
    assert limited_runs[0].import_batch_id == "test-import-run-failed-003"


def test_import_run_retrieval_raises_for_invalid_input_and_missing_database(tmp_path: Path) -> None:
    db_path = _build_completed_run_db(tmp_path)

    with pytest.raises(ValueError, match="import_batch_id is required"):
        get_import_run(str(db_path), "")

    with pytest.raises(ValueError, match="status must be a non-empty string"):
        list_import_runs(str(db_path), status="")

    missing_db_path = tmp_path / "missing" / "stock_data.sqlite3"
    with pytest.raises(Exception):
        list_import_runs(str(missing_db_path))


def _build_completed_run_db(tmp_path: Path) -> Path:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-import-run-001",
    )
    return db_path


def _build_mixed_run_db(tmp_path: Path) -> Path:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-import-run-001",
    )
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-import-run-002",
    )

    broken_file = input_dir / "broken_daily.csv"
    broken_file.write_text(
        "date,open,high,low,close,volume\n"
        "2024-01-02,187.15,188.44,183.89,185.64,82488700\n",
        encoding="utf-8",
    )
    os.chmod(broken_file, 0)
    try:
        with pytest.raises(PermissionError):
            run_import(
                input_dir=str(input_dir),
                db_path=str(db_path),
                schema_path="app/db/schema.sql",
                import_batch_id="test-import-run-failed-003",
            )
    finally:
        os.chmod(broken_file, 0o644)

    return db_path
