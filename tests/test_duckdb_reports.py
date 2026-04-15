from __future__ import annotations

from pathlib import Path
from shutil import copy

import app.market_data.inspection as inspection_module
from app.backtesting import run_backtest_pipeline
from app.duckdb_support import list_duckdb_reports, run_duckdb_report
from app.market_data.truth_constants import CLASSIFICATION_TRUTH_STATUS


def test_list_duckdb_reports_returns_expected_presets() -> None:
    assert list_duckdb_reports() == (
        "artifact_feature_manifests",
        "artifact_prediction_rows",
        "artifact_simulation_fills",
        "feature_label_coverage",
        "import_quality",
        "market_data_classification_registry_summary",
        "market_data_cost_scaffold",
        "market_data_coverage_incidents",
        "market_data_daily_universe_eligibility",
        "market_data_parent_ml_strategy_promotion_readiness",
        "market_data_parent_promotion_readiness",
        "market_data_parent_truth",
        "market_data_parent_window_manifests",
        "market_data_snapshot_status",
        "ml_strategy_benchmark_comparison",
        "ml_strategy_cost_sensitivity",
        "ml_strategy_latest_holdout_summary",
        "ml_strategy_promotion_summary",
        "ml_strategy_rebalance_summary",
        "ml_strategy_turnover_summary",
        "ml_strategy_walk_forward_summary",
        "prediction_coverage",
        "rule_baseline_benchmark_comparison",
        "rule_baseline_cost_sensitivity",
        "rule_baseline_fold_metrics",
        "rule_baseline_promotion_summary",
        "rule_baseline_rebalance_summary",
        "rule_baseline_turnover_summary",
        "rule_baseline_walk_forward_summary",
        "rule_strategy_benchmark_comparison",
        "rule_strategy_cost_sensitivity",
        "rule_strategy_fold_metrics",
        "rule_strategy_promotion_summary",
        "rule_strategy_rebalance_summary",
        "rule_strategy_regime_summary",
        "rule_strategy_turnover_policy_summary",
        "rule_strategy_turnover_summary",
        "rule_strategy_walk_forward_summary",
        "simulation_summary",
    )


def test_run_duckdb_reports_returns_rows_for_real_pipeline_db(tmp_path: Path, monkeypatch) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    copy("tests/fixtures/dataset_daily_12.csv", input_dir / "feature.csv")
    db_path = tmp_path / "stock_data.sqlite3"
    monkeypatch.setattr(inspection_module, "DEFAULT_MARKET_SNAPSHOT_ROOT", str(tmp_path / "snapshots"))
    result = run_backtest_pipeline(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="duckdb-report-test-001",
    )

    import_rows = run_duckdb_report(db_path=str(db_path), report_name="import_quality")
    coverage_rows = run_duckdb_report(db_path=str(db_path), report_name="feature_label_coverage")
    prediction_rows = run_duckdb_report(db_path=str(db_path), report_name="prediction_coverage")
    simulation_rows = run_duckdb_report(db_path=str(db_path), report_name="simulation_summary")
    artifact_feature_rows = run_duckdb_report(db_path=str(db_path), report_name="artifact_feature_manifests")
    artifact_prediction_rows = run_duckdb_report(db_path=str(db_path), report_name="artifact_prediction_rows")
    artifact_fill_rows = run_duckdb_report(db_path=str(db_path), report_name="artifact_simulation_fills")
    market_cost_rows = run_duckdb_report(db_path=str(db_path), report_name="market_data_cost_scaffold")
    market_classification_rows = run_duckdb_report(db_path=str(db_path), report_name="market_data_classification_registry_summary")
    market_coverage_incident_rows = run_duckdb_report(db_path=str(db_path), report_name="market_data_coverage_incidents")
    market_daily_universe_rows = run_duckdb_report(db_path=str(db_path), report_name="market_data_daily_universe_eligibility")
    market_ml_promotion_readiness_rows = run_duckdb_report(db_path=str(db_path), report_name="market_data_parent_ml_strategy_promotion_readiness")
    market_promotion_readiness_rows = run_duckdb_report(db_path=str(db_path), report_name="market_data_parent_promotion_readiness")
    market_parent_truth_rows = run_duckdb_report(db_path=str(db_path), report_name="market_data_parent_truth")
    market_parent_window_rows = run_duckdb_report(db_path=str(db_path), report_name="market_data_parent_window_manifests")
    market_snapshot_status_rows = run_duckdb_report(db_path=str(db_path), report_name="market_data_snapshot_status")
    ml_rebalance_rows = run_duckdb_report(db_path=str(db_path), report_name="ml_strategy_rebalance_summary")
    ml_promotion_rows = run_duckdb_report(db_path=str(db_path), report_name="ml_strategy_promotion_summary")
    ml_turnover_rows = run_duckdb_report(db_path=str(db_path), report_name="ml_strategy_turnover_summary")
    rule_strategy_regime_rows = run_duckdb_report(db_path=str(db_path), report_name="rule_strategy_regime_summary")
    rule_strategy_turnover_policy_rows = run_duckdb_report(db_path=str(db_path), report_name="rule_strategy_turnover_policy_summary")

    assert ml_rebalance_rows == []
    assert ml_promotion_rows == []
    assert ml_turnover_rows == []
    assert rule_strategy_regime_rows == []
    assert rule_strategy_turnover_policy_rows == []

    assert import_rows[0]["import_batch_id"] == "duckdb-report-test-001"
    assert import_rows[0]["rows_inserted"] == 12

    assert coverage_rows[0]["feature_row_count"] == 7
    assert coverage_rows[0]["label_row_count"] == 7
    assert coverage_rows[0]["dataset_row_count"] == 2
    assert coverage_rows[0]["dataset_build_id"] == result["dataset_build"]["dataset_build_id"]

    assert prediction_rows == [
        {
            "dataset_build_id": result["dataset_build"]["dataset_build_id"],
            "excluded_membership_count_total": 0,
            "fold_id": "fold_000",
            "max_as_of_ts": "2024-01-07T00:00:00Z",
            "min_as_of_ts": "2024-01-07T00:00:00Z",
            "model_artifact_id": result["model_artifact"]["model_artifact_id"],
            "prediction_artifact_id": result["prediction_artifact"]["prediction_artifact_id"],
            "row_count_for_fold_split": 1,
            "row_count_total": 1,
            "split_name": "test",
        }
    ]

    assert simulation_rows[0]["simulation_run_id"] == result["simulation_run"]["simulation_run_id"]
    assert simulation_rows[0]["ending_equity"] == result["simulation_metrics"]["ending_equity"]
    assert simulation_rows[0]["total_return"] == result["simulation_metrics"]["total_return"]

    assert artifact_feature_rows == [
        {
            "build_completed_at": artifact_feature_rows[0]["build_completed_at"],
            "canonical_bar_set_id": result["feature_set"]["canonical_bar_set_id"],
            "emitted_row_count": 7,
            "excluded_row_count_total": 5,
            "feature_set_id": result["feature_set"]["feature_set_id"],
            "source_observation_count": 12,
            "timeframe": "1d",
        }
    ]
    assert artifact_prediction_rows == [
        {
            "fold_id": "fold_000",
            "max_as_of_ts": "2024-01-07T00:00:00Z",
            "max_prediction_available_ts": "2024-01-07T00:00:00Z",
            "min_as_of_ts": "2024-01-07T00:00:00Z",
            "min_prediction_available_ts": "2024-01-07T00:00:00Z",
            "prediction_artifact_id": result["prediction_artifact"]["prediction_artifact_id"],
            "row_count": 1,
            "split_name": "test",
        }
    ]
    assert artifact_fill_rows == [
        {
            "fill_count": 2,
            "first_fill_ts": "2024-01-08T00:00:00Z",
            "last_fill_ts": "2024-01-12T00:00:00Z",
            "ticker": "FEATURE",
            "timeframe": "1d",
            "total_fill_notional": 22727.272727272728,
        }
    ]
    assert market_parent_truth_rows == [
        {
            "adjusted_price_status": "raw_only_blocked",
            "adjusted_metadata_status": "blocked",
            "adjusted_observed_check_failure_count": 0,
            "adjusted_observed_check_row_count": 0,
            "adjusted_observed_consistency_status": "not_checked",
            "adjusted_verification_reason": "raw_price_basis",
            "adjusted_verification_status": "blocked",
            "adjustment_input_field": "none",
            "adjustment_source_semantics": "none_raw",
            "artifact_type": "canonical_bar_set",
            "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
            "duplicate_conflict_count": 0,
            "duplicate_identical_count": 0,
            "market_data_parent_id": result["import_run"]["canonical_bar_set_id"],
            "non_positive_price_row_count": 0,
            "ohlcv_invalid_row_count": 0,
            "ohlcv_valid_row_count": 12,
            "price_basis": "raw",
            "row_count": 12,
            "timeframe": "1d",
            "trading_date_count": 12,
            "trading_date_end": "2024-01-12",
            "trading_date_start": "2024-01-01",
            "ts_convention": "bar_end",
            "ts_timezone": "UTC",
            "volume_adjustment_rule": "none",
            "zero_volume_row_count": 0,
        }
    ]
    assert market_ml_promotion_readiness_rows[0]["market_data_parent_id"] == result["import_run"]["canonical_bar_set_id"]
    assert market_ml_promotion_readiness_rows[0]["ml_strategy_variant"] == "ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1"
    assert market_ml_promotion_readiness_rows[0]["promotion_lane_role"] == "bridge"
    assert market_ml_promotion_readiness_rows[0]["promotion_lane_role_resolution"] == "registry_derived"
    assert market_ml_promotion_readiness_rows[0]["promotion_endpoint_selectable"] is False
    assert market_ml_promotion_readiness_rows[0]["promotion_readiness_status"] == "not_promotion_ready"
    assert market_ml_promotion_readiness_rows[0]["promotion_blocker_families"] == [
        "research_validity_blocked",
        "evaluation_truth_blocked",
        "market_data_truth_blocked",
        "benchmark_actionability_blocked",
    ]
    assert market_ml_promotion_readiness_rows[0]["promotion_blockers_by_family"]["research_validity_blocked"] == [
        "bridge_variant_not_monthly_research_validated",
        "target_horizon_not_monthly_aligned",
    ]
    assert market_ml_promotion_readiness_rows[0]["promotion_blockers_by_family"]["evaluation_truth_blocked"] == [
        "evaluation_family_latest_holdout_only"
    ]
    assert market_ml_promotion_readiness_rows[0]["promotion_blockers_by_family"]["market_data_truth_blocked"] == ["raw_price_basis"]
    assert market_ml_promotion_readiness_rows[0]["benchmark_actionability_status"] == "blocked"
    assert market_ml_promotion_readiness_rows[0]["benchmark_actionability_reason"] in {
        "benchmark_missing_decision_bar",
        "benchmark_missing_next_action_bar",
    }
    assert market_ml_promotion_readiness_rows[0]["provenance_resolution"] == "explicit"
    assert market_classification_rows == [
        {
            "benchmark_etf_symbols": ["DIA", "IWM", "QQQ", "SPY"],
            "classification_registry_hash": market_classification_rows[0]["classification_registry_hash"],
            "classification_registry_mode": "ticker_keyed_v1",
            "classification_registry_version": "2026-04-13",
            "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
            "instrument_class_counts": {"benchmark_etf": 4},
        }
    ]
    assert market_parent_window_rows == [
        {
            "artifact_type": "canonical_bar_set",
            "eligible_as_of_ts_count": 2,
            "fold_count": 1,
            "folds": [
                {
                    "fold_id": "fold_000",
                    "split_family": "runtime_latest_holdout",
                    "test_end_ts_exclusive": "2024-01-08T00:00:00Z",
                    "test_row_count": 1,
                    "test_start_ts": "2024-01-07T00:00:00Z",
                    "train_end_ts_exclusive": "2024-01-07T00:00:00Z",
                    "train_row_count": 1,
                    "train_start_ts": "2024-01-06T00:00:00Z",
                    "window_family": "latest_holdout",
                }
            ],
            "market_data_parent_id": result["import_run"]["canonical_bar_set_id"],
            "supported_window_family": "runtime_latest_holdout_only",
            "window_manifest_reason": None,
            "window_manifest_status": "ready",
        }
    ]
    assert market_daily_universe_rows[0] == {
        "artifact_type": "canonical_bar_set",
        "classification_overlay_status": "configured",
        "classification_registry_hash": market_daily_universe_rows[0]["classification_registry_hash"],
        "classification_registry_mode": "ticker_keyed_v1",
        "classification_registry_version": "2026-04-13",
        "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
        "candidate_symbol_count": 1,
        "eligible_symbol_count": 0,
        "eligible_tickers": [],
        "excluded_symbol_count": 1,
        "exclusion_reason_counts": {"classification_unresolved": 1},
        "inactive_stale_symbol_count": 0,
        "market_data_parent_id": result["import_run"]["canonical_bar_set_id"],
        "present_bar_symbol_count": 1,
        "trading_date": "2024-01-02",
        "unresolved_symbol_count": 1,
    }
    assert market_daily_universe_rows[-1]["trading_date"] == "2024-01-12"
    assert len(market_daily_universe_rows) == 9

    assert market_coverage_incident_rows[0] == {
        "artifact_type": "canonical_bar_set",
        "coverage_incident_threshold": 0.9,
        "coverage_ratio_from_prior_eligible": None,
        "incident_day": False,
        "incident_status": "not_applicable",
        "market_data_parent_id": result["import_run"]["canonical_bar_set_id"],
        "missing_from_prior_eligible_count": 0,
        "missing_from_prior_eligible_tickers": [],
        "present_today_from_prior_eligible_count": 0,
        "prior_day_eligible_symbol_count": 0,
        "prior_trading_date": None,
        "trading_date": "2024-01-02",
    }
    assert all(row["incident_status"] == "not_applicable" for row in market_coverage_incident_rows)

    assert [row["scenario_name"] for row in market_cost_rows] == ["low", "baseline", "stress"]
    assert all(row["cost_scaffold_status"] == "provisional_not_applied_to_simulation" for row in market_cost_rows)
    assert all(row["classification_overlay_status"] == "configured" for row in market_cost_rows)
    assert all(row["classification_registry_mode"] == "ticker_keyed_v1" for row in market_cost_rows)
    assert all(row["eligible_symbol_day_count"] == 0 for row in market_cost_rows)
    assert all(row["unresolved_symbol_count"] == 1 for row in market_cost_rows)
    assert all(row["eligible_trailing_median_dollar_volume_60_min"] is None for row in market_cost_rows)
    assert all(row["eligible_trailing_median_dollar_volume_60_median"] is None for row in market_cost_rows)
    assert all(row["eligible_trailing_median_dollar_volume_60_max"] is None for row in market_cost_rows)
    assert all(row["classification_truth_status"] == CLASSIFICATION_TRUTH_STATUS for row in market_cost_rows)

    assert market_promotion_readiness_rows
    assert all(row["promotion_readiness_status"] == "blocked" for row in market_promotion_readiness_rows)
    assert all(row["promotion_lane_role"] == "promotion_candidate_in_principle" for row in market_promotion_readiness_rows)
    assert all(row["promotion_lane_role_resolution"] == "registry_derived" for row in market_promotion_readiness_rows)
    assert all(row["promotion_endpoint_selectable"] is True for row in market_promotion_readiness_rows)
    assert all("raw_price_basis" in row["promotion_blockers"] for row in market_promotion_readiness_rows)

    assert market_snapshot_status_rows == [
        {
            "artifact_type": "market_snapshot_status",
            "current_snapshot_state": {
                "completed_import_runs": 1,
                "latest_completed_at": market_snapshot_status_rows[0]["current_snapshot_state"]["latest_completed_at"],
                "latest_completed_import_batch_id": "duckdb-report-test-001",
                "price_bars_row_count": 12,
            },
            "issues": [],
            "latest_pointer_path": str((tmp_path / "snapshots" / "latest.json").resolve()),
            "market_snapshot_id": None,
            "pointed_snapshot_state": None,
            "snapshot_dir": None,
            "snapshot_root": str((tmp_path / "snapshots").resolve()),
            "snapshot_status": "missing",
        }
    ]
