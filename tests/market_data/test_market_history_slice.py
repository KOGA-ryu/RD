from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.dataset_builder import get_dataset_build_manifest, materialize_dataset_build
from app.feature_store import list_feature_set_artifact_rows, materialize_feature_set
from app.label_store import list_label_set_artifact_rows, materialize_label_set
from app.market_data import (
    assemble_market_history_slice,
    build_market_data_parent_coverage_incidents,
    build_market_data_parent_daily_universe_eligibility,
    build_all_market_data_parent_window_manifests,
    build_market_data_parent_window_manifest,
    build_ml_readiness_report,
    get_import_run_summary,
    list_lineage_parents,
    run_import,
)
from app.market_data.truth_constants import CLASSIFICATION_TRUTH_STATUS
from app.market_data.market_calendar import is_trading_day


def test_market_history_slice_builds_deterministically_and_supports_latest_holdout(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    first_parent = _import_fixture_slice(
        tmp_path=tmp_path / "first",
        db_path=db_path,
        import_batch_id="mhs-first",
        rows=slice(0, 6),
    )
    second_parent = _import_fixture_slice(
        tmp_path=tmp_path / "second",
        db_path=db_path,
        import_batch_id="mhs-second",
        rows=slice(6, 12),
    )
    full_parent = _import_fixture_slice(
        tmp_path=tmp_path / "full",
        db_path=db_path,
        import_batch_id="mhs-full",
        rows=slice(0, 12),
    )

    first_artifact = assemble_market_history_slice(
        db_path=str(db_path),
        canonical_bar_set_ids=[second_parent, first_parent],
    )
    second_artifact = assemble_market_history_slice(
        db_path=str(db_path),
        canonical_bar_set_ids=[first_parent, second_parent],
    )

    assert first_artifact["market_history_slice_id"] == second_artifact["market_history_slice_id"]
    assert first_artifact["manifest"]["emitted_row_count"] == 12
    assert first_artifact["manifest"]["unique_trading_date_count"] == 12

    readiness = build_ml_readiness_report(
        db_path=str(db_path),
        market_data_parent_id=first_artifact["market_history_slice_id"],
    )
    assert readiness["eligible_as_of_ts_count"] == 2
    assert readiness["latest_holdout"]["ok"] is True
    assert readiness["latest_holdout"]["train_row_count"] == 1
    assert readiness["latest_holdout"]["test_row_count"] == 1

    canonical_feature = materialize_feature_set(
        db_path=str(db_path),
        canonical_bar_set_id=full_parent,
    )
    canonical_label = materialize_label_set(
        db_path=str(db_path),
        canonical_bar_set_id=full_parent,
    )
    history_feature = materialize_feature_set(
        db_path=str(db_path),
        market_data_parent_id=first_artifact["market_history_slice_id"],
    )
    history_label = materialize_label_set(
        db_path=str(db_path),
        market_data_parent_id=first_artifact["market_history_slice_id"],
    )
    assert _feature_semantic_rows(str(db_path), canonical_feature["feature_set_id"]) == _feature_semantic_rows(
        str(db_path),
        history_feature["feature_set_id"],
    )
    assert _label_semantic_rows(str(db_path), canonical_label["label_set_id"]) == _label_semantic_rows(
        str(db_path),
        history_label["label_set_id"],
    )

    dataset_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=history_feature["feature_set_id"],
        label_set_id=history_label["label_set_id"],
        split_strategy="latest_holdout",
    )
    dataset_manifest = get_dataset_build_manifest(str(db_path), dataset_artifact["dataset_build_id"])
    assert dataset_manifest["market_data_parent_id"] == first_artifact["market_history_slice_id"]
    assert dataset_manifest["canonical_bar_set_id"] is None
    assert dataset_manifest["membership_count_by_fold_and_split"] == {
        "fold_000": {"train": 1, "test": 1}
    }
    assert dataset_manifest["split_config"]["split_family"] == "runtime_latest_holdout"

    parents = list_lineage_parents(str(db_path), first_artifact["market_history_slice_id"])
    assert [parent["parent_role"] for parent in parents] == [
        "canonical_bar_set_id__000",
        "canonical_bar_set_id__001",
        "canonical_bar_spec_id",
    ]


def test_market_history_slice_rejects_conflicting_duplicate_observation_keys(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    first_parent = _import_fixture_slice(
        tmp_path=tmp_path / "conflict-a",
        db_path=db_path,
        import_batch_id="mhs-conflict-a",
        rows=slice(0, 6),
    )
    second_parent = _import_fixture_slice(
        tmp_path=tmp_path / "conflict-b",
        db_path=db_path,
        import_batch_id="mhs-conflict-b",
        rows=slice(5, 12),
        row_overrides={"2024-01-06": {"close": "15.25"}},
    )

    with pytest.raises(ValueError, match="conflicting duplicate observation keys"):
        assemble_market_history_slice(
            db_path=str(db_path),
            canonical_bar_set_ids=[first_parent, second_parent],
        )


def test_ml_readiness_report_fails_clearly_for_short_history(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    parent = _import_fixture_slice(
        tmp_path=tmp_path / "short",
        db_path=db_path,
        import_batch_id="mhs-short",
        rows=slice(0, 7),
    )

    readiness = build_ml_readiness_report(
        db_path=str(db_path),
        market_data_parent_id=parent,
    )

    assert readiness["eligible_primary_row_count"] == 0
    assert readiness["latest_holdout"]["ok"] is False
    assert "insufficient eligible as_of_ts dates" in readiness["latest_holdout"]["reason"]


def test_market_data_parent_window_manifest_reports_latest_holdout_truthfully(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    first_parent = _import_fixture_slice(
        tmp_path=tmp_path / "first",
        db_path=db_path,
        import_batch_id="window-first",
        rows=slice(0, 6),
    )
    second_parent = _import_fixture_slice(
        tmp_path=tmp_path / "second",
        db_path=db_path,
        import_batch_id="window-second",
        rows=slice(6, 12),
    )
    history_artifact = assemble_market_history_slice(
        db_path=str(db_path),
        canonical_bar_set_ids=[first_parent, second_parent],
    )

    manifest = build_market_data_parent_window_manifest(
        db_path=str(db_path),
        market_data_parent_id=history_artifact["market_history_slice_id"],
    )

    assert manifest["supported_window_family"] == "runtime_latest_holdout_only"
    assert manifest["window_manifest_status"] == "ready"
    assert manifest["fold_count"] == 1
    assert manifest["folds"] == [
        {
            "fold_id": "fold_000",
            "window_family": "latest_holdout",
            "split_family": "runtime_latest_holdout",
            "train_start_ts": "2024-01-06T00:00:00Z",
            "train_end_ts_exclusive": "2024-01-07T00:00:00Z",
            "test_start_ts": "2024-01-07T00:00:00Z",
            "test_end_ts_exclusive": "2024-01-08T00:00:00Z",
            "train_row_count": 1,
            "test_row_count": 1,
        }
    ]


def test_all_market_data_parent_window_manifests_lists_known_parents(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    parent = _import_fixture_slice(
        tmp_path=tmp_path / "short",
        db_path=db_path,
        import_batch_id="window-short",
        rows=slice(0, 7),
    )

    manifests = build_all_market_data_parent_window_manifests(db_path=str(db_path))

    assert manifests == [
        {
            "market_data_parent_id": parent,
            "artifact_type": "canonical_bar_set",
            "eligible_as_of_ts_count": 0,
            "supported_window_family": "runtime_latest_holdout_only",
            "window_manifest_status": "blocked",
            "window_manifest_reason": "insufficient eligible as_of_ts dates for latest holdout; need at least 2 realized dates",
            "fold_count": 0,
            "folds": [],
        }
    ]


def test_daily_universe_eligibility_reports_deterministic_exclusion_reasons(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    parent, trading_dates = _import_universe_parent(
        tmp_path=tmp_path / "universe",
        db_path=db_path,
        import_batch_id="universe-eligibility",
    )

    rows = build_market_data_parent_daily_universe_eligibility(
        db_path=str(db_path),
        market_data_parent_id=parent,
        classification_overrides=_classification_overrides(),
    )

    assert rows[-1] == {
        "market_data_parent_id": parent,
        "artifact_type": "canonical_bar_set",
        "trading_date": trading_dates[-1].isoformat(),
        "classification_overlay_status": "configured",
        "classification_registry_hash": rows[-1]["classification_registry_hash"],
        "classification_registry_mode": "ticker_keyed_v1",
        "classification_registry_version": "2026-04-13",
        "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
        "candidate_symbol_count": 8,
        "inactive_stale_symbol_count": 0,
        "present_bar_symbol_count": 7,
        "eligible_symbol_count": 1,
        "excluded_symbol_count": 7,
        "unresolved_symbol_count": 1,
        "eligible_tickers": ["AAA"],
        "exclusion_reason_counts": {
            "anomaly_cooldown_active": 1,
            "classification_unresolved": 1,
            "close_below_5": 1,
            "insufficient_trailing_coverage": 1,
            "insufficient_trailing_median_dollar_volume": 1,
            "instrument_class_excluded_otc": 1,
            "missing_current_bar": 1,
        },
    }


def test_daily_universe_eligibility_reports_insufficient_prior_bars(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    input_dir = tmp_path / "short" / "input"
    input_dir.mkdir(parents=True)
    _write_symbol_csv(
        output_path=input_dir / "short.csv",
        rows=_build_symbol_rows(
            trading_days=_generate_trading_days(count=200),
            close=12.0,
            volume=1_500_000,
        ),
    )
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="short-universe",
    )
    parent = get_import_run_summary(str(db_path), "short-universe").canonical_bar_set_id
    assert parent is not None

    rows = build_market_data_parent_daily_universe_eligibility(
        db_path=str(db_path),
        market_data_parent_id=parent,
        classification_overrides={"SHORT": "common_stock"},
    )

    assert rows[-1]["eligible_symbol_count"] == 0
    assert rows[-1]["classification_overlay_status"] == "configured"
    assert rows[-1]["inactive_stale_symbol_count"] == 0
    assert rows[-1]["unresolved_symbol_count"] == 0
    assert rows[-1]["exclusion_reason_counts"] == {"insufficient_prior_bars": 1}


def test_market_data_parent_coverage_incidents_flags_missing_prior_eligible_symbols(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    parent, trading_dates = _import_universe_parent(
        tmp_path=tmp_path / "incidents",
        db_path=db_path,
        import_batch_id="universe-incidents",
    )

    incidents = build_market_data_parent_coverage_incidents(
        db_path=str(db_path),
        market_data_parent_id=parent,
        classification_overrides=_classification_overrides(),
    )

    assert incidents[-1] == {
        "market_data_parent_id": parent,
        "artifact_type": "canonical_bar_set",
        "trading_date": trading_dates[-1].isoformat(),
        "prior_trading_date": trading_dates[-2].isoformat(),
        "prior_day_eligible_symbol_count": 3,
        "present_today_from_prior_eligible_count": 2,
        "missing_from_prior_eligible_count": 1,
        "coverage_ratio_from_prior_eligible": 2 / 3,
        "coverage_incident_threshold": 0.9,
        "incident_status": "incident",
        "incident_day": True,
        "missing_from_prior_eligible_tickers": ["CCC"],
    }


def test_daily_universe_eligibility_uses_inclusive_20_day_stale_window_and_allows_reentry(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    trading_days = _generate_trading_days(count=30)
    input_dir = tmp_path / "stale-window" / "input"
    input_dir.mkdir(parents=True)
    _write_symbol_csv(
        output_path=input_dir / "live.csv",
        rows=_build_symbol_rows(trading_days=trading_days, close=12.0, volume=2_000_000),
    )
    _write_symbol_csv(
        output_path=input_dir / "stale.csv",
        rows=_build_symbol_rows(trading_days=trading_days[:10], close=12.0, volume=2_000_000),
    )
    _write_symbol_csv(
        output_path=input_dir / "reenter.csv",
        rows=_build_symbol_rows(
            trading_days=[*trading_days[:10], trading_days[-1]],
            close=12.0,
            volume=2_000_000,
        ),
    )
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="stale-window",
    )
    parent = get_import_run_summary(str(db_path), "stale-window").canonical_bar_set_id
    assert parent is not None

    rows = build_market_data_parent_daily_universe_eligibility(
        db_path=str(db_path),
        market_data_parent_id=parent,
        classification_overrides={
            "LIVE": "common_stock",
            "STALE": "common_stock",
            "REENTER": "common_stock",
        },
    )
    rows_by_date = {row["trading_date"]: row for row in rows}

    # Inclusive stale-window semantics: a symbol last seen 19 trading days ago
    # is still active on t, but becomes stale when the distance reaches 20.
    still_active = rows_by_date[trading_days[28].isoformat()]
    assert still_active["candidate_symbol_count"] == 3
    assert still_active["inactive_stale_symbol_count"] == 0
    assert still_active["present_bar_symbol_count"] == 1
    assert still_active["exclusion_reason_counts"] == {
        "insufficient_prior_bars": 1,
        "missing_current_bar": 2,
    }

    reentered = rows_by_date[trading_days[29].isoformat()]
    assert reentered["candidate_symbol_count"] == 2
    assert reentered["inactive_stale_symbol_count"] == 1
    assert reentered["present_bar_symbol_count"] == 2
    assert reentered["exclusion_reason_counts"] == {"insufficient_prior_bars": 2}


def test_daily_universe_eligibility_counts_unresolved_only_over_active_candidates(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    trading_days = _generate_trading_days(count=30)
    input_dir = tmp_path / "unresolved-active-scope" / "input"
    input_dir.mkdir(parents=True)
    _write_symbol_csv(
        output_path=input_dir / "active.csv",
        rows=_build_symbol_rows(trading_days=trading_days, close=12.0, volume=2_000_000),
    )
    _write_symbol_csv(
        output_path=input_dir / "dark.csv",
        rows=_build_symbol_rows(trading_days=trading_days[:10], close=12.0, volume=2_000_000),
    )
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="unresolved-active-scope",
    )
    parent = get_import_run_summary(str(db_path), "unresolved-active-scope").canonical_bar_set_id
    assert parent is not None

    rows = build_market_data_parent_daily_universe_eligibility(
        db_path=str(db_path),
        market_data_parent_id=parent,
        classification_overrides={"ACTIVE": "common_stock"},
    )

    assert rows[-1]["classification_overlay_status"] == "configured"
    assert rows[-1]["candidate_symbol_count"] == 1
    assert rows[-1]["inactive_stale_symbol_count"] == 1
    assert rows[-1]["unresolved_symbol_count"] == 0


def test_daily_universe_eligibility_prioritizes_recent_anomalies_over_derived_filters(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    trading_days = _generate_trading_days(count=270)
    input_dir = tmp_path / "anomaly-priority" / "input"
    input_dir.mkdir(parents=True)
    _write_symbol_csv(
        output_path=input_dir / "feature.csv",
        rows=_build_symbol_rows(
            trading_days=trading_days,
            close=12.0,
            volume=2_000_000,
            close_overrides={trading_days[-1]: 4.0},
            volume_overrides={trading_days[-5]: 0.0},
        ),
    )
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="anomaly-priority",
    )
    parent = get_import_run_summary(str(db_path), "anomaly-priority").canonical_bar_set_id
    assert parent is not None

    rows = build_market_data_parent_daily_universe_eligibility(
        db_path=str(db_path),
        market_data_parent_id=parent,
        classification_overrides={"FEATURE": "common_stock"},
    )

    assert rows[-1]["exclusion_reason_counts"] == {"anomaly_cooldown_active": 1}


def _import_fixture_slice(
    *,
    tmp_path: Path,
    db_path: Path,
    import_batch_id: str,
    rows: slice,
    row_overrides: dict[str, dict[str, str]] | None = None,
) -> str:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True)
    fixture_path = Path("tests/fixtures/dataset_daily_12.csv")
    output_path = input_dir / "feature.csv"
    _write_fixture_slice(
        source_path=fixture_path,
        output_path=output_path,
        rows=rows,
        row_overrides=row_overrides or {},
    )
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id=import_batch_id,
    )
    import_run_summary = get_import_run_summary(str(db_path), import_batch_id)
    assert import_run_summary.canonical_bar_set_id is not None
    return import_run_summary.canonical_bar_set_id


def _write_fixture_slice(
    *,
    source_path: Path,
    output_path: Path,
    rows: slice,
    row_overrides: dict[str, dict[str, str]],
) -> None:
    with source_path.open("r", encoding="utf-8", newline="") as handle:
        reader = list(csv.DictReader(handle))
    selected_rows = reader[rows]
    for row in selected_rows:
        for field_name, field_value in row_overrides.get(row["date"], {}).items():
            row[field_name] = field_value
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["date", "open", "high", "low", "close", "volume"])
        writer.writeheader()
        writer.writerows(selected_rows)


def _feature_semantic_rows(db_path: str, feature_set_id: str) -> list[tuple[str, str, str, str]]:
    return [
        (row.ticker, row.timeframe, row.as_of_ts, f"{row.return_5:.10f}")
        for row in list_feature_set_artifact_rows(db_path, feature_set_id)
    ]


def _label_semantic_rows(db_path: str, label_set_id: str) -> list[tuple[str, str, str, str]]:
    return [
        (row.ticker, row.timeframe, row.as_of_ts, f"{row.forward_return_5:.10f}")
        for row in list_label_set_artifact_rows(db_path, label_set_id)
    ]


def _import_universe_parent(
    *,
    tmp_path: Path,
    db_path: Path,
    import_batch_id: str,
) -> tuple[str, list[date]]:
    trading_days = _generate_trading_days(count=270)
    last_day = trading_days[-1]
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True)
    symbol_rows = {
        "aaa.csv": _build_symbol_rows(trading_days=trading_days, close=12.0, volume=2_000_000),
        "bbb.csv": _build_symbol_rows(
            trading_days=trading_days,
            close=12.0,
            volume=2_000_000,
            close_overrides={last_day: 4.0},
        ),
        "ccc.csv": _build_symbol_rows(
            trading_days=trading_days[:-1],
            close=12.0,
            volume=2_000_000,
        ),
        "ddd.csv": _build_symbol_rows(trading_days=trading_days, close=12.0, volume=2_000_000),
        "otc.csv": _build_symbol_rows(trading_days=trading_days, close=12.0, volume=2_000_000),
        "liq.csv": _build_symbol_rows(trading_days=trading_days, close=12.0, volume=200_000),
        "gap.csv": _build_symbol_rows(
            trading_days=[day for index, day in enumerate(trading_days) if index not in set(range(40, 57))],
            close=12.0,
            volume=2_000_000,
        ),
        "anom.csv": _build_symbol_rows(
            trading_days=trading_days,
            close=12.0,
            volume=2_000_000,
            volume_overrides={trading_days[-5]: 0.0},
        ),
    }
    for filename, rows in symbol_rows.items():
        _write_symbol_csv(output_path=input_dir / filename, rows=rows)
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id=import_batch_id,
    )
    parent = get_import_run_summary(str(db_path), import_batch_id).canonical_bar_set_id
    assert parent is not None
    return parent, trading_days


def _classification_overrides() -> dict[str, str]:
    return {
        "AAA": "common_stock",
        "BBB": "common_stock",
        "CCC": "common_stock",
        "LIQ": "common_stock",
        "GAP": "common_stock",
        "ANOM": "common_stock",
        "OTC": "otc",
    }


def _generate_trading_days(*, count: int, start_date: date = date(2023, 1, 3)) -> list[date]:
    trading_days: list[date] = []
    current = start_date
    while len(trading_days) < count:
        if is_trading_day(current):
            trading_days.append(current)
        current += timedelta(days=1)
    return trading_days


def _build_symbol_rows(
    *,
    trading_days: list[date],
    close: float,
    volume: float,
    close_overrides: dict[date, float] | None = None,
    volume_overrides: dict[date, float] | None = None,
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    close_overrides = close_overrides or {}
    volume_overrides = volume_overrides or {}
    for trade_date in trading_days:
        close_value = close_overrides.get(trade_date, close)
        volume_value = volume_overrides.get(trade_date, volume)
        rows.append(
            {
                "date": trade_date.isoformat(),
                "open": f"{close_value:.2f}",
                "high": f"{close_value + 1.0:.2f}",
                "low": f"{close_value - 1.0:.2f}",
                "close": f"{close_value:.2f}",
                "volume": f"{volume_value:.0f}",
            }
        )
    return rows


def _write_symbol_csv(*, output_path: Path, rows: list[dict[str, str]]) -> None:
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["date", "open", "high", "low", "close", "volume"])
        writer.writeheader()
        writer.writerows(rows)
