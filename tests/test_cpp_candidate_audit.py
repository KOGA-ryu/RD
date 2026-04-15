from __future__ import annotations

import csv
import gzip
import json
import subprocess
from pathlib import Path

import pytest

from scripts.profile_cpp_candidates import (
    PRIMARY_DB_PATH,
    profile_daily_import_core,
    profile_index_lab,
    profile_real_raw_tick_closeout,
    profile_tick_staging,
    profile_tick_staging_bakeoff,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_tick_staging_profile_reports_shape_and_preserves_python_output(tmp_path: Path) -> None:
    input_path = _write_tick_fixture(tmp_path)
    output_dir = tmp_path / "bars"

    report = profile_tick_staging(
        input_path=str(input_path),
        output_dir=str(output_dir),
    )

    assert report["artifact_type"] == "cpp_optimization_candidate_profile"
    assert report["candidate"] == "tick_staging"
    assert report["native_integration_decision"] == "not_authorized_by_profile_harness"
    assert report["metrics"]["rows_read"] == 5
    assert report["metrics"]["daily_bar_rows_written"] == 2
    assert report["summary"]["rows_skipped"] == 0
    assert report["timing"]["elapsed_seconds"] >= 0.0

    a_rows = list(csv.DictReader((output_dir / "A_bars.csv").open(encoding="utf-8", newline="")))
    msft_rows = list(csv.DictReader((output_dir / "MSFT_bars.csv").open(encoding="utf-8", newline="")))
    assert a_rows == [
        {
            "date": "2025-11-05",
            "open": "145.6",
            "high": "145.8",
            "low": "145.5",
            "close": "145.5",
            "volume": "19",
        }
    ]
    assert msft_rows == [
        {
            "date": "2025-11-05",
            "open": "500",
            "high": "502",
            "low": "500",
            "close": "502",
            "volume": "4",
        }
    ]


def test_tick_staging_bakeoff_reports_baseline_and_stable_authorization(tmp_path: Path) -> None:
    input_path = _write_tick_fixture(tmp_path)
    output_root = tmp_path / "bakeoff"

    report = profile_tick_staging_bakeoff(
        input_path=str(input_path),
        output_root=str(output_root),
        engines=["python", "numba"],
    )

    assert report["artifact_type"] == "cpp_optimization_tick_staging_bakeoff"
    assert report["candidate"] == "tick_staging"
    assert report["native_integration_decision"] == "not_authorized_by_profile_harness"
    assert report["contract"]["parity_basis"] == "normalized_typed_bar_rows_and_counters"
    assert report["bakeoff_status"] == "no_comparable_alternatives"
    assert [engine["engine"] for engine in report["engine_reports"]] == ["python", "numba"]
    baseline = report["engine_reports"][0]
    assert baseline["role"] == "full_pipeline_oracle"
    assert baseline["status"] == "completed"
    assert baseline["parity"] == {"status": "oracle"}
    assert baseline["metrics"]["rows_read"] == 5
    assert baseline["metrics"]["daily_bar_rows_written"] == 2


def test_tick_staging_bakeoff_marks_numba_compute_kernel_only(tmp_path: Path) -> None:
    input_path = _write_tick_fixture(tmp_path)

    report = profile_tick_staging_bakeoff(
        input_path=str(input_path),
        output_root=str(tmp_path / "bakeoff"),
        engines=["numba"],
    )

    numba_report = next(engine for engine in report["engine_reports"] if engine["engine"] == "numba")
    assert numba_report["role"] == "compute_kernel_only"
    assert numba_report["status"] in {
        "skipped_dependency_missing",
        "not_comparable_without_prestage",
    }
    if numba_report["status"] == "not_comparable_without_prestage":
        assert "not_a_full_gzip_csv_string_ticker_filter_pipeline" in numba_report["parity"]["reason"]


def test_tick_staging_bakeoff_reports_missing_optional_readers(tmp_path: Path) -> None:
    input_path = _write_tick_fixture(tmp_path)

    report = profile_tick_staging_bakeoff(
        input_path=str(input_path),
        output_root=str(tmp_path / "bakeoff"),
        engines=["pyarrow", "polars"],
    )

    by_engine = {engine["engine"]: engine for engine in report["engine_reports"]}
    assert by_engine["pyarrow"]["status"] in {
        "skipped_dependency_missing",
        "partial_not_parity_comparable",
    }
    assert by_engine["polars"]["status"] in {
        "skipped_dependency_missing",
        "partial_not_parity_comparable",
    }
    if by_engine["pyarrow"]["dependency"]["installed"] is False:
        assert by_engine["pyarrow"]["status"] == "skipped_dependency_missing"
    if by_engine["polars"]["dependency"]["installed"] is False:
        assert by_engine["polars"]["status"] == "skipped_dependency_missing"


def test_tick_staging_bakeoff_duckdb_must_pass_semantic_parity(tmp_path: Path) -> None:
    input_path = _write_tick_fixture(tmp_path)

    report = profile_tick_staging_bakeoff(
        input_path=str(input_path),
        output_root=str(tmp_path / "bakeoff"),
        engines=["duckdb"],
    )

    duckdb_report = next(engine for engine in report["engine_reports"] if engine["engine"] == "duckdb")
    assert duckdb_report["role"] == "native_reader_candidate"
    assert duckdb_report["status"] in {
        "completed",
        "completed_with_parity_failure",
        "skipped_dependency_missing",
        "failed",
    }
    if duckdb_report["status"] == "completed":
        assert duckdb_report["metrics"]["rows_read"] == 5
        assert duckdb_report["parity"]["status"] == "passed"
        assert duckdb_report["parity"]["basis"] == "normalized_typed_bar_rows_and_counters"


def test_tick_staging_bakeoff_cli_requires_output_root(tmp_path: Path) -> None:
    input_path = _write_tick_fixture(tmp_path)

    result = subprocess.run(
        [
            "./.venv/bin/python",
            "scripts/profile_cpp_candidates.py",
            "tick-staging-bakeoff",
            "--input-path",
            str(input_path),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "--output-root" in result.stderr


def test_tick_staging_bakeoff_cli_outputs_json(tmp_path: Path) -> None:
    input_path = _write_tick_fixture(tmp_path)

    result = subprocess.run(
        [
            "./.venv/bin/python",
            "scripts/profile_cpp_candidates.py",
            "tick-staging-bakeoff",
            "--input-path",
            str(input_path),
            "--output-root",
            str(tmp_path / "bakeoff"),
            "--engine",
            "python",
        ],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    report = json.loads(result.stdout)
    assert report["bakeoff_status"] == "baseline_only"
    assert report["engine_reports"][0]["engine"] == "python"
    assert (tmp_path / "bakeoff" / "python_baseline").exists()


def test_real_raw_tick_closeout_blocks_without_raw_tick_sample(tmp_path: Path) -> None:
    report = profile_real_raw_tick_closeout(
        raw_root=str(tmp_path / "missing_raw"),
        output_root=str(tmp_path / "closeout"),
    )

    assert report["artifact_type"] == "cpp_optimization_real_raw_tick_closeout"
    assert report["status"] == "blocked"
    assert report["blocker_code"] == "blocked_no_raw_tick_sample"
    assert report["row_count"] is None
    assert report["native_integration_decision"] == "not_authorized_by_profile_harness"


def test_real_raw_tick_closeout_rejects_staged_daily_csv(tmp_path: Path) -> None:
    staged_dir = tmp_path / "staged" / "2025-11-05"
    staged_dir.mkdir(parents=True)
    staged_path = staged_dir / "A_bars.csv"
    staged_path.write_text("date,open,high,low,close,volume\n2025-11-05,1,2,1,2,10\n", encoding="utf-8")

    report = profile_real_raw_tick_closeout(
        input_path=str(staged_path),
        output_root=str(tmp_path / "closeout"),
    )

    assert report["status"] == "blocked"
    assert report["blocker_code"] == "blocked_invalid_raw_tick_input"
    assert report["input_class"] == "invalid_staged_daily_csv"


def test_real_raw_tick_closeout_rejects_sidecar_db(tmp_path: Path) -> None:
    db_path = tmp_path / "overnight.sqlite3"
    db_path.write_text("", encoding="utf-8")

    report = profile_real_raw_tick_closeout(
        input_path=str(db_path),
        output_root=str(tmp_path / "closeout"),
    )

    assert report["status"] == "blocked"
    assert report["blocker_code"] == "blocked_invalid_raw_tick_input"
    assert report["input_class"] == "invalid_sidecar_or_sqlite_db"


def test_real_raw_tick_closeout_runs_on_real_raw_tick_csv_gz_fixture(tmp_path: Path) -> None:
    input_path = _write_tick_fixture(tmp_path)

    report = profile_real_raw_tick_closeout(
        input_path=str(input_path),
        output_root=str(tmp_path / "closeout"),
        cache_label="coldish",
        engines=["python", "duckdb", "numba"],
    )

    assert report["status"] == "completed"
    assert report["input_path"] == str(input_path.resolve())
    assert report["input_class"] == "raw_tick_csv_gz"
    assert report["input_location_class"] == "local"
    assert report["compressed_file_size_bytes"] == input_path.stat().st_size
    assert report["row_count"] == 5
    assert report["cache_label"] == "coldish"
    assert report["python_baseline"]["rows_read"] == 5
    assert report["duckdb"]["version"] in {None, "1.5.1"}
    assert {item["engine"] for item in report["engine_semantics"]} == {"python", "duckdb", "numba"}
    assert report["native_integration_decision"] == "not_authorized_by_profile_harness"


def test_real_raw_tick_closeout_can_discover_raw_tick_sample(tmp_path: Path) -> None:
    raw_root = tmp_path / "raw"
    raw_root.mkdir()
    input_path = _write_tick_fixture(raw_root)

    report = profile_real_raw_tick_closeout(
        raw_root=str(raw_root),
        output_root=str(tmp_path / "closeout"),
        engines=["python"],
    )

    assert report["status"] == "completed"
    assert report["input_path"] == str(input_path.resolve())
    assert report["row_count"] == 5


def test_real_raw_tick_closeout_cli_outputs_blocker_report(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            "./.venv/bin/python",
            "scripts/profile_cpp_candidates.py",
            "real-raw-tick-closeout",
            "--raw-root",
            str(tmp_path / "missing_raw"),
            "--output-root",
            str(tmp_path / "closeout"),
            "--cache-label",
            "warmish",
        ],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    report = json.loads(result.stdout)
    assert report["status"] == "blocked"
    assert report["blocker_code"] == "blocked_no_raw_tick_sample"
    assert report["cache_label"] == "warmish"


def test_daily_import_core_profile_rejects_primary_db_write(tmp_path: Path) -> None:
    input_dir = _write_daily_csv_fixture(tmp_path)

    with pytest.raises(ValueError, match="refuses to write primary DB"):
        profile_daily_import_core(
            input_dir=str(input_dir),
            db_path=str(PRIMARY_DB_PATH),
        )


def test_daily_import_core_profile_reports_import_metrics(tmp_path: Path) -> None:
    input_dir = _write_daily_csv_fixture(tmp_path)
    db_path = tmp_path / "profile.sqlite3"

    report = profile_daily_import_core(
        input_dir=str(input_dir),
        db_path=str(db_path),
    )

    assert report["artifact_type"] == "cpp_optimization_candidate_profile"
    assert report["candidate"] == "daily_import_core"
    assert report["metrics"]["rows_parsed"] == 3
    assert report["metrics"]["rows_valid"] == 3
    assert report["metrics"]["rows_inserted"] == 3
    assert report["summary"]["rows_invalid"] == 0
    assert report["native_integration_decision"] == "not_authorized_by_profile_harness"


def test_index_lab_profile_compares_backends_with_identical_results() -> None:
    report = profile_index_lab(row_count=200, lookup_count=75)

    assert report["candidate"] == "index_lab"
    assert report["summary"] == {"correctness": "all_backends_match"}
    backend_reports = report["metrics"]["backend_reports"]
    assert [backend["backend"] for backend in backend_reports] == [
        "linear_scan",
        "dict_map",
        "sorted_bisect",
    ]
    assert all(backend["hit_count"] == 75 for backend in backend_reports)
    assert all(backend["miss_count"] == 75 for backend in backend_reports)


def test_profile_script_cli_outputs_json_for_index_lab() -> None:
    result = subprocess.run(
        [
            "./.venv/bin/python",
            "scripts/profile_cpp_candidates.py",
            "index-lab",
            "--row-count",
            "50",
            "--lookup-count",
            "20",
        ],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    report = json.loads(result.stdout)
    assert report["candidate"] == "index_lab"
    assert report["metrics"]["row_count"] == 50
    assert report["metrics"]["lookup_count"] == 20


def _write_tick_fixture(tmp_path: Path) -> Path:
    input_path = tmp_path / "ticks.csv.gz"
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                "A,\"12,37\",0,8,1,1762333200000000000,145.6,1,1762333200001000000,13,1,0,0\n"
                "A,\"12,37\",0,8,2,1762333201000000000,145.8,2,1762333201001000000,2,1,0,0\n"
                "A,\"12,37\",0,8,3,1762333202000000000,145.5,3,1762333202001000000,4,1,0,0\n"
                "MSFT,\"12,37\",0,8,4,1762333203000000000,500.0,4,1762333203001000000,1,1,0,0\n"
                "MSFT,\"12,37\",0,8,5,1762333204000000000,502.0,5,1762333204001000000,3,1,0,0\n"
            ).encode("utf-8")
        )
    )
    return input_path


def _write_daily_csv_fixture(tmp_path: Path) -> Path:
    input_dir = tmp_path / "daily"
    input_dir.mkdir()
    (input_dir / "AAA.csv").write_text(
        "\n".join(
            [
                "date,open,high,low,close,volume",
                "2024-01-02,100,101,99,100.5,1000",
                "2024-01-03,101,102,100,101.5,1100",
                "2024-01-04,102,103,101,102.5,1200",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return input_dir
