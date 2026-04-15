from __future__ import annotations

import json
import shutil
from pathlib import Path

from app.db.connection import get_connection
from app.market_data.artifacts import (
    filter_rejected_raw_row_log_entries,
    get_canonical_bar_set_manifest,
    get_canonical_bar_set_summary,
    get_import_run_manifest,
    get_import_run_summary,
    get_raw_market_data_batch_summary,
    get_raw_market_data_source_object_bytes,
    get_raw_market_data_batch_manifest,
    get_rejected_raw_row_log_manifest,
    get_rejected_raw_row_log_summary,
    list_canonical_bar_set_rows,
    list_raw_market_data_source_objects,
    list_rejected_raw_row_log_entries,
)
from app.market_data.canonical_bar_spec import CanonicalBarSpec
from app.market_data.import_runner import run_import


def test_market_data_artifacts_are_materialized_for_successful_run(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-success-001",
    )

    artifact_root = tmp_path / "market_data_artifacts"
    raw_batch_dirs = list((artifact_root / "raw_market_data_batches").iterdir())
    canonical_bar_set_dirs = list((artifact_root / "canonical_bar_sets").iterdir())
    import_run_manifest = artifact_root / "import_runs" / "test-artifacts-success-001" / "manifest.json"

    assert len(raw_batch_dirs) == 1
    assert len(canonical_bar_set_dirs) == 1
    assert (raw_batch_dirs[0] / "source_objects" / "0000_valid_daily.csv").exists()
    assert (canonical_bar_set_dirs[0] / "rows.jsonl").exists()
    assert import_run_manifest.exists()

    raw_batch_manifest = json.loads((raw_batch_dirs[0] / "manifest.json").read_text(encoding="utf-8"))
    canonical_bar_set_manifest = json.loads((canonical_bar_set_dirs[0] / "manifest.json").read_text(encoding="utf-8"))
    import_run_manifest_payload = json.loads(import_run_manifest.read_text(encoding="utf-8"))

    assert raw_batch_manifest["artifact_type"] == "raw_market_data_batch"
    assert raw_batch_manifest["raw_market_data_batch_id"].startswith("rmb_")
    assert raw_batch_manifest["source_object_count"] == 1
    assert raw_batch_manifest["row_count_hint_total"] is None
    assert raw_batch_manifest["created_at"]
    assert canonical_bar_set_manifest["artifact_type"] == "canonical_bar_set"
    assert canonical_bar_set_manifest["canonical_bar_set_id"].startswith("cbs_")
    assert canonical_bar_set_manifest["canonical_bar_spec_id"].startswith("cbspec_")
    assert canonical_bar_set_manifest["raw_market_data_batch_id"] == raw_batch_manifest["raw_market_data_batch_id"]
    assert canonical_bar_set_manifest["emitted_row_count"] == 4
    assert canonical_bar_set_manifest["source_observation_count"] == 4
    assert canonical_bar_set_manifest["rejected_row_count_by_reason"] == {}
    assert canonical_bar_set_manifest["duplicate_conflict_count"] == 0
    assert canonical_bar_set_manifest["created_at"]
    assert canonical_bar_set_manifest["code_version"] is None
    assert canonical_bar_set_manifest["environment_reference"] is None
    assert import_run_manifest_payload["status"] == "completed"
    assert import_run_manifest_payload["import_run_id"].startswith("irun_")
    assert import_run_manifest_payload["raw_market_data_batch_id"] == raw_batch_manifest["raw_market_data_batch_id"]
    assert import_run_manifest_payload["canonical_bar_spec_id"] == canonical_bar_set_manifest["canonical_bar_spec_id"]
    assert import_run_manifest_payload["canonical_bar_set_id"] == canonical_bar_set_manifest["canonical_bar_set_id"]
    assert import_run_manifest_payload["source_object_count_total"] == 1
    assert import_run_manifest_payload["source_object_count_processed"] == 1
    assert import_run_manifest_payload["rejected_row_count_total"] == 0
    assert import_run_manifest_payload["duplicate_identical_count"] == 0
    assert import_run_manifest_payload["duplicate_precedence_discard_count"] == 0
    assert import_run_manifest_payload["duplicate_conflict_count"] == 0
    assert import_run_manifest_payload["failure_class"] is None
    assert import_run_manifest_payload["failure_message"] is None
    assert import_run_manifest_payload["code_version"] is None
    assert import_run_manifest_payload["environment_reference"] is None
    assert import_run_manifest_payload["started_at"]
    assert import_run_manifest_payload["completed_at"]
    assert import_run_manifest_payload["canonical_bar_set_content_hash"] == canonical_bar_set_manifest["content_hash"]
    assert import_run_manifest_payload["raw_market_data_batch_content_hash"] == raw_batch_manifest["content_hash"]

    with get_connection(str(db_path)) as conn:
        run_row = conn.execute(
            """
            SELECT
                status,
                stage_failed,
                failure_reason,
                files_discovered,
                rows_parsed,
                rows_valid,
                rows_invalid,
                rows_inserted,
                rows_duplicates_skipped
            FROM import_runs
            WHERE import_batch_id = ?
            """,
            ("test-artifacts-success-001",),
        ).fetchone()

    assert import_run_manifest_payload["status"] == run_row["status"]
    assert import_run_manifest_payload["stage_failed"] == run_row["stage_failed"]
    assert import_run_manifest_payload["failure_reason"] == run_row["failure_reason"]
    assert import_run_manifest_payload["source_object_count_total"] == run_row["files_discovered"]
    assert import_run_manifest_payload["rows_parsed"] == run_row["rows_parsed"]
    assert import_run_manifest_payload["rows_valid"] == run_row["rows_valid"]
    assert import_run_manifest_payload["rows_invalid"] == run_row["rows_invalid"]
    assert import_run_manifest_payload["rows_inserted"] == run_row["rows_inserted"]
    assert import_run_manifest_payload["rows_duplicates_skipped"] == run_row["rows_duplicates_skipped"]


def test_market_data_artifact_hashes_are_stable_across_equivalent_reruns(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-rerun-001",
    )
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-rerun-002",
    )

    artifact_root = tmp_path / "market_data_artifacts"
    raw_batch_dirs = sorted(path.name for path in (artifact_root / "raw_market_data_batches").iterdir())
    canonical_bar_set_dirs = sorted(path.name for path in (artifact_root / "canonical_bar_sets").iterdir())
    second_run_manifest = json.loads(
        (artifact_root / "import_runs" / "test-artifacts-rerun-002" / "manifest.json").read_text(encoding="utf-8")
    )

    assert len(raw_batch_dirs) == 1
    assert len(canonical_bar_set_dirs) == 1
    assert second_run_manifest["raw_market_data_batch_content_hash"] == raw_batch_dirs[0]
    assert second_run_manifest["canonical_bar_set_content_hash"] == canonical_bar_set_dirs[0]


def test_market_data_artifact_hashes_are_stable_across_equivalent_local_paths(tmp_path: Path) -> None:
    first_input_dir = tmp_path / "first_input"
    second_input_dir = tmp_path / "second_input"
    first_input_dir.mkdir()
    second_input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, first_input_dir / "valid_first.csv")
    shutil.copy(fixture_path, second_input_dir / "valid_second.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(first_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-path-stable-001",
    )
    run_import(
        input_dir=str(second_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-path-stable-002",
    )

    first_manifest = get_import_run_manifest(str(db_path), "test-artifacts-path-stable-001")
    second_manifest = get_import_run_manifest(str(db_path), "test-artifacts-path-stable-002")

    assert first_manifest["raw_market_data_batch_id"] == second_manifest["raw_market_data_batch_id"]
    assert first_manifest["raw_market_data_batch_content_hash"] == second_manifest["raw_market_data_batch_content_hash"]
    assert first_manifest["canonical_bar_set_id"] == second_manifest["canonical_bar_set_id"]
    assert first_manifest["canonical_bar_set_content_hash"] == second_manifest["canonical_bar_set_content_hash"]


def test_rejected_raw_row_log_artifact_is_materialized_for_invalid_rows(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-invalid-001",
    )

    artifact_root = tmp_path / "market_data_artifacts"
    rejected_log_dir = artifact_root / "rejected_raw_row_logs" / "test-artifacts-invalid-001"
    rejected_log_manifest = json.loads((rejected_log_dir / "manifest.json").read_text(encoding="utf-8"))
    entries = [
        json.loads(line)
        for line in (rejected_log_dir / "entries.jsonl").read_text(encoding="utf-8").splitlines()
        if line
    ]

    assert rejected_log_manifest["artifact_type"] == "rejected_raw_row_log"
    assert rejected_log_manifest["rejected_raw_row_log_id"].startswith("rrl_")
    assert rejected_log_manifest["import_run_id"].startswith("irun_")
    assert rejected_log_manifest["raw_market_data_batch_id"].startswith("rmb_")
    assert rejected_log_manifest["canonical_bar_spec_id"].startswith("cbspec_")
    assert rejected_log_manifest["canonical_bar_spec"] == CanonicalBarSpec(
        source="massive_csv",
        timeframe="1d",
    ).payload
    assert rejected_log_manifest["canonical_bar_spec_version"] == "v1"
    assert rejected_log_manifest["entry_count_total"] == 1
    assert rejected_log_manifest["audit_completeness_status"] == "complete"
    assert rejected_log_manifest["entry_count_by_rejection_stage"] == {"validate": 1}
    assert rejected_log_manifest["source_object_count_with_rejections"] == 1
    assert rejected_log_manifest["created_at"]
    assert rejected_log_manifest["code_version"] is None
    assert entries[0]["source_object_index"] == 0
    assert entries[0]["source_record_index"] == 0
    assert entries[0]["rejection_stage"] == "validate"
    assert entries[0]["rejection_reason_primary"] == "high must be >= low"


def test_market_data_artifact_retrieval_helpers_return_manifests_and_entries(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-helpers-001",
    )

    import_run_manifest = get_import_run_manifest(str(db_path), "test-artifacts-helpers-001")
    raw_batch_manifest = get_raw_market_data_batch_manifest(
        str(db_path),
        import_run_manifest["raw_market_data_batch_content_hash"],
    )
    rejected_log_manifest = get_rejected_raw_row_log_manifest(str(db_path), "test-artifacts-helpers-001")
    rejected_entries = list_rejected_raw_row_log_entries(str(db_path), "test-artifacts-helpers-001")

    assert import_run_manifest["artifact_type"] == "import_run"
    assert import_run_manifest["import_run_id"].startswith("irun_")
    assert raw_batch_manifest["artifact_type"] == "raw_market_data_batch"
    assert raw_batch_manifest["raw_market_data_batch_id"].startswith("rmb_")
    assert rejected_log_manifest["artifact_type"] == "rejected_raw_row_log"
    assert rejected_log_manifest["rejected_raw_row_log_id"].startswith("rrl_")
    assert len(rejected_entries) == 1
    assert rejected_entries[0].rejection_reason_primary == "high must be >= low"


def test_canonical_bar_set_manifest_helper_reads_completed_artifact(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-canonical-helper-001",
    )

    import_run_manifest = get_import_run_manifest(str(db_path), "test-artifacts-canonical-helper-001")
    canonical_bar_set_manifest = get_canonical_bar_set_manifest(
        str(db_path),
        import_run_manifest["canonical_bar_set_content_hash"],
    )

    assert canonical_bar_set_manifest["artifact_type"] == "canonical_bar_set"
    assert canonical_bar_set_manifest["emitted_row_count"] == 4


def test_raw_market_data_source_object_helpers_preserve_payload_and_order(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    first_fixture = Path("tests/fixtures/valid_daily.csv")
    second_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(first_fixture, input_dir / "a_valid_daily.csv")
    shutil.copy(second_fixture, input_dir / "b_invalid_ohlc.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-source-helpers-001",
    )

    import_run_manifest = get_import_run_manifest(str(db_path), "test-artifacts-source-helpers-001")
    source_objects = list_raw_market_data_source_objects(
        str(db_path),
        import_run_manifest["raw_market_data_batch_content_hash"],
    )

    assert [source_object.source_object_name for source_object in source_objects] == [
        "a_valid_daily.csv",
        "b_invalid_ohlc.csv",
    ]

    first_payload = get_raw_market_data_source_object_bytes(
        str(db_path),
        import_run_manifest["raw_market_data_batch_content_hash"],
        0,
    )
    second_payload = get_raw_market_data_source_object_bytes(
        str(db_path),
        import_run_manifest["raw_market_data_batch_content_hash"],
        1,
    )

    assert first_payload == (input_dir / "a_valid_daily.csv").read_bytes()
    assert second_payload == (input_dir / "b_invalid_ohlc.csv").read_bytes()


def test_canonical_bar_set_row_helper_reads_persisted_rows(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-row-helper-001",
    )

    import_run_manifest = get_import_run_manifest(str(db_path), "test-artifacts-row-helper-001")
    rows = list_canonical_bar_set_rows(
        str(db_path),
        import_run_manifest["canonical_bar_set_content_hash"],
    )

    assert len(rows) == 4
    assert rows[0] == {
        "ticker": "VALID",
        "timeframe": "1d",
        "ts": "2024-01-02T00:00:00Z",
        "open": 187.15,
        "high": 188.44,
        "low": 183.89,
        "close": 185.64,
        "volume": 82488700,
        "source": "massive_csv",
    }


def test_rejected_raw_row_log_filter_helpers_support_source_stage_and_reason_filters(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    invalid_file = input_dir / "invalid_many.csv"
    invalid_file.write_text(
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
        import_batch_id="test-artifacts-filter-helpers-001",
    )

    all_entries = list_rejected_raw_row_log_entries(str(db_path), "test-artifacts-filter-helpers-001")
    by_source_object = filter_rejected_raw_row_log_entries(
        str(db_path),
        "test-artifacts-filter-helpers-001",
        source_object_index=0,
    )
    by_stage = filter_rejected_raw_row_log_entries(
        str(db_path),
        "test-artifacts-filter-helpers-001",
        rejection_stage="validate",
    )
    by_reason = filter_rejected_raw_row_log_entries(
        str(db_path),
        "test-artifacts-filter-helpers-001",
        rejection_reason_primary="high must be >= low",
    )

    assert len(all_entries) == 2
    assert by_source_object == all_entries
    assert by_stage == all_entries
    assert by_reason == all_entries


def test_market_data_artifact_summary_helpers_return_typed_views(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-typed-summary-001",
    )

    import_run_summary = get_import_run_summary(str(db_path), "test-artifacts-typed-summary-001")
    raw_batch_summary = get_raw_market_data_batch_summary(
        str(db_path),
        get_import_run_manifest(str(db_path), "test-artifacts-typed-summary-001")["raw_market_data_batch_content_hash"],
    )
    rejected_log_summary = get_rejected_raw_row_log_summary(str(db_path), "test-artifacts-typed-summary-001")

    assert import_run_summary.import_batch_id == "test-artifacts-typed-summary-001"
    assert import_run_summary.import_run_id.startswith("irun_")
    assert import_run_summary.raw_market_data_batch_id.startswith("rmb_")
    assert import_run_summary.canonical_bar_spec_id.startswith("cbspec_")
    assert import_run_summary.canonical_bar_spec.canonical_bar_spec_id == import_run_summary.canonical_bar_spec_id
    assert import_run_summary.canonical_bar_spec.timeframe == "1d"
    assert import_run_summary.canonical_bar_spec.source == "massive_csv"
    assert import_run_summary.status == "completed"
    assert raw_batch_summary.raw_market_data_batch_id.startswith("rmb_")
    assert raw_batch_summary.source_object_count == 1
    assert raw_batch_summary.byte_count_total > 0
    assert rejected_log_summary.rejected_raw_row_log_id.startswith("rrl_")
    assert rejected_log_summary.import_run_id == import_run_summary.import_run_id
    assert rejected_log_summary.raw_market_data_batch_id == import_run_summary.raw_market_data_batch_id
    assert rejected_log_summary.canonical_bar_spec_id == import_run_summary.canonical_bar_spec_id
    assert rejected_log_summary.canonical_bar_spec == import_run_summary.canonical_bar_spec
    assert rejected_log_summary.entry_count_total == 1
    assert rejected_log_summary.source_object_count_with_rejections == 1
    assert rejected_log_summary.audit_completeness_status == "complete"


def test_canonical_bar_set_summary_helper_returns_typed_view(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifacts-canonical-summary-001",
    )

    import_run_summary = get_import_run_summary(str(db_path), "test-artifacts-canonical-summary-001")
    canonical_bar_set_summary = get_canonical_bar_set_summary(
        str(db_path),
        import_run_summary.canonical_bar_set_content_hash,
    )

    assert canonical_bar_set_summary.emitted_row_count == 4
    assert canonical_bar_set_summary.canonical_bar_set_id.startswith("cbs_")
    assert canonical_bar_set_summary.raw_market_data_batch_id.startswith("rmb_")
    assert canonical_bar_set_summary.canonical_bar_spec_id.startswith("cbspec_")
    assert canonical_bar_set_summary.canonical_bar_spec == import_run_summary.canonical_bar_spec
    assert canonical_bar_set_summary.source_observation_count == 4
    assert canonical_bar_set_summary.duplicate_conflict_count == 0
    assert canonical_bar_set_summary.ts_timezone == "UTC"
    assert canonical_bar_set_summary.ts_convention == "bar_end"
    assert canonical_bar_set_summary.price_basis == "raw"
