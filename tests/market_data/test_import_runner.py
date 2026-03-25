from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.db.connection import get_connection
from app.market_data import import_runner
from app.market_data.lineage_registry import get_registry_entry, list_materialization_records
from app.market_data.ids import build_import_run_id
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


def test_failed_run_finalize_preserves_produced_downstream_artifact_truth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(valid_fixture, input_dir / "a_valid_daily.csv")
    shutil.copy(invalid_fixture, input_dir / "b_invalid_ohlc.csv")

    db_path = tmp_path / "market_data.sqlite3"
    original_finish_import_run = import_runner._finish_import_run
    completed_finalize_calls = 0

    def fail_after_completed_finalize(**kwargs: object) -> None:
        nonlocal completed_finalize_calls
        original_finish_import_run(**kwargs)
        if kwargs["status"] == "completed":
            completed_finalize_calls += 1
            if completed_finalize_calls == 1:
                raise RuntimeError("forced run-finalize failure after downstream artifact production")

    monkeypatch.setattr(import_runner, "_finish_import_run", fail_after_completed_finalize)

    with pytest.raises(RuntimeError, match="forced run-finalize failure after downstream artifact production"):
        run_import(
            input_dir=str(input_dir),
            db_path=str(db_path),
            schema_path="app/db/schema.sql",
            import_batch_id="test-market-data-run-finalize-failed-001",
        )

    with get_connection(str(db_path)) as conn:
        run_row = conn.execute(
            """
            SELECT status, failure_reason, stage_failed, rows_parsed, rows_valid, rows_invalid
            FROM import_runs
            WHERE import_batch_id = ?
            """,
            ("test-market-data-run-finalize-failed-001",),
        ).fetchone()

        assert dict(run_row) == {
            "status": "failed",
            "failure_reason": "forced run-finalize failure after downstream artifact production",
            "stage_failed": "run_finalize",
            "rows_parsed": 5,
            "rows_valid": 4,
            "rows_invalid": 1,
        }

        import_run_entry = get_registry_entry(
            conn,
            build_import_run_id("test-market-data-run-finalize-failed-001"),
        )
        assert import_run_entry is not None
        assert import_run_entry["lifecycle_state"] == "failed"
        assert import_run_entry["summary"]["canonical_bar_set_id"] is not None
        assert import_run_entry["summary"]["rejected_raw_row_log_id"] is not None

        canonical_materializations = list_materialization_records(
            conn,
            import_run_entry["summary"]["canonical_bar_set_id"],
        )
        rejected_materializations = list_materialization_records(
            conn,
            import_run_entry["summary"]["rejected_raw_row_log_id"],
        )
        assert len(canonical_materializations) == 1
        assert len(rejected_materializations) == 1
