from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.market_data import import_runner
from app.market_data.import_runner import run_import


def test_market_data_import_runner_materializes_canonical_bars_and_import_run(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "market_data.sqlite3"
    summary = run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-runner-001",
    )

    assert summary == {
        "files_discovered": 1,
        "rows_parsed": 4,
        "rows_valid": 4,
        "rows_invalid": 0,
        "rows_inserted": 4,
        "rows_duplicates_skipped": 0,
    }

    with get_connection(str(db_path)) as conn:
        counts = conn.execute(
            """
            SELECT
                COUNT(*) AS bar_count,
                MAX(import_batch_id) AS import_batch_id
            FROM price_bars
            """
        ).fetchone()
        assert counts["bar_count"] == 4
        assert counts["import_batch_id"] == "test-market-data-runner-001"


def test_failed_source_object_does_not_leak_rolled_back_counts_into_failed_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()

    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(valid_fixture, input_dir / "a_valid_daily.csv")
    shutil.copy(valid_fixture, input_dir / "b_valid_daily.csv")

    db_path = tmp_path / "market_data.sqlite3"
    original_persist = import_runner.persist_rejected_records
    seen_file_paths: list[str] = []

    def fail_on_second_source_object(
        conn: object,
        invalid_records: list[dict[str, object]],
        import_batch_id: str,
        ticker: str,
        file_path: str,
    ) -> int:
        seen_file_paths.append(file_path)
        if file_path.endswith("b_valid_daily.csv"):
            raise RuntimeError("forced rejected-row-log failure")
        return original_persist(
            conn,
            invalid_records,
            import_batch_id=import_batch_id,
            ticker=ticker,
            file_path=file_path,
        )

    monkeypatch.setattr(import_runner, "persist_rejected_records", fail_on_second_source_object)

    with pytest.raises(RuntimeError, match="forced rejected-row-log failure"):
        run_import(
            input_dir=str(input_dir),
            db_path=str(db_path),
            schema_path="app/db/schema.sql",
            import_batch_id="test-market-data-failed-rollback-001",
        )

    assert seen_file_paths == [
        str(input_dir / "a_valid_daily.csv"),
        str(input_dir / "b_valid_daily.csv"),
    ]

    with get_connection(str(db_path)) as conn:
        run_row = conn.execute(
            """
            SELECT
                status,
                failure_reason,
                stage_failed,
                files_discovered,
                rows_parsed,
                rows_valid,
                rows_invalid,
                rows_inserted,
                rows_duplicates_skipped
            FROM import_runs
            WHERE import_batch_id = ?
            """,
            ("test-market-data-failed-rollback-001",),
        ).fetchone()

        assert dict(run_row) == {
            "status": "failed",
            "failure_reason": "forced rejected-row-log failure",
            "stage_failed": "materialize_rejected_raw_row_log",
            "files_discovered": 2,
            "rows_parsed": 4,
            "rows_valid": 4,
            "rows_invalid": 0,
            "rows_inserted": 4,
            "rows_duplicates_skipped": 0,
        }

        bar_rows = conn.execute(
            "SELECT ticker, timeframe, ts, import_batch_id FROM price_bars ORDER BY ts ASC"
        ).fetchall()
        assert len(bar_rows) == 4
        assert all(row["import_batch_id"] == "test-market-data-failed-rollback-001" for row in bar_rows)
