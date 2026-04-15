#!/usr/bin/env python3
from __future__ import annotations

import argparse
import bisect
import csv
import json
import platform
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.market_data.import_runner import run_import
from app.market_data.tick_staging import load_ticker_allowlist, stream_ticks_to_daily_bars
from app.models.price_bar import PriceBar

PRIMARY_DB_PATH = REPO_ROOT / "data" / "db" / "stock_data.sqlite3"
DEFAULT_SCHEMA_PATH = REPO_ROOT / "app" / "db" / "schema.sql"
DEFAULT_TICK_STAGING_BAKEOFF_ENGINES = ("python", "duckdb", "pyarrow", "polars", "numba")
DEFAULT_RAW_TICK_ROOT = Path("/Users/kogaryu/dev/rudedude_data/raw")
VALID_CACHE_LABELS = ("coldish", "warmish", "unknown")


def profile_tick_staging(
    *,
    input_path: str,
    output_dir: str,
    ticker_file: str | None = None,
    market_hours_only: bool = False,
) -> dict[str, object]:
    output_path = Path(output_dir).expanduser().resolve()
    timing = _time_call(
        stream_ticks_to_daily_bars,
        input_path=input_path,
        output_dir=str(output_path),
        ticker_allowlist=load_ticker_allowlist(ticker_file),
        market_hours_only=market_hours_only,
    )
    summary = timing["result"]
    rows_read = int(summary["rows_read"])
    return _profile_report(
        candidate="tick_staging",
        contract={
            "entrypoint": "app.market_data.tick_staging.stream_ticks_to_daily_bars",
            "input": "gzipped Massive tick-trades CSV",
            "output": "per-ticker daily OHLCV CSVs plus staged manifest",
        },
        timing=timing,
        metrics={
            "rows_read": rows_read,
            "rows_per_second": _rate(rows_read, float(timing["elapsed_seconds"])),
            "rows_skipped": int(summary["rows_skipped"]),
            "symbols_written": int(summary["symbols_written"]),
            "daily_bar_rows_written": int(summary["daily_bar_rows_written"]),
            "market_hours_only": bool(summary["market_hours_only"]),
            "output_dir": str(output_path),
        },
        summary=summary,
    )


def profile_tick_staging_bakeoff(
    *,
    input_path: str,
    output_root: str,
    ticker_file: str | None = None,
    market_hours_only: bool = False,
    engines: list[str] | None = None,
) -> dict[str, object]:
    selected_engines = tuple(engines or DEFAULT_TICK_STAGING_BAKEOFF_ENGINES)
    output_root_path = Path(output_root).expanduser().resolve()
    output_root_path.mkdir(parents=True, exist_ok=True)
    ticker_allowlist = load_ticker_allowlist(ticker_file)

    engine_reports: list[dict[str, object]] = []
    baseline_report = _run_python_tick_staging_baseline(
        input_path=input_path,
        output_dir=str(output_root_path / "python_baseline"),
        ticker_allowlist=ticker_allowlist,
        market_hours_only=market_hours_only,
    )
    baseline_rows = _load_typed_bar_rows(Path(str(baseline_report["output_dir"])))
    baseline_counters = _canonical_stage_counters(baseline_report["summary"])
    engine_reports.append(baseline_report)

    for engine in selected_engines:
        if engine == "python":
            continue
        if engine == "duckdb":
            engine_reports.append(
                _run_duckdb_tick_staging_probe(
                    input_path=input_path,
                    output_dir=str(output_root_path / "duckdb_candidate"),
                    ticker_allowlist=ticker_allowlist,
                    market_hours_only=market_hours_only,
                    baseline_rows=baseline_rows,
                    baseline_counters=baseline_counters,
                )
            )
        elif engine == "numba":
            engine_reports.append(_numba_tick_staging_report())
        elif engine in {"pyarrow", "polars"}:
            engine_reports.append(_optional_reader_report(engine))
        else:
            engine_reports.append(
                {
                    "engine": engine,
                    "role": "unknown",
                    "status": "failed",
                    "reason": "unknown_engine",
                }
            )

    completed_comparable = [
        report
        for report in engine_reports
        if report["engine"] != "python" and report.get("status") == "completed"
    ]
    parity_failures = [
        report
        for report in engine_reports
        if report.get("parity", {}).get("status") == "failed"
    ]
    if parity_failures:
        bakeoff_status = "parity_blocked"
    elif completed_comparable:
        bakeoff_status = "alternatives_compared"
    elif len(engine_reports) == 1 and engine_reports[0]["engine"] == "python":
        bakeoff_status = "baseline_only"
    else:
        bakeoff_status = "no_comparable_alternatives"

    return {
        "artifact_type": "cpp_optimization_tick_staging_bakeoff",
        "generated_at": _utc_now(),
        "candidate": "tick_staging",
        "contract": {
            "entrypoint": "app.market_data.tick_staging.stream_ticks_to_daily_bars",
            "input": "gzipped Massive tick-trades CSV",
            "output": "typed daily OHLCV bars plus staged counters",
            "parity_oracle": "python_baseline",
            "parity_basis": "normalized_typed_bar_rows_and_counters",
        },
        "engines_requested": list(selected_engines),
        "engine_reports": engine_reports,
        "bakeoff_status": bakeoff_status,
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
        },
        "native_integration_decision": "not_authorized_by_profile_harness",
    }


def profile_real_raw_tick_closeout(
    *,
    output_root: str,
    input_path: str | None = None,
    raw_root: str = str(DEFAULT_RAW_TICK_ROOT),
    ticker_file: str | None = None,
    market_hours_only: bool = False,
    engines: list[str] | None = None,
    cache_label: str = "unknown",
) -> dict[str, object]:
    if cache_label not in VALID_CACHE_LABELS:
        raise ValueError(f"cache_label must be one of: {', '.join(VALID_CACHE_LABELS)}")
    output_root_path = Path(output_root).expanduser().resolve()
    output_root_path.mkdir(parents=True, exist_ok=True)
    selected_input = Path(input_path).expanduser().resolve() if input_path else _discover_raw_tick_sample(Path(raw_root))
    if selected_input is None:
        return _real_raw_tick_blocker_report(
            output_root=output_root_path,
            input_path=None,
            raw_root=Path(raw_root).expanduser().resolve(),
            cache_label=cache_label,
            blocker_code="blocked_no_raw_tick_sample",
            blocker_reason="no real raw tick .csv.gz sample found; staged daily CSVs and sidecar DBs are invalid substitutes",
        )

    input_class = _classify_tick_input(selected_input)
    if input_class != "raw_tick_csv_gz":
        return _real_raw_tick_blocker_report(
            output_root=output_root_path,
            input_path=selected_input,
            raw_root=Path(raw_root).expanduser().resolve(),
            cache_label=cache_label,
            blocker_code="blocked_invalid_raw_tick_input",
            blocker_reason=f"expected real raw tick .csv.gz input, got {input_class}",
        )
    if not selected_input.exists() or not selected_input.is_file():
        return _real_raw_tick_blocker_report(
            output_root=output_root_path,
            input_path=selected_input,
            raw_root=Path(raw_root).expanduser().resolve(),
            cache_label=cache_label,
            blocker_code="blocked_raw_tick_sample_not_readable",
            blocker_reason="selected raw tick .csv.gz sample does not exist or is not a file",
        )

    bakeoff = profile_tick_staging_bakeoff(
        input_path=str(selected_input),
        output_root=str(output_root_path),
        ticker_file=ticker_file,
        market_hours_only=market_hours_only,
        engines=engines,
    )
    python_report = next(report for report in bakeoff["engine_reports"] if report["engine"] == "python")
    duckdb_report = next((report for report in bakeoff["engine_reports"] if report["engine"] == "duckdb"), None)
    return {
        "artifact_type": "cpp_optimization_real_raw_tick_closeout",
        "generated_at": _utc_now(),
        "status": "completed",
        "input_path": str(selected_input),
        "input_class": input_class,
        "input_location_class": _classify_input_location(selected_input),
        "compressed_file_size_bytes": selected_input.stat().st_size,
        "row_count": python_report["metrics"]["rows_read"],
        "cache_label": cache_label,
        "output_root": str(output_root_path),
        "python_baseline": {
            "elapsed_seconds": python_report["timing"]["elapsed_seconds"],
            "rows_per_second": python_report["metrics"]["rows_per_second"],
            "rows_read": python_report["metrics"]["rows_read"],
        },
        "duckdb": {
            "version": None if duckdb_report is None else duckdb_report.get("dependency", {}).get("version"),
            "status": None if duckdb_report is None else duckdb_report.get("status"),
            "semantic_class": None if duckdb_report is None else duckdb_report.get("role"),
            "elapsed_seconds": None if duckdb_report is None else duckdb_report.get("timing", {}).get("elapsed_seconds"),
            "rows_per_second": None if duckdb_report is None else duckdb_report.get("metrics", {}).get("rows_per_second"),
        },
        "missing_engine_list": [
            report["engine"]
            for report in bakeoff["engine_reports"]
            if report.get("status") == "skipped_dependency_missing"
        ],
        "engine_semantics": [
            {
                "engine": report["engine"],
                "semantic_class": report.get("role"),
                "status": report.get("status"),
                "parity_status": report.get("parity", {}).get("status"),
            }
            for report in bakeoff["engine_reports"]
        ],
        "bakeoff_status": bakeoff["bakeoff_status"],
        "bakeoff_report": bakeoff,
        "native_integration_decision": "not_authorized_by_profile_harness",
    }


def profile_daily_import_core(
    *,
    input_dir: str,
    db_path: str,
    schema_path: str = str(DEFAULT_SCHEMA_PATH),
    import_batch_id: str = "profile-daily-import-core",
) -> dict[str, object]:
    db_write_path = Path(db_path).expanduser().resolve()
    _ensure_not_primary_db_write(db_write_path)
    timing = _time_call(
        run_import,
        input_dir=input_dir,
        db_path=str(db_write_path),
        schema_path=schema_path,
        import_batch_id=import_batch_id,
    )
    summary = timing["result"]
    rows_parsed = int(summary["rows_parsed"])
    return _profile_report(
        candidate="daily_import_core",
        contract={
            "entrypoint": "app.market_data.import_runner.run_import",
            "input": "daily OHLCV CSV directory",
            "output": "SQLite import tables plus canonical market-data artifacts",
        },
        timing=timing,
        metrics={
            "rows_parsed": rows_parsed,
            "rows_per_second": _rate(rows_parsed, float(timing["elapsed_seconds"])),
            "rows_valid": int(summary["rows_valid"]),
            "rows_invalid": int(summary["rows_invalid"]),
            "rows_inserted": int(summary["rows_inserted"]),
            "rows_duplicates_skipped": int(summary["rows_duplicates_skipped"]),
            "db_path": str(db_write_path),
        },
        summary=summary,
    )


def profile_index_lab(*, row_count: int, lookup_count: int) -> dict[str, object]:
    if row_count <= 0:
        raise ValueError("row_count must be positive")
    if lookup_count <= 0:
        raise ValueError("lookup_count must be positive")
    rows = _generate_price_bars(row_count)
    lookup_keys = [_key_for_row(rows[index % len(rows)]) for index in range(lookup_count)]
    missing_keys = [(f"MISS{index}", "1d", "2099-01-01T00:00:00Z") for index in range(lookup_count)]
    all_keys = lookup_keys + missing_keys

    backend_reports: list[dict[str, object]] = []
    reference_hits: list[PriceBar | None] | None = None
    for backend_name, backend_factory in (
        ("linear_scan", LinearScanIndex),
        ("dict_map", DictMapIndex),
        ("sorted_bisect", SortedBisectIndex),
    ):
        build_timing = _time_call(backend_factory, rows)
        backend = build_timing["result"]
        lookup_timing = _time_call(lambda: [backend.get(key) for key in all_keys])
        hits = lookup_timing["result"]
        if reference_hits is None:
            reference_hits = hits
        elif [_key_for_row(hit) if hit is not None else None for hit in hits] != [
            _key_for_row(hit) if hit is not None else None for hit in reference_hits
        ]:
            raise AssertionError(f"{backend_name} lookup results diverged from reference")
        backend_reports.append(
            {
                "backend": backend_name,
                "build_elapsed_seconds": build_timing["elapsed_seconds"],
                "lookup_elapsed_seconds": lookup_timing["elapsed_seconds"],
                "lookup_count": len(all_keys),
                "hit_count": sum(1 for hit in hits if hit is not None),
                "miss_count": sum(1 for hit in hits if hit is None),
                "lookups_per_second": _rate(len(all_keys), float(lookup_timing["elapsed_seconds"])),
            }
        )

    return _profile_report(
        candidate="index_lab",
        contract={
            "entrypoint": "scripts.profile_cpp_candidates.profile_index_lab",
            "input": "generated PriceBar rows",
            "output": "exact-key lookup comparison over (ticker, timeframe, ts)",
        },
        timing={
            "elapsed_seconds": sum(float(report["build_elapsed_seconds"]) + float(report["lookup_elapsed_seconds"]) for report in backend_reports),
        },
        metrics={
            "row_count": row_count,
            "lookup_count": lookup_count,
            "miss_lookup_count": lookup_count,
            "backend_reports": backend_reports,
        },
        summary={"correctness": "all_backends_match"},
    )


class PriceBarIndex(Protocol):
    def get(self, key: tuple[str, str, str]) -> PriceBar | None:
        ...

    def contains(self, key: tuple[str, str, str]) -> bool:
        ...


@dataclass(frozen=True)
class LinearScanIndex:
    rows: list[PriceBar]

    def get(self, key: tuple[str, str, str]) -> PriceBar | None:
        for row in self.rows:
            if _key_for_row(row) == key:
                return row
        return None

    def contains(self, key: tuple[str, str, str]) -> bool:
        return self.get(key) is not None


@dataclass(frozen=True)
class DictMapIndex:
    by_key: dict[tuple[str, str, str], PriceBar]

    def __init__(self, rows: list[PriceBar]) -> None:
        object.__setattr__(self, "by_key", {_key_for_row(row): row for row in rows})

    def get(self, key: tuple[str, str, str]) -> PriceBar | None:
        return self.by_key.get(key)

    def contains(self, key: tuple[str, str, str]) -> bool:
        return key in self.by_key


@dataclass(frozen=True)
class SortedBisectIndex:
    entries: list[tuple[tuple[str, str, str], PriceBar]]
    keys: list[tuple[str, str, str]]

    def __init__(self, rows: list[PriceBar]) -> None:
        entries = sorted((_key_for_row(row), row) for row in rows)
        object.__setattr__(self, "entries", entries)
        object.__setattr__(self, "keys", [entry[0] for entry in entries])

    def get(self, key: tuple[str, str, str]) -> PriceBar | None:
        index = bisect.bisect_left(self.keys, key)
        if index < len(self.entries) and self.entries[index][0] == key:
            return self.entries[index][1]
        return None

    def contains(self, key: tuple[str, str, str]) -> bool:
        return self.get(key) is not None


def main() -> None:
    args = _parse_args()
    if args.profile_command == "tick-staging":
        report = profile_tick_staging(
            input_path=args.input_path,
            output_dir=args.output_dir,
            ticker_file=args.ticker_file,
            market_hours_only=args.market_hours_only,
        )
    elif args.profile_command == "tick-staging-bakeoff":
        report = profile_tick_staging_bakeoff(
            input_path=args.input_path,
            output_root=args.output_root,
            ticker_file=args.ticker_file,
            market_hours_only=args.market_hours_only,
            engines=args.engine,
        )
    elif args.profile_command == "real-raw-tick-closeout":
        report = profile_real_raw_tick_closeout(
            input_path=args.input_path,
            raw_root=args.raw_root,
            output_root=args.output_root,
            ticker_file=args.ticker_file,
            market_hours_only=args.market_hours_only,
            engines=args.engine,
            cache_label=args.cache_label,
        )
    elif args.profile_command == "daily-import-core":
        report = profile_daily_import_core(
            input_dir=args.input_dir,
            db_path=args.db_path,
            schema_path=args.schema_path,
            import_batch_id=args.import_batch_id,
        )
    elif args.profile_command == "index-lab":
        report = profile_index_lab(row_count=args.row_count, lookup_count=args.lookup_count)
    else:
        raise SystemExit("profile subcommand is required")
    print(json.dumps(report, indent=2, sort_keys=True))


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Profile candidate seams before C++ optimization work.")
    subparsers = parser.add_subparsers(dest="profile_command")

    tick_parser = subparsers.add_parser("tick-staging")
    tick_parser.add_argument("--input-path", required=True)
    tick_parser.add_argument("--output-dir", required=True)
    tick_parser.add_argument("--ticker-file")
    tick_parser.add_argument("--market-hours-only", action="store_true")

    bakeoff_parser = subparsers.add_parser("tick-staging-bakeoff")
    bakeoff_parser.add_argument("--input-path", required=True)
    bakeoff_parser.add_argument("--output-root", required=True)
    bakeoff_parser.add_argument("--ticker-file")
    bakeoff_parser.add_argument("--market-hours-only", action="store_true")
    bakeoff_parser.add_argument(
        "--engine",
        action="append",
        choices=DEFAULT_TICK_STAGING_BAKEOFF_ENGINES,
        help="Engine to include. May be provided multiple times. Defaults to all known engines.",
    )

    closeout_parser = subparsers.add_parser("real-raw-tick-closeout")
    closeout_parser.add_argument("--input-path")
    closeout_parser.add_argument("--raw-root", default=str(DEFAULT_RAW_TICK_ROOT))
    closeout_parser.add_argument("--output-root", required=True)
    closeout_parser.add_argument("--ticker-file")
    closeout_parser.add_argument("--market-hours-only", action="store_true")
    closeout_parser.add_argument("--cache-label", choices=VALID_CACHE_LABELS, default="unknown")
    closeout_parser.add_argument(
        "--engine",
        action="append",
        choices=DEFAULT_TICK_STAGING_BAKEOFF_ENGINES,
        help="Engine to include. May be provided multiple times. Defaults to all known engines.",
    )

    import_parser = subparsers.add_parser("daily-import-core")
    import_parser.add_argument("--input-dir", required=True)
    import_parser.add_argument("--db-path", required=True)
    import_parser.add_argument("--schema-path", default=str(DEFAULT_SCHEMA_PATH))
    import_parser.add_argument("--import-batch-id", default="profile-daily-import-core")

    index_parser = subparsers.add_parser("index-lab")
    index_parser.add_argument("--row-count", type=int, default=10_000)
    index_parser.add_argument("--lookup-count", type=int, default=10_000)

    return parser.parse_args()


def _profile_report(
    *,
    candidate: str,
    contract: dict[str, object],
    timing: dict[str, object],
    metrics: dict[str, object],
    summary: dict[str, object],
) -> dict[str, object]:
    return {
        "artifact_type": "cpp_optimization_candidate_profile",
        "generated_at": _utc_now(),
        "candidate": candidate,
        "contract": contract,
        "timing": {key: value for key, value in timing.items() if key != "result"},
        "metrics": metrics,
        "summary": summary,
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
        },
        "native_integration_decision": "not_authorized_by_profile_harness",
    }


def _real_raw_tick_blocker_report(
    *,
    output_root: Path,
    input_path: Path | None,
    raw_root: Path,
    cache_label: str,
    blocker_code: str,
    blocker_reason: str,
) -> dict[str, object]:
    return {
        "artifact_type": "cpp_optimization_real_raw_tick_closeout",
        "generated_at": _utc_now(),
        "status": "blocked",
        "blocker_code": blocker_code,
        "blocker_reason": blocker_reason,
        "input_path": None if input_path is None else str(input_path),
        "input_class": None if input_path is None else _classify_tick_input(input_path),
        "input_location_class": None if input_path is None else _classify_input_location(input_path),
        "raw_root": str(raw_root),
        "compressed_file_size_bytes": None if input_path is None or not input_path.exists() else input_path.stat().st_size,
        "row_count": None,
        "cache_label": cache_label,
        "output_root": str(output_root),
        "engine_semantics": [],
        "missing_engine_list": [],
        "native_integration_decision": "not_authorized_by_profile_harness",
    }


def _discover_raw_tick_sample(raw_root: Path) -> Path | None:
    root = raw_root.expanduser().resolve()
    if not root.exists():
        return None
    for path in root.rglob("*.csv.gz"):
        if _classify_tick_input(path) == "raw_tick_csv_gz":
            return path
    return None


def _classify_tick_input(path: Path) -> str:
    path_str = str(path)
    if path.suffix == ".sqlite3" or path.name.endswith(".sqlite3"):
        return "invalid_sidecar_or_sqlite_db"
    if path.name.endswith("_bars.csv") or "/staged/" in path_str:
        return "invalid_staged_daily_csv"
    if path.name.endswith(".csv.gz"):
        return "raw_tick_csv_gz"
    return "invalid_not_raw_tick_csv_gz"


def _classify_input_location(path: Path) -> str:
    resolved = path.expanduser().resolve()
    path_str = str(resolved)
    if path_str.startswith(("/Volumes/", "/mnt/", "/net/", "/Network/")):
        return "nas"
    if resolved.exists():
        return "local"
    return "unknown"


def _run_python_tick_staging_baseline(
    *,
    input_path: str,
    output_dir: str,
    ticker_allowlist: set[str] | None,
    market_hours_only: bool,
) -> dict[str, object]:
    output_path = Path(output_dir)
    timing = _time_call(
        stream_ticks_to_daily_bars,
        input_path=input_path,
        output_dir=str(output_path),
        ticker_allowlist=ticker_allowlist,
        market_hours_only=market_hours_only,
    )
    summary = timing["result"]
    rows_read = int(summary["rows_read"])
    return {
        "engine": "python",
        "role": "full_pipeline_oracle",
        "status": "completed",
        "output_dir": str(output_path.resolve()),
        "timing": {"elapsed_seconds": timing["elapsed_seconds"]},
        "metrics": {
            "rows_read": rows_read,
            "rows_per_second": _rate(rows_read, float(timing["elapsed_seconds"])),
            "rows_skipped": int(summary["rows_skipped"]),
            "symbols_written": int(summary["symbols_written"]),
            "daily_bar_rows_written": int(summary["daily_bar_rows_written"]),
        },
        "summary": summary,
        "parity": {"status": "oracle"},
    }


def _run_duckdb_tick_staging_probe(
    *,
    input_path: str,
    output_dir: str,
    ticker_allowlist: set[str] | None,
    market_hours_only: bool,
    baseline_rows: list[dict[str, object]],
    baseline_counters: dict[str, object],
) -> dict[str, object]:
    dependency = _dependency_status("duckdb")
    if not dependency["installed"]:
        return {
            "engine": "duckdb",
            "role": "native_reader_candidate",
            "status": "skipped_dependency_missing",
            "dependency": dependency,
        }
    try:
        output_path = Path(output_dir)
        timing = _time_call(
            stream_ticks_to_daily_bars,
            input_path=input_path,
            output_dir=str(output_path),
            ticker_allowlist=ticker_allowlist,
            market_hours_only=market_hours_only,
            engine="duckdb",
        )
        summary = timing["result"]
        candidate_rows = _load_typed_bar_rows(output_path)
        candidate_counters = _canonical_stage_counters(summary)
        parity_passed = candidate_rows == baseline_rows and candidate_counters == baseline_counters
        return {
            "engine": "duckdb",
            "role": "native_reader_candidate",
            "status": "completed" if parity_passed else "completed_with_parity_failure",
            "dependency": dependency,
            "output_dir": str(output_path.resolve()),
            "timing": {"elapsed_seconds": timing["elapsed_seconds"]},
            "metrics": {
                "rows_read": int(summary["rows_read"]),
                "rows_per_second": _rate(int(summary["rows_read"]), float(timing["elapsed_seconds"])),
                "rows_skipped": int(summary["rows_skipped"]),
                "symbols_written": int(summary["symbols_written"]),
                "daily_bar_rows_written": int(summary["daily_bar_rows_written"]),
            },
            "summary": summary,
            "parity": {
                "status": "passed" if parity_passed else "failed",
                "basis": "normalized_typed_bar_rows_and_counters",
                "baseline_row_count": len(baseline_rows),
                "candidate_row_count": len(candidate_rows),
                "baseline_counters": baseline_counters,
                "candidate_counters": candidate_counters,
            },
        }
    except Exception as exc:
        return {
            "engine": "duckdb",
            "role": "native_reader_candidate",
            "status": "failed",
            "dependency": dependency,
            "reason": "duckdb_probe_failed",
            "error": {"type": type(exc).__name__, "message": str(exc)},
        }


def _numba_tick_staging_report() -> dict[str, object]:
    dependency = _dependency_status("numba")
    if not dependency["installed"]:
        return {
            "engine": "numba",
            "role": "compute_kernel_only",
            "status": "skipped_dependency_missing",
            "dependency": dependency,
        }
    return {
        "engine": "numba",
        "role": "compute_kernel_only",
        "status": "not_comparable_without_prestage",
        "dependency": dependency,
        "parity": {
            "status": "not_comparable",
            "reason": "numba_requires_prestaged_typed_arrays_and_is_not_a_full_gzip_csv_string_ticker_filter_pipeline",
        },
    }


def _optional_reader_report(engine: str) -> dict[str, object]:
    dependency = _dependency_status(engine)
    if not dependency["installed"]:
        return {
            "engine": engine,
            "role": "native_reader_candidate",
            "status": "skipped_dependency_missing",
            "dependency": dependency,
        }
    return {
        "engine": engine,
        "role": "native_reader_candidate",
        "status": "partial_not_parity_comparable",
        "dependency": dependency,
        "parity": {
            "status": "not_comparable",
            "reason": f"{engine}_runner_not_implemented_for_exact_tick_staging_semantics_yet",
        },
    }


def _dependency_status(module_name: str) -> dict[str, object]:
    try:
        module = __import__(module_name)
    except Exception:
        return {"module": module_name, "installed": False, "version": None}
    return {
        "module": module_name,
        "installed": True,
        "version": getattr(module, "__version__", "installed"),
    }


def _load_typed_bar_rows(output_dir: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for path in sorted(output_dir.glob("*_bars.csv")):
        ticker = path.name.removesuffix("_bars.csv")
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                rows.append(
                    {
                        "ticker": ticker,
                        "date": row["date"],
                        "open": float(row["open"]),
                        "high": float(row["high"]),
                        "low": float(row["low"]),
                        "close": float(row["close"]),
                        "volume": float(row["volume"]),
                    }
                )
    return sorted(rows, key=lambda row: (str(row["ticker"]), str(row["date"])))


def _canonical_stage_counters(summary: dict[str, object]) -> dict[str, object]:
    return {
        "rows_read": int(summary["rows_read"]),
        "rows_skipped": int(summary["rows_skipped"]),
        "skip_reason_counts": dict(summary["skip_reason_counts"]),
        "symbols_written": int(summary["symbols_written"]),
        "daily_bar_rows_written": int(summary["daily_bar_rows_written"]),
    }


def _time_call(fn, *args, **kwargs) -> dict[str, object]:
    started = time.perf_counter()
    result = fn(*args, **kwargs)
    elapsed = time.perf_counter() - started
    return {
        "elapsed_seconds": elapsed,
        "result": result,
    }


def _ensure_not_primary_db_write(db_path: Path) -> None:
    if db_path == PRIMARY_DB_PATH.resolve():
        raise ValueError(f"profile harness refuses to write primary DB: {db_path}")


def _generate_price_bars(row_count: int) -> list[PriceBar]:
    start = datetime(2024, 1, 1, tzinfo=UTC)
    rows: list[PriceBar] = []
    for index in range(row_count):
        ticker = f"T{index % 500:04d}"
        ts = (start + timedelta(days=index // 500)).strftime("%Y-%m-%dT00:00:00Z")
        price = 100.0 + (index % 100) * 0.1
        rows.append(
            PriceBar(
                ticker=ticker,
                timeframe="1d",
                ts=ts,
                open=price,
                high=price + 1.0,
                low=price - 1.0,
                close=price + 0.25,
                volume=1_000 + index,
                source="profile_generated",
                import_batch_id="profile-index-lab",
            )
        )
    return rows


def _key_for_row(row: PriceBar) -> tuple[str, str, str]:
    return (row.ticker, row.timeframe, row.ts)


def _rate(count: int, elapsed_seconds: float) -> float:
    if elapsed_seconds <= 0.0:
        return 0.0
    return count / elapsed_seconds


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


if __name__ == "__main__":
    main()
