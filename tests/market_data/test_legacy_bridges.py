from __future__ import annotations

import shutil
from pathlib import Path

import app.market_data as market_data

from app.market_data.import_runner import run_import as canonical_run_import
from app.market_data.ingest.discover import discover_csv_files as canonical_discover_csv_files
from app.market_data.ingest.load import (
    load_valid_records as canonical_load_valid_records,
    persist_rejected_records as canonical_persist_rejected_records,
)
from app.market_data.ingest.normalize import normalize_rows as canonical_normalize_rows
from app.market_data.ingest.parse import parse_csv_file as canonical_parse_csv_file
from app.market_data.ingest.report import (
    build_run_summary as canonical_build_run_summary,
    print_run_summary as canonical_print_run_summary,
)
from app.market_data.ingest.validate import validate_records as canonical_validate_records
from app.market_data.retrieval.import_runs import (
    get_import_run as canonical_get_import_run,
    list_import_runs as canonical_list_import_runs,
)
from app.market_data.retrieval.price_bars import (
    get_price_bar as canonical_get_price_bar,
    get_price_bars as canonical_get_price_bars,
)
from app.market_data.retrieval.rejected_rows import (
    list_rejected_rows_for_run as canonical_list_rejected_rows_for_run,
)
from app.retrieval.import_runs import (
    get_import_run as legacy_get_import_run,
    list_import_runs as legacy_list_import_runs,
)
from app.retrieval.price_bars import (
    get_price_bar as legacy_get_price_bar,
    get_price_bars as legacy_get_price_bars,
)
from app.retrieval.rejected_rows import (
    list_rejected_rows_for_run as legacy_list_rejected_rows_for_run,
)
from app.services.import_runner import run_import as legacy_run_import
from app.pipeline.discover import discover_csv_files as legacy_discover_csv_files
from app.pipeline.load import (
    load_valid_records as legacy_load_valid_records,
    persist_rejected_records as legacy_persist_rejected_records,
)
from app.pipeline.normalize import normalize_rows as legacy_normalize_rows
from app.pipeline.parse import parse_csv_file as legacy_parse_csv_file
from app.pipeline.report import (
    build_run_summary as legacy_build_run_summary,
    print_run_summary as legacy_print_run_summary,
)
from app.pipeline.validate import validate_records as legacy_validate_records


def test_legacy_import_runner_is_shim_only_to_canonical_runner() -> None:
    assert legacy_run_import is canonical_run_import


def test_market_data_package_exposes_coherent_owned_namespaces() -> None:
    assert market_data.run_import is canonical_run_import
    assert market_data.CanonicalBarSpec is not None
    assert market_data.ingest.discover_csv_files is canonical_discover_csv_files
    assert market_data.retrieval.get_price_bars is canonical_get_price_bars
    assert market_data.artifact_retrieval.get_market_data_run_view is not None


def test_legacy_pipeline_modules_are_shim_only_to_canonical_ingest_modules() -> None:
    assert legacy_discover_csv_files is canonical_discover_csv_files
    assert legacy_load_valid_records is canonical_load_valid_records
    assert legacy_persist_rejected_records is canonical_persist_rejected_records
    assert legacy_normalize_rows is canonical_normalize_rows
    assert legacy_parse_csv_file is canonical_parse_csv_file
    assert legacy_build_run_summary is canonical_build_run_summary
    assert legacy_print_run_summary is canonical_print_run_summary
    assert legacy_validate_records is canonical_validate_records


def test_market_data_retrieval_bridges_match_legacy_retrieval_behavior(tmp_path: Path) -> None:
    db_path = _build_mixed_db(tmp_path)

    assert canonical_get_price_bars(
        db_path=str(db_path),
        ticker="VALID",
        timeframe="1d",
        start_ts=None,
        end_ts=None,
    ) == legacy_get_price_bars(
        db_path=str(db_path),
        ticker="VALID",
        timeframe="1d",
        start_ts=None,
        end_ts=None,
    )
    assert canonical_get_price_bar(
        db_path=str(db_path),
        ticker="VALID",
        timeframe="1d",
        ts="2024-01-02T00:00:00Z",
    ) == legacy_get_price_bar(
        db_path=str(db_path),
        ticker="VALID",
        timeframe="1d",
        ts="2024-01-02T00:00:00Z",
    )
    assert canonical_get_import_run(str(db_path), "test-bridge-valid-001") == legacy_get_import_run(
        str(db_path), "test-bridge-valid-001"
    )
    assert canonical_list_import_runs(str(db_path)) == legacy_list_import_runs(str(db_path))
    assert canonical_list_rejected_rows_for_run(
        str(db_path), "test-bridge-invalid-001"
    ) == legacy_list_rejected_rows_for_run(str(db_path), "test-bridge-invalid-001")


def _build_mixed_db(tmp_path: Path) -> Path:
    valid_input_dir = tmp_path / "valid"
    valid_input_dir.mkdir()
    invalid_input_dir = tmp_path / "invalid"
    invalid_input_dir.mkdir()

    valid_fixture = Path("tests/fixtures/valid_daily.csv")
    invalid_fixture = Path("tests/fixtures/invalid_ohlc.csv")
    shutil.copy(valid_fixture, valid_input_dir / valid_fixture.name)
    shutil.copy(invalid_fixture, invalid_input_dir / invalid_fixture.name)

    db_path = tmp_path / "stock_data.sqlite3"
    canonical_run_import(
        input_dir=str(valid_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-bridge-valid-001",
    )
    canonical_run_import(
        input_dir=str(invalid_input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-bridge-invalid-001",
    )
    return db_path
