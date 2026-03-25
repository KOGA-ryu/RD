from __future__ import annotations

import json
import shutil
from pathlib import Path

from app.market_data.artifact_retrieval import (
    filter_rejected_raw_row_log_entries,
    get_canonical_bar_set_summary,
    get_canonical_bar_set_summary_by_id,
    get_import_run_manifest,
    get_import_run_summary,
    get_market_data_run_view,
    get_raw_market_data_batch_summary,
    get_raw_market_data_batch_summary_by_id,
    list_canonical_bar_set_rows,
    list_canonical_bar_set_summaries_for_canonical_bar_spec,
    list_canonical_bar_set_summaries_for_raw_market_data_batch,
    list_market_data_run_views,
    list_market_data_run_views_for_canonical_bar_spec,
    list_market_data_run_views_for_raw_market_data_batch,
    list_raw_market_data_source_objects,
    list_rejected_raw_row_log_entries,
    verify_completed_market_data_runs,
    verify_completed_market_data_run_view,
)
from app.market_data.import_runner import run_import


def test_artifact_retrieval_module_exposes_first_pass_market_data_reads(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(valid_fixture, input_dir / "a_valid_daily.csv")
    shutil.copy(invalid_fixture, input_dir / "b_invalid_ohlc.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-artifact-retrieval-api-001",
    )

    import_run_summary = get_import_run_summary(str(db_path), "test-artifact-retrieval-api-001")
    import_run_manifest = get_import_run_manifest(str(db_path), "test-artifact-retrieval-api-001")
    raw_batch_summary = get_raw_market_data_batch_summary(
        str(db_path),
        import_run_manifest["raw_market_data_batch_content_hash"],
    )
    source_objects = list_raw_market_data_source_objects(
        str(db_path),
        import_run_manifest["raw_market_data_batch_content_hash"],
    )
    canonical_summary = get_canonical_bar_set_summary(
        str(db_path),
        import_run_summary.canonical_bar_set_content_hash,
    )
    rows = list_canonical_bar_set_rows(
        str(db_path),
        import_run_summary.canonical_bar_set_content_hash,
    )
    rejected_entries = list_rejected_raw_row_log_entries(
        str(db_path),
        "test-artifact-retrieval-api-001",
    )
    filtered_entries = filter_rejected_raw_row_log_entries(
        str(db_path),
        "test-artifact-retrieval-api-001",
        rejection_reason_primary="high must be >= low",
    )

    assert import_run_summary.status == "completed"
    assert import_run_summary.import_run_id.startswith("irun_")
    assert import_run_summary.raw_market_data_batch_id == raw_batch_summary.raw_market_data_batch_id
    assert import_run_summary.canonical_bar_spec_id == canonical_summary.canonical_bar_spec_id
    assert import_run_summary.canonical_bar_spec == canonical_summary.canonical_bar_spec
    assert import_run_summary.canonical_bar_spec.timeframe == "1d"
    assert import_run_summary.canonical_bar_spec.source == "massive_csv"
    assert raw_batch_summary.source_object_count == 2
    assert raw_batch_summary.raw_market_data_batch_id.startswith("rmb_")
    assert [source_object.source_object_name for source_object in source_objects] == [
        "a_valid_daily.csv",
        "b_invalid_ohlc.csv",
    ]
    assert canonical_summary.canonical_bar_set_id.startswith("cbs_")
    assert canonical_summary.emitted_row_count == 4
    assert len(rows) == 4
    assert len(rejected_entries) == 1
    assert filtered_entries == rejected_entries

    raw_batch_summary_by_id = get_raw_market_data_batch_summary_by_id(
        str(db_path),
        raw_batch_summary.raw_market_data_batch_id,
    )
    canonical_summary_by_id = get_canonical_bar_set_summary_by_id(
        str(db_path),
        canonical_summary.canonical_bar_set_id,
    )

    assert raw_batch_summary_by_id == raw_batch_summary
    assert canonical_summary_by_id == canonical_summary


def test_market_data_run_view_joins_db_and_artifact_surfaces(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(valid_fixture, input_dir / "a_valid_daily.csv")
    shutil.copy(invalid_fixture, input_dir / "b_invalid_ohlc.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-view-001",
    )

    run_view = get_market_data_run_view(str(db_path), "test-market-data-run-view-001")

    assert run_view is not None
    assert run_view.import_run.import_batch_id == "test-market-data-run-view-001"
    assert run_view.import_run.import_run_id.startswith("irun_")
    assert run_view.import_run.status == "completed"
    assert run_view.import_run_artifact_summary.import_run_id.startswith("irun_")
    assert run_view.import_run_artifact_summary.rows_invalid == 1
    assert run_view.import_run_artifact_summary.canonical_bar_spec.timeframe == "1d"
    assert run_view.import_run_artifact_summary.canonical_bar_spec.source == "massive_csv"
    assert run_view.raw_market_data_batch_summary.raw_market_data_batch_id.startswith("rmb_")
    assert run_view.raw_market_data_batch_summary.source_object_count == 2
    assert run_view.canonical_bar_set_summary is not None
    assert run_view.canonical_bar_set_summary.canonical_bar_set_id.startswith("cbs_")
    assert run_view.canonical_bar_set_summary.canonical_bar_spec == run_view.import_run_artifact_summary.canonical_bar_spec
    assert run_view.canonical_bar_set_summary.emitted_row_count == 4
    assert run_view.rejected_raw_row_log_summary is not None
    assert run_view.rejected_raw_row_log_summary.rejected_raw_row_log_id.startswith("rrl_")
    assert run_view.rejected_raw_row_log_summary.canonical_bar_spec == run_view.import_run_artifact_summary.canonical_bar_spec
    assert run_view.rejected_raw_row_log_summary.entry_count_total == 1


def test_get_market_data_run_view_returns_none_when_linked_artifact_is_missing(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-view-missing-link-001",
    )

    import_run_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "import_runs"
        / "test-market-data-run-view-missing-link-001"
        / "manifest.json"
    )
    import_run_manifest = json.loads(import_run_manifest_path.read_text(encoding="utf-8"))
    import_run_manifest["canonical_bar_set_content_hash"] = "missing-canonical-hash"
    import_run_manifest_path.write_text(
        json.dumps(import_run_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    run_view = get_market_data_run_view(
        str(db_path),
        "test-market-data-run-view-missing-link-001",
    )

    assert run_view is None


def test_list_market_data_run_views_supports_recent_and_status_filtered_reads(tmp_path: Path) -> None:
    valid_input_dir = tmp_path / "valid"
    valid_input_dir.mkdir()
    mixed_input_dir = tmp_path / "mixed"
    mixed_input_dir.mkdir()
    broken_input_dir = tmp_path / "broken"
    broken_input_dir.mkdir()

    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(valid_fixture, valid_input_dir / valid_fixture.name)
    shutil.copy(valid_fixture, mixed_input_dir / "a_valid_daily.csv")
    shutil.copy(invalid_fixture, mixed_input_dir / "b_invalid_ohlc.csv")

    broken_file = broken_input_dir / "broken_daily.csv"
    broken_file.write_text(
        "date,open,high,low,close,volume\n"
        "2024-01-02,187.15,188.44,183.89,185.64,82488700\n",
        encoding="utf-8",
    )
    broken_file.chmod(0)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(valid_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-list-001",
    )
    run_import(
        input_dir=str(mixed_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-list-002",
    )

    try:
        try:
            run_import(
                input_dir=str(broken_input_dir),
                db_path=str(db_path),
                schema_path="app/db/schema.sql",
                import_batch_id="test-market-data-run-list-failed-003",
            )
        except PermissionError:
            pass
    finally:
        broken_file.chmod(0o644)

    recent_runs = list_market_data_run_views(str(db_path), limit=2)
    completed_runs = list_market_data_run_views(str(db_path), status="completed")
    failed_runs = list_market_data_run_views(str(db_path), status="failed")

    assert [run_view.import_run.import_batch_id for run_view in recent_runs] == [
        "test-market-data-run-list-002",
        "test-market-data-run-list-001",
    ]
    assert [run_view.import_run.import_batch_id for run_view in completed_runs] == [
        "test-market-data-run-list-002",
        "test-market-data-run-list-001",
    ]
    assert failed_runs == []


def test_spec_centered_read_helpers_return_matching_completed_views_and_canonical_sets(tmp_path: Path) -> None:
    daily_input_dir = tmp_path / "daily"
    daily_input_dir.mkdir()
    intraday_input_dir = tmp_path / "intraday"
    intraday_input_dir.mkdir()

    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, daily_input_dir / "daily_a.csv")
    shutil.copy(fixture_path, daily_input_dir / "daily_b.csv")
    shutil.copy(fixture_path, intraday_input_dir / "intraday.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(daily_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-spec-filter-001",
        timeframe="1d",
        source="massive_csv",
    )
    run_import(
        input_dir=str(intraday_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-spec-filter-002",
        timeframe="1m",
        source="massive_csv",
    )

    daily_run_view = get_market_data_run_view(str(db_path), "test-spec-filter-001")
    assert daily_run_view is not None
    daily_spec_id = daily_run_view.import_run_artifact_summary.canonical_bar_spec_id

    matching_run_views = list_market_data_run_views_for_canonical_bar_spec(
        str(db_path),
        daily_spec_id,
    )
    matching_canonical_sets = list_canonical_bar_set_summaries_for_canonical_bar_spec(
        str(db_path),
        daily_spec_id,
    )
    limited_matching_run_views = list_market_data_run_views_for_canonical_bar_spec(
        str(db_path),
        daily_spec_id,
        limit=1,
    )

    assert [run_view.import_run.import_batch_id for run_view in matching_run_views] == [
        "test-spec-filter-001",
    ]
    assert len(matching_canonical_sets) == 1
    assert matching_canonical_sets[0].canonical_bar_spec_id == daily_spec_id
    assert matching_canonical_sets[0].canonical_bar_spec.timeframe == "1d"
    assert [run_view.import_run.import_batch_id for run_view in limited_matching_run_views] == [
        "test-spec-filter-001",
    ]


def test_raw_batch_centered_read_helpers_return_matching_completed_views_and_canonical_sets(tmp_path: Path) -> None:
    shared_input_dir = tmp_path / "shared"
    shared_input_dir.mkdir()
    distinct_input_dir = tmp_path / "distinct"
    distinct_input_dir.mkdir()

    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, shared_input_dir / "shared.csv")
    shutil.copy(fixture_path, distinct_input_dir / "distinct.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(shared_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-raw-batch-filter-001",
    )
    run_import(
        input_dir=str(shared_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-raw-batch-filter-002",
    )
    run_import(
        input_dir=str(distinct_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-raw-batch-filter-003",
    )

    shared_run_view = get_market_data_run_view(str(db_path), "test-raw-batch-filter-002")
    assert shared_run_view is not None
    shared_raw_batch_id = shared_run_view.raw_market_data_batch_summary.raw_market_data_batch_id

    matching_run_views = list_market_data_run_views_for_raw_market_data_batch(
        str(db_path),
        shared_raw_batch_id,
    )
    matching_canonical_sets = list_canonical_bar_set_summaries_for_raw_market_data_batch(
        str(db_path),
        shared_raw_batch_id,
    )
    limited_matching_run_views = list_market_data_run_views_for_raw_market_data_batch(
        str(db_path),
        shared_raw_batch_id,
        limit=1,
    )

    assert [run_view.import_run.import_batch_id for run_view in matching_run_views] == [
        "test-raw-batch-filter-003",
        "test-raw-batch-filter-002",
        "test-raw-batch-filter-001",
    ]
    assert len(matching_canonical_sets) == 3
    assert all(summary.raw_market_data_batch_id == shared_raw_batch_id for summary in matching_canonical_sets)
    assert [run_view.import_run.import_batch_id for run_view in limited_matching_run_views] == [
        "test-raw-batch-filter-003",
    ]


def test_list_market_data_run_views_skips_broken_linked_artifacts_without_crashing(tmp_path: Path) -> None:
    first_input_dir = tmp_path / "first"
    first_input_dir.mkdir()
    second_input_dir = tmp_path / "second"
    second_input_dir.mkdir()

    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, first_input_dir / "first_valid_daily.csv")
    shutil.copy(fixture_path, second_input_dir / "second_valid_daily.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(first_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-list-missing-link-001",
    )
    run_import(
        input_dir=str(second_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-list-missing-link-002",
    )

    broken_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "import_runs"
        / "test-market-data-run-list-missing-link-002"
        / "manifest.json"
    )
    broken_manifest = json.loads(broken_manifest_path.read_text(encoding="utf-8"))
    broken_manifest["canonical_bar_set_content_hash"] = "missing-canonical-hash"
    broken_manifest_path.write_text(
        json.dumps(broken_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    run_views = list_market_data_run_views(str(db_path), status="completed")
    limited_run_views = list_market_data_run_views(str(db_path), status="completed", limit=1)

    assert [run_view.import_run.import_batch_id for run_view in run_views] == [
        "test-market-data-run-list-missing-link-001",
    ]
    assert [run_view.import_run.import_batch_id for run_view in limited_run_views] == [
        "test-market-data-run-list-missing-link-001",
    ]


def test_verify_completed_market_data_run_view_confirms_db_and_artifact_consistency(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(valid_fixture, input_dir / "a_valid_daily.csv")
    shutil.copy(invalid_fixture, input_dir / "b_invalid_ohlc.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-001",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-001",
    )

    assert verification is not None
    assert verification.ok is True
    assert verification.issues == ()


def test_market_data_run_view_accepts_decimal_volume_csv_and_still_rejects_bad_rows(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()

    decimal_volume_file = input_dir / "BTCUSDT_daily.csv"
    decimal_volume_file.write_text(
        "date,open,high,low,close,volume\n"
        "2024-01-01,42283.58,44184.10,42180.77,44179.55,27174.29903000\n"
        "2024-01-02,44179.55,45879.63,44148.34,44946.91,65146.40661000\n"
        "2024-01-03,44946.91,45500.00,40750.00,42845.23,81194.55173000\n"
        "2024-01-04,42845.23,44729.58,42613.77,44151.10,48038.06334000\n",
        encoding="utf-8",
    )
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(invalid_fixture, input_dir / "b_invalid_ohlc.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-decimal-volume-001",
    )

    import_run_summary = get_import_run_summary(str(db_path), "test-market-data-decimal-volume-001")
    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-decimal-volume-001",
    )
    rows = list_canonical_bar_set_rows(
        str(db_path),
        import_run_summary.canonical_bar_set_content_hash,
    )

    assert import_run_summary.rows_valid == 4
    assert import_run_summary.rows_invalid == 1
    assert import_run_summary.rows_inserted == 4
    assert import_run_summary.rejected_raw_row_log_id is not None
    assert len(rows) == 4
    assert rows[0]["ticker"] == "BTCUSDT"
    assert rows[0]["volume"] == 27174.29903
    assert verification is not None
    assert verification.ok is True
    assert verification.issues == ()


def test_verify_completed_market_data_runs_checks_recent_completed_run_views(tmp_path: Path) -> None:
    clean_input_dir = tmp_path / "clean"
    clean_input_dir.mkdir()
    mixed_input_dir = tmp_path / "mixed"
    mixed_input_dir.mkdir()
    broken_input_dir = tmp_path / "broken"
    broken_input_dir.mkdir()

    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(valid_fixture, clean_input_dir / "valid_daily.csv")
    shutil.copy(valid_fixture, mixed_input_dir / "a_valid_daily.csv")
    shutil.copy(invalid_fixture, mixed_input_dir / "b_invalid_ohlc.csv")

    broken_file = broken_input_dir / "broken_daily.csv"
    broken_file.write_text(
        "date,open,high,low,close,volume\n"
        "2024-01-02,187.15,188.44,183.89,185.64,82488700\n",
        encoding="utf-8",
    )
    broken_file.chmod(0)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(clean_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-001",
    )
    run_import(
        input_dir=str(mixed_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-002",
    )

    try:
        try:
            run_import(
                input_dir=str(broken_input_dir),
                db_path=str(db_path),
                schema_path="app/db/schema.sql",
                import_batch_id="test-market-data-run-batch-failed-003",
            )
        except PermissionError:
            pass
    finally:
        broken_file.chmod(0o644)

    verification_batch = verify_completed_market_data_runs(str(db_path))
    limited_verification_batch = verify_completed_market_data_runs(str(db_path), limit=1)

    assert verification_batch.run_count_checked == 2
    assert verification_batch.ok is True
    assert [verification.import_batch_id for verification in verification_batch.verifications] == [
        "test-market-data-run-batch-002",
        "test-market-data-run-batch-001",
    ]
    assert all(verification.ok for verification in verification_batch.verifications)

    assert limited_verification_batch.run_count_checked == 1
    assert limited_verification_batch.ok is True
    assert [verification.import_batch_id for verification in limited_verification_batch.verifications] == [
        "test-market-data-run-batch-002",
    ]


def test_verify_completed_market_data_run_view_stays_aligned_with_filename_provenance_normalization(
    tmp_path: Path,
) -> None:
    first_root = tmp_path / "first"
    first_input_dir = first_root / "input"
    first_input_dir.mkdir(parents=True)
    second_root = tmp_path / "second"
    second_input_dir = second_root / "input"
    second_input_dir.mkdir(parents=True)

    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, first_input_dir / "valid_alpha.csv")
    shutil.copy(fixture_path, second_input_dir / "valid_beta.csv")

    first_db_path = first_root / "stock_data.sqlite3"
    second_db_path = second_root / "stock_data.sqlite3"
    run_import(
        input_dir=str(first_input_dir),
        db_path=str(first_db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-filename-001",
    )
    run_import(
        input_dir=str(second_input_dir),
        db_path=str(second_db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-filename-002",
    )

    first_summary = get_import_run_summary(
        str(first_db_path),
        "test-market-data-run-verify-filename-001",
    )
    second_summary = get_import_run_summary(
        str(second_db_path),
        "test-market-data-run-verify-filename-002",
    )
    first_verification = verify_completed_market_data_run_view(
        str(first_db_path),
        "test-market-data-run-verify-filename-001",
    )
    second_verification = verify_completed_market_data_run_view(
        str(second_db_path),
        "test-market-data-run-verify-filename-002",
    )
    first_verification_batch = verify_completed_market_data_runs(str(first_db_path))
    second_verification_batch = verify_completed_market_data_runs(str(second_db_path))

    assert first_summary.raw_market_data_batch_id == second_summary.raw_market_data_batch_id
    assert first_summary.canonical_bar_set_id == second_summary.canonical_bar_set_id
    assert first_verification is not None
    assert first_verification.ok is True
    assert first_verification.issues == ()
    assert second_verification is not None
    assert second_verification.ok is True
    assert second_verification.issues == ()
    assert first_verification_batch.ok is True
    assert second_verification_batch.ok is True


def test_verify_completed_market_data_run_view_detects_canonical_rows_payload_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-drift-001",
    )

    import_run_summary = get_import_run_summary(
        str(db_path),
        "test-market-data-run-verify-drift-001",
    )
    rows_path = (
        tmp_path
        / "market_data_artifacts"
        / "canonical_bar_sets"
        / import_run_summary.canonical_bar_set_content_hash
        / "rows.jsonl"
    )
    lines = rows_path.read_text(encoding="utf-8").splitlines()
    rows_path.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-drift-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert "canonical rows payload count does not match canonical emitted_row_count" in verification.issues


def test_verify_completed_market_data_runs_reports_failed_batch_when_one_completed_run_drifts(tmp_path: Path) -> None:
    first_input_dir = tmp_path / "first"
    first_input_dir.mkdir()
    second_input_dir = tmp_path / "second"
    second_input_dir.mkdir()

    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, first_input_dir / "first_valid_daily.csv")
    shutil.copy(fixture_path, second_input_dir / "second_valid_daily.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(first_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-drift-001",
    )
    run_import(
        input_dir=str(second_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-drift-002",
    )

    first_run_summary = get_import_run_summary(
        str(db_path),
        "test-market-data-run-batch-drift-001",
    )
    first_rows_path = (
        tmp_path
        / "market_data_artifacts"
        / "canonical_bar_sets"
        / first_run_summary.canonical_bar_set_content_hash
        / "rows.jsonl"
    )
    lines = first_rows_path.read_text(encoding="utf-8").splitlines()
    first_rows_path.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")

    verification_batch = verify_completed_market_data_runs(str(db_path))

    assert verification_batch.run_count_checked == 2
    assert verification_batch.ok is False
    assert [verification.import_batch_id for verification in verification_batch.verifications] == [
        "test-market-data-run-batch-drift-002",
        "test-market-data-run-batch-drift-001",
    ]
    assert verification_batch.verifications[0].ok is True
    assert verification_batch.verifications[1].ok is False
    assert (
        "canonical rows payload count does not match canonical emitted_row_count"
        in verification_batch.verifications[1].issues
    )


def test_verify_completed_market_data_run_view_detects_raw_source_object_payload_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-raw-drift-001",
    )

    import_run_manifest = get_import_run_manifest(
        str(db_path),
        "test-market-data-run-verify-raw-drift-001",
    )
    source_object_path = (
        tmp_path
        / "market_data_artifacts"
        / "raw_market_data_batches"
        / import_run_manifest["raw_market_data_batch_content_hash"]
        / "source_objects"
        / "0000_valid_daily.csv"
    )
    source_object_path.write_bytes(b"corrupted\n")

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-raw-drift-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert (
        "raw source object byte_count does not match stored payload: valid_daily.csv"
        in verification.issues
    )
    assert (
        "raw source object content_hash does not match stored payload: valid_daily.csv"
        in verification.issues
    )


def test_verify_completed_market_data_run_view_detects_rejected_log_source_object_count_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(invalid_fixture, input_dir / invalid_fixture.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-rejected-drift-001",
    )

    rejected_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "rejected_raw_row_logs"
        / "test-market-data-run-verify-rejected-drift-001"
        / "manifest.json"
    )
    rejected_manifest = json.loads(rejected_manifest_path.read_text(encoding="utf-8"))
    rejected_manifest["source_object_count_with_rejections"] = 99
    rejected_manifest_path.write_text(
        json.dumps(rejected_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-rejected-drift-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert (
        "rejected log source_object_count_with_rejections does not match payload entries"
        in verification.issues
    )


def test_verify_completed_market_data_run_view_detects_canonical_rows_payload_content_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-content-drift-001",
    )

    import_run_summary = get_import_run_summary(
        str(db_path),
        "test-market-data-run-verify-content-drift-001",
    )
    rows_path = (
        tmp_path
        / "market_data_artifacts"
        / "canonical_bar_sets"
        / import_run_summary.canonical_bar_set_content_hash
        / "rows.jsonl"
    )
    row_payloads = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line]
    row_payloads[0]["close"] = 999.99
    rows_path.write_text(
        "\n".join(json.dumps(row, sort_keys=True) for row in row_payloads) + "\n",
        encoding="utf-8",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-content-drift-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert "canonical rows payload does not match db price_bars for import run" in verification.issues


def test_verify_completed_market_data_run_view_detects_rejected_log_payload_content_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(invalid_fixture, input_dir / invalid_fixture.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-rejected-content-drift-001",
    )

    entries_path = (
        tmp_path
        / "market_data_artifacts"
        / "rejected_raw_row_logs"
        / "test-market-data-run-verify-rejected-content-drift-001"
        / "entries.jsonl"
    )
    entry_payloads = [json.loads(line) for line in entries_path.read_text(encoding="utf-8").splitlines() if line]
    entry_payloads[0]["raw_row_json"]["high"] = "999"
    entries_path.write_text(
        "\n".join(json.dumps(entry, sort_keys=True) for entry in entry_payloads) + "\n",
        encoding="utf-8",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-rejected-content-drift-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert "rejected log payload does not match db rejected_rows for import run" in verification.issues


def test_verify_completed_market_data_run_view_detects_missing_linked_artifact_from_import_run_manifest(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-missing-link-001",
    )

    import_run_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "import_runs"
        / "test-market-data-run-verify-missing-link-001"
        / "manifest.json"
    )
    import_run_manifest = json.loads(import_run_manifest_path.read_text(encoding="utf-8"))
    import_run_manifest["canonical_bar_set_content_hash"] = "missing-canonical-hash"
    import_run_manifest_path.write_text(
        json.dumps(import_run_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-missing-link-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert "import run manifest points to missing canonical_bar_set artifact" in verification.issues


def test_verify_completed_market_data_run_view_detects_missing_root_import_run_manifest(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-missing-root-001",
    )

    import_run_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "import_runs"
        / "test-market-data-run-verify-missing-root-001"
        / "manifest.json"
    )
    import_run_manifest_path.unlink()

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-missing-root-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert verification.import_batch_id == "test-market-data-run-verify-missing-root-001"
    assert verification.issues == ("missing root import_run manifest",)


def test_verify_completed_market_data_runs_reports_missing_linked_artifact_without_crashing(tmp_path: Path) -> None:
    first_input_dir = tmp_path / "first"
    first_input_dir.mkdir()
    second_input_dir = tmp_path / "second"
    second_input_dir.mkdir()

    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, first_input_dir / "first_valid_daily.csv")
    shutil.copy(fixture_path, second_input_dir / "second_valid_daily.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(first_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-missing-link-001",
    )
    run_import(
        input_dir=str(second_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-missing-link-002",
    )

    broken_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "import_runs"
        / "test-market-data-run-batch-missing-link-001"
        / "manifest.json"
    )
    broken_manifest = json.loads(broken_manifest_path.read_text(encoding="utf-8"))
    broken_manifest["canonical_bar_set_content_hash"] = "missing-canonical-hash"
    broken_manifest_path.write_text(
        json.dumps(broken_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    verification_batch = verify_completed_market_data_runs(str(db_path))

    assert verification_batch.run_count_checked == 2
    assert verification_batch.ok is False
    assert [verification.import_batch_id for verification in verification_batch.verifications] == [
        "test-market-data-run-batch-missing-link-002",
        "test-market-data-run-batch-missing-link-001",
    ]
    assert verification_batch.verifications[0].ok is True
    assert verification_batch.verifications[1].ok is False
    assert (
        "import run manifest points to missing canonical_bar_set artifact"
        in verification_batch.verifications[1].issues
    )


def test_verify_completed_market_data_runs_includes_completed_run_with_missing_root_import_run_manifest(
    tmp_path: Path,
) -> None:
    first_input_dir = tmp_path / "first"
    first_input_dir.mkdir()
    second_input_dir = tmp_path / "second"
    second_input_dir.mkdir()

    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, first_input_dir / "first_valid_daily.csv")
    shutil.copy(fixture_path, second_input_dir / "second_valid_daily.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(first_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-missing-root-001",
    )
    run_import(
        input_dir=str(second_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-missing-root-002",
    )

    broken_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "import_runs"
        / "test-market-data-run-batch-missing-root-001"
        / "manifest.json"
    )
    broken_manifest_path.unlink()

    verification_batch = verify_completed_market_data_runs(str(db_path))

    assert verification_batch.run_count_checked == 2
    assert verification_batch.ok is False
    assert [verification.import_batch_id for verification in verification_batch.verifications] == [
        "test-market-data-run-batch-missing-root-002",
        "test-market-data-run-batch-missing-root-001",
    ]
    assert verification_batch.verifications[0].ok is True
    assert verification_batch.verifications[1].ok is False
    assert verification_batch.verifications[1].issues == ("missing root import_run manifest",)


def test_verify_completed_market_data_runs_limit_includes_broken_most_recent_completed_run(tmp_path: Path) -> None:
    first_input_dir = tmp_path / "first"
    first_input_dir.mkdir()
    second_input_dir = tmp_path / "second"
    second_input_dir.mkdir()

    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, first_input_dir / "first_valid_daily.csv")
    shutil.copy(fixture_path, second_input_dir / "second_valid_daily.csv")

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(first_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-limit-broken-001",
    )
    run_import(
        input_dir=str(second_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-batch-limit-broken-002",
    )

    broken_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "import_runs"
        / "test-market-data-run-batch-limit-broken-002"
        / "manifest.json"
    )
    broken_manifest = json.loads(broken_manifest_path.read_text(encoding="utf-8"))
    broken_manifest["canonical_bar_set_content_hash"] = "missing-canonical-hash"
    broken_manifest_path.write_text(
        json.dumps(broken_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    verification_batch = verify_completed_market_data_runs(str(db_path), limit=1)

    assert verification_batch.run_count_checked == 1
    assert verification_batch.ok is False
    assert [verification.import_batch_id for verification in verification_batch.verifications] == [
        "test-market-data-run-batch-limit-broken-002",
    ]
    assert (
        "import run manifest points to missing canonical_bar_set artifact"
        in verification_batch.verifications[0].issues
    )


def test_verify_completed_market_data_run_view_detects_canonical_manifest_content_hash_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-canonical-hash-001",
    )

    import_run_summary = get_import_run_summary(
        str(db_path),
        "test-market-data-run-verify-canonical-hash-001",
    )
    canonical_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "canonical_bar_sets"
        / import_run_summary.canonical_bar_set_content_hash
        / "manifest.json"
    )
    canonical_manifest = json.loads(canonical_manifest_path.read_text(encoding="utf-8"))
    canonical_manifest["content_hash"] = "bogus-canonical-hash"
    canonical_manifest_path.write_text(
        json.dumps(canonical_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-canonical-hash-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert "canonical_bar_set manifest content_hash does not match computed payload hash" in verification.issues


def test_verify_completed_market_data_run_view_detects_canonical_manifest_parent_id_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-canonical-parent-id-001",
    )

    import_run_summary = get_import_run_summary(
        str(db_path),
        "test-market-data-run-verify-canonical-parent-id-001",
    )
    canonical_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "canonical_bar_sets"
        / import_run_summary.canonical_bar_set_content_hash
        / "manifest.json"
    )
    canonical_manifest = json.loads(canonical_manifest_path.read_text(encoding="utf-8"))
    canonical_manifest["raw_market_data_batch_id"] = "rmb_bogusparentid"
    canonical_manifest_path.write_text(
        json.dumps(canonical_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-canonical-parent-id-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert "canonical bar set summary raw_market_data_batch_id does not match raw batch summary" in verification.issues


def test_verify_completed_market_data_run_view_detects_import_run_manifest_content_hash_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-import-hash-001",
    )

    import_run_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "import_runs"
        / "test-market-data-run-verify-import-hash-001"
        / "manifest.json"
    )
    import_run_manifest = json.loads(import_run_manifest_path.read_text(encoding="utf-8"))
    import_run_manifest["content_hash"] = "bogus-import-run-hash"
    import_run_manifest_path.write_text(
        json.dumps(import_run_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-import-hash-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert "import run manifest content_hash does not match computed payload hash" in verification.issues


def test_verify_completed_market_data_run_view_detects_raw_batch_manifest_content_hash_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-raw-batch-hash-001",
    )

    import_run_manifest = get_import_run_manifest(
        str(db_path),
        "test-market-data-run-verify-raw-batch-hash-001",
    )
    raw_batch_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "raw_market_data_batches"
        / import_run_manifest["raw_market_data_batch_content_hash"]
        / "manifest.json"
    )
    raw_batch_manifest = json.loads(raw_batch_manifest_path.read_text(encoding="utf-8"))
    raw_batch_manifest["content_hash"] = "bogus-raw-batch-hash"
    raw_batch_manifest_path.write_text(
        json.dumps(raw_batch_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-raw-batch-hash-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert "raw_market_data_batch manifest content_hash does not match computed payload hash" in verification.issues


def test_verify_completed_market_data_run_view_detects_rejected_log_manifest_content_hash_drift(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(invalid_fixture, input_dir / invalid_fixture.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-market-data-run-verify-rejected-hash-001",
    )

    rejected_manifest_path = (
        tmp_path
        / "market_data_artifacts"
        / "rejected_raw_row_logs"
        / "test-market-data-run-verify-rejected-hash-001"
        / "manifest.json"
    )
    rejected_manifest = json.loads(rejected_manifest_path.read_text(encoding="utf-8"))
    rejected_manifest["content_hash"] = "bogus-rejected-log-hash"
    rejected_manifest_path.write_text(
        json.dumps(rejected_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    verification = verify_completed_market_data_run_view(
        str(db_path),
        "test-market-data-run-verify-rejected-hash-001",
    )

    assert verification is not None
    assert verification.ok is False
    assert "rejected_raw_row_log manifest content_hash does not match computed payload hash" in verification.issues
