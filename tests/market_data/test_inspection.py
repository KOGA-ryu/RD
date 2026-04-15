from __future__ import annotations

import csv
import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import app.market_data.inspection as inspection_module
from app.db.init_db import init_db
from app.market_data import (
    build_market_data_parent_promotion_readiness,
    build_market_data_parent_ml_strategy_promotion_readiness,
    build_market_data_parent_cost_scaffold,
    export_market_snapshot,
    inspect_market_data_classification_registry_summary,
    inspect_cleaned_canonical_parents,
    inspect_market_snapshot_status,
    inspect_market_data_parent_truth,
    run_import,
)
from app.market_data.market_calendar import is_trading_day
from app.market_data.truth_constants import CLASSIFICATION_TRUTH_STATUS


def test_inspect_cleaned_canonical_parents_surfaces_selection_fields(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    shutil.copy(Path("tests/fixtures/dataset_daily_12.csv"), input_dir / "feature.csv")

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="inspect-parent-001",
    )

    rows = inspect_cleaned_canonical_parents(db_path=str(db_path))

    assert len(rows) == 1
    assert rows[0]["import_batch_id"] == "inspect-parent-001"
    assert rows[0]["canonical_bar_set_id"].startswith("cbs_")
    assert rows[0]["canonical_bar_spec_id"].startswith("cbspec_")
    assert rows[0]["row_count"] == 12
    assert rows[0]["trading_date_count"] == 12
    assert rows[0]["trading_date_start"] == "2024-01-01"
    assert rows[0]["trading_date_end"] == "2024-01-12"
    assert rows[0]["artifact_path"].endswith(rows[0]["canonical_bar_set_id"].removeprefix("cbs_"))


def test_inspect_market_data_parent_truth_surfaces_price_basis_and_ohlcv_counts(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "feature.csv").write_text(
        "date,open,high,low,close,volume\n"
        "2024-01-01,10,11,9,10.5,100\n"
        "2024-01-02,10.5,11.5,10,11,0\n",
        encoding="utf-8",
    )

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="inspect-parent-truth-001",
    )

    rows = inspect_cleaned_canonical_parents(db_path=str(db_path))
    truth = inspect_market_data_parent_truth(
        db_path=str(db_path),
        market_data_parent_id=rows[0]["canonical_bar_set_id"],
    )

    assert truth["artifact_type"] == "canonical_bar_set"
    assert truth["price_basis"] == "raw"
    assert truth["adjusted_price_status"] == "raw_only_blocked"
    assert truth["adjusted_metadata_status"] == "blocked"
    assert truth["adjusted_observed_consistency_status"] == "not_checked"
    assert truth["adjusted_verification_status"] == "blocked"
    assert truth["adjusted_verification_reason"] == "raw_price_basis"
    assert truth["classification_truth_status"] == CLASSIFICATION_TRUTH_STATUS
    assert truth["adjustment_input_field"] == "none"
    assert truth["adjustment_source_semantics"] == "none_raw"
    assert truth["volume_adjustment_rule"] == "none"
    assert truth["ohlcv_valid_row_count"] == 2
    assert truth["ohlcv_invalid_row_count"] == 0
    assert truth["zero_volume_row_count"] == 1
    assert truth["non_positive_price_row_count"] == 0


def test_inspect_market_snapshot_status_reports_missing_when_no_latest_pointer_exists(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    init_db(str(db_path), "app/db/schema.sql")

    status = inspect_market_snapshot_status(
        db_path=str(db_path),
        snapshot_root=str(tmp_path / "snapshots"),
    )

    assert status["snapshot_status"] == "missing"


def test_inspect_market_snapshot_status_reports_verified_current_and_stale(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    snapshot_root = tmp_path / "snapshots"
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    shutil.copy(Path("tests/fixtures/dataset_daily_12.csv"), input_dir / "feature.csv")

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="snapshot-status-001",
    )
    export_market_snapshot(
        db_path=str(db_path),
        snapshot_root=str(snapshot_root),
    )

    current = inspect_market_snapshot_status(
        db_path=str(db_path),
        snapshot_root=str(snapshot_root),
    )
    assert current["snapshot_status"] == "verified_current"

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="snapshot-status-002",
    )
    stale = inspect_market_snapshot_status(
        db_path=str(db_path),
        snapshot_root=str(snapshot_root),
    )
    assert stale["snapshot_status"] == "verified_stale"


def test_inspect_market_snapshot_status_reports_verification_failed_for_broken_snapshot(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    snapshot_root = tmp_path / "snapshots"
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    shutil.copy(Path("tests/fixtures/dataset_daily_12.csv"), input_dir / "feature.csv")

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="snapshot-broken-001",
    )
    exported = export_market_snapshot(
        db_path=str(db_path),
        snapshot_root=str(snapshot_root),
    )
    (Path(exported["snapshot_dir"]) / "stock_data.sqlite3").unlink()

    status = inspect_market_snapshot_status(
        db_path=str(db_path),
        snapshot_root=str(snapshot_root),
    )

    assert status["snapshot_status"] == "verification_failed"
    assert "snapshot db is missing" in status["issues"][0]


def test_build_market_data_parent_cost_scaffold_surfaces_all_scenarios_and_status(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    input_dir = tmp_path / "eligible" / "input"
    input_dir.mkdir(parents=True)
    _write_symbol_csv(
        output_path=input_dir / "feature.csv",
        rows=_build_symbol_rows(
            trading_days=_generate_trading_days(count=270),
            close=12.0,
            volume=2_000_000,
        ),
    )

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="cost-scaffold-001",
    )
    parent = inspect_cleaned_canonical_parents(db_path=str(db_path))[0]["canonical_bar_set_id"]

    rows = build_market_data_parent_cost_scaffold(
        db_path=str(db_path),
        market_data_parent_id=parent,
        classification_overrides={"FEATURE": "common_stock"},
    )

    assert [row["scenario_name"] for row in rows] == ["low", "baseline", "stress"]
    assert all(row["cost_scaffold_status"] == "provisional_not_applied_to_simulation" for row in rows)
    assert rows[1]["eligible_symbol_day_count"] > 0
    assert rows[1]["adjusted_price_status"] == "raw_only_blocked"
    assert rows[1]["classification_overlay_status"] == "configured"
    assert rows[1]["unresolved_symbol_count"] == 0
    assert rows[1]["eligible_trailing_median_dollar_volume_60_min"] == 24_000_000.0
    assert rows[1]["eligible_trailing_median_dollar_volume_60_median"] == 24_000_000.0
    assert rows[1]["eligible_trailing_median_dollar_volume_60_max"] == 24_000_000.0


def test_build_market_data_parent_cost_scaffold_surfaces_registry_backed_unresolved_status(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    input_dir = tmp_path / "blocking-overlay" / "input"
    input_dir.mkdir(parents=True)
    _write_symbol_csv(
        output_path=input_dir / "feature.csv",
        rows=_build_symbol_rows(
            trading_days=_generate_trading_days(count=30),
            close=12.0,
            volume=2_000_000,
        ),
    )

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="cost-scaffold-blocking-overlay",
    )
    parent = inspect_cleaned_canonical_parents(db_path=str(db_path))[0]["canonical_bar_set_id"]

    rows = build_market_data_parent_cost_scaffold(
        db_path=str(db_path),
        market_data_parent_id=parent,
    )

    assert all(row["classification_overlay_status"] == "configured" for row in rows)
    assert all(row["classification_registry_mode"] == "ticker_keyed_v1" for row in rows)
    assert all(row["unresolved_symbol_count"] == 1 for row in rows)


def test_inspect_market_data_parent_truth_surfaces_verified_adjusted_observed_consistency(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    db_path, parent_id, _, _ = _build_rule_style_parent(
        tmp_path,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        trading_day_count=320,
        stock_symbol_count=3,
    )

    truth = inspect_market_data_parent_truth(
        db_path=str(db_path),
        market_data_parent_id=parent_id,
    )

    assert truth["adjusted_price_status"] == "adjusted_ready"
    assert truth["adjusted_metadata_status"] == "metadata_valid"
    assert truth["adjusted_observed_consistency_status"] == "observed_consistent"
    assert truth["adjusted_observed_check_row_count"] > 0
    assert truth["adjusted_observed_check_failure_count"] == 0
    assert truth["adjusted_verification_status"] == "verified"
    assert truth["adjusted_verification_reason"] is None


def test_inspect_market_data_classification_registry_summary_is_deterministic() -> None:
    summary = inspect_market_data_classification_registry_summary()

    assert summary["classification_registry_mode"] == "ticker_keyed_v1"
    assert summary["classification_truth_status"] == CLASSIFICATION_TRUTH_STATUS
    assert "benchmark_etf" in summary["instrument_class_counts"]
    assert "SPY" in summary["benchmark_etf_symbols"]


def test_build_market_data_parent_promotion_readiness_surfaces_adjusted_and_fold_blockers(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_style_parent(
        tmp_path,
        include_adj_close=False,
        stock_symbol_count=10,
        trading_day_count=500,
    )

    rows = build_market_data_parent_promotion_readiness(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )

    assert rows
    assert all(row["promotion_readiness_status"] == "blocked" for row in rows)
    assert all("raw_price_basis" in row["promotion_blockers"] for row in rows)
    assert all(row["classification_truth_status"] == CLASSIFICATION_TRUTH_STATUS for row in rows)
    assert all(row["classification_registry_mode"] == "ticker_keyed_v1" for row in rows)


def test_build_market_data_parent_promotion_readiness_surfaces_classification_registry_blockers(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_style_parent(
        tmp_path,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        stock_symbol_count=24,
        trading_day_count=1500,
    )

    def _bad_registry_summary(*, classification_registry_path: str | None = None) -> dict[str, object]:
        summary = inspect_market_data_classification_registry_summary(
            classification_registry_path=classification_registry_path,
        )
        return {
            **summary,
            "classification_registry_hash": None,
        }

    monkeypatch.setattr(
        inspection_module,
        "inspect_market_data_classification_registry_summary",
        _bad_registry_summary,
    )

    rows = build_market_data_parent_promotion_readiness(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )

    assert rows
    assert all(row["promotion_readiness_status"] == "blocked" for row in rows)
    assert all("classification_registry_hash_missing" in row["promotion_blockers"] for row in rows)


def test_build_market_data_parent_ml_strategy_promotion_readiness_surfaces_classification_blocker(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_style_parent(
        tmp_path,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        stock_symbol_count=12,
        trading_day_count=500,
    )

    def _bad_registry_summary(*, classification_registry_path: str | None = None) -> dict[str, object]:
        summary = inspect_market_data_classification_registry_summary(
            classification_registry_path=classification_registry_path,
        )
        return {
            **summary,
            "classification_truth_status": "forced_test_bad_status",
        }

    monkeypatch.setattr(
        inspection_module,
        "inspect_market_data_classification_registry_summary",
        _bad_registry_summary,
    )

    rows = build_market_data_parent_ml_strategy_promotion_readiness(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )

    exact_rows = [
        row
        for row in rows
        if row["ml_strategy_variant"] == "ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1"
    ]
    assert exact_rows
    assert exact_rows[0]["promotion_readiness_status"] == "blocked"
    assert "market_data_truth_blocked" in exact_rows[0]["promotion_blocker_families"]
    assert (
        exact_rows[0]["promotion_blockers_by_family"]["market_data_truth_blocked"]
        == ["classification_truth_not_operational_ticker_keyed_not_historical"]
    )


def _generate_trading_days(*, count: int, start_date: date = date(2023, 1, 3)) -> list[date]:
    trading_days: list[date] = []
    current = start_date
    while len(trading_days) < count:
        if is_trading_day(current):
            trading_days.append(current)
        current += timedelta(days=1)
    return trading_days


def _build_symbol_rows(*, trading_days: list[date], close: float, volume: float) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for trade_date in trading_days:
        rows.append(
            {
                "date": trade_date.isoformat(),
                "open": f"{close:.2f}",
                "high": f"{close + 1.0:.2f}",
                "low": f"{close - 1.0:.2f}",
                "close": f"{close:.2f}",
                "volume": f"{volume:.0f}",
            }
        )
    return rows


def _build_rule_style_parent(
    tmp_path: Path,
    *,
    include_adj_close: bool,
    adjustment_source_semantics: str = "none_raw",
    trading_day_count: int,
    stock_symbol_count: int,
) -> tuple[Path, str, Path, list[str]]:
    db_path = tmp_path / "rule_style.sqlite3"
    input_dir = tmp_path / "rule_style_input"
    input_dir.mkdir(parents=True, exist_ok=True)
    trading_days = _generate_trading_days(count=trading_day_count)
    tickers = [f"STK{i:02d}" for i in range(stock_symbol_count)]
    for index, ticker in enumerate(tickers, start=1):
        rows = []
        for day_index, trade_date in enumerate(trading_days):
            close = 20.0 + day_index * 0.05 + index
            row = {
                "date": trade_date.isoformat(),
                "open": f"{close - 0.5:.6f}",
                "high": f"{close + 0.5:.6f}",
                "low": f"{close - 1.0:.6f}",
                "close": f"{close:.6f}",
                "volume": f"{2_000_000 + index * 10_000:.0f}",
            }
            rows.append(row)
        _write_symbol_csv(output_path=input_dir / f"{ticker}.csv", rows=rows, include_adj_close=include_adj_close)
    spy_rows = []
    for day_index, trade_date in enumerate(trading_days):
        close = 100.0 + day_index * 0.02
        spy_rows.append(
            {
                "date": trade_date.isoformat(),
                "open": f"{close - 0.25:.6f}",
                "high": f"{close + 0.25:.6f}",
                "low": f"{close - 0.5:.6f}",
                "close": f"{close:.6f}",
                "volume": "5000000",
            }
        )
    _write_symbol_csv(output_path=input_dir / "SPY.csv", rows=spy_rows, include_adj_close=include_adj_close)

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="inspection-rule-style",
        adjustment_source_semantics=adjustment_source_semantics,
    )
    parent_id = inspect_cleaned_canonical_parents(db_path=str(db_path))[0]["canonical_bar_set_id"]
    registry_path = tmp_path / "classification_registry.json"
    registry_path.write_text(
        json.dumps(
            {
                "registry_version": "2026-04-13-test",
                "registry_mode": "ticker_keyed_v1",
                "symbols": {
                    **{ticker: {"instrument_class": "common_stock"} for ticker in tickers},
                    "SPY": {"instrument_class": "benchmark_etf"},
                },
            },
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    return db_path, parent_id, registry_path, tickers


def _write_symbol_csv(*, output_path: Path, rows: list[dict[str, str]], include_adj_close: bool = False) -> None:
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        fieldnames = ["date", "open", "high", "low", "close", "volume"]
        if include_adj_close:
            fieldnames.append("adj_close")
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            payload = dict(row)
            if include_adj_close:
                payload["adj_close"] = row["close"]
            writer.writerow(payload)
