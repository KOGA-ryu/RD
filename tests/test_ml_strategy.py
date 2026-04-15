from __future__ import annotations

import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.dataset_builder import (
    get_dataset_build_summary,
    get_dataset_fold_memberships,
    get_default_ml_strategy_dataset_spec,
    materialize_dataset_build,
)
from app.duckdb_support import run_duckdb_report
from app.feature_store import get_default_ml_strategy_feature_spec, materialize_feature_set
from app.label_store import get_default_ml_strategy_label_spec, list_label_set_artifact_rows, materialize_label_set
from app.market_data import get_import_run_summary, run_import
from app.market_data.market_calendar import is_trading_day
from app.market_data.truth_constants import CLASSIFICATION_TRUTH_STATUS
from app.ml_pipeline import run_ml_strategy, run_ml_strategy_promotion_eval
from app.ml_strategy_registry import (
    ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_VARIANT,
)
from app.predictions import list_prediction_artifact_rows, run_prediction
from app.predictions.materialize import (
    _build_ml_strategy_decision_coverage_rows,
    _resolve_month_end_decision_ts_values,
)
from app.simulation import get_default_ml_strategy_simulation_spec, run_simulation
from app.training import run_training


def test_run_ml_strategy_materializes_monthly_bridge_with_explicit_truth(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=25,
        trading_day_count=320,
    )

    result = run_ml_strategy(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
    )

    prediction_artifact = result["prediction_artifact"]
    simulation_run = result["simulation_run"]
    prediction_rows = list_prediction_artifact_rows(str(db_path), prediction_artifact["prediction_artifact_id"])
    month_end_decision_ts_values = _resolve_month_end_decision_ts_values(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
    )
    rebalance_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="ml_strategy_rebalance_summary",
    )
    promotion_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="ml_strategy_promotion_summary",
    )
    parent_promotion_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="market_data_parent_ml_strategy_promotion_readiness",
    )

    assert prediction_artifact["prediction_source_family"] == "trained_model"
    assert prediction_artifact["ml_strategy_variant"] == "ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1"
    assert prediction_artifact["ml_score_usage_semantics"] == "monthly_cross_sectional_ranking_only"
    assert prediction_artifact["missing_prediction_policy"] == "exclude_and_count"
    assert prediction_artifact["temporal_evaluation_mode"] == "latest_holdout_single_fold_only"
    assert prediction_artifact["promotion_readiness_status"] == "not_promotion_ready"
    assert prediction_artifact["promotion_lane_role"] == "bridge"
    assert prediction_artifact["promotion_lane_role_resolution"] == "explicit"
    assert prediction_artifact["strategy_validity_truth"] == "harness_compatibility_only_not_monthly_research_validated"
    assert prediction_artifact["label_formula_family"] == "forward_return_5_simple_return"
    assert prediction_artifact["target_horizon_bars"] == 5
    assert prediction_artifact["target_alignment_truth"] == "bridge_only_not_monthly_aligned"
    assert prediction_artifact["evaluation_family"] == "latest_holdout_single_fold_only"
    assert prediction_artifact["valuation_convention"] == "close_mark_to_market"
    assert prediction_artifact["provenance_resolution"] == "explicit"
    assert prediction_artifact["promotion_blocker_families"] == [
        "research_validity_blocked",
        "evaluation_truth_blocked",
        "market_data_truth_blocked",
    ]
    assert prediction_artifact["promotion_blockers_by_family"] == {
        "research_validity_blocked": [
            "bridge_variant_not_monthly_research_validated",
            "target_horizon_not_monthly_aligned",
        ],
        "evaluation_truth_blocked": ["evaluation_family_latest_holdout_only"],
        "market_data_truth_blocked": ["raw_price_basis"],
    }
    assert prediction_artifact["benchmark_actionability_status"] == "ready"
    assert prediction_artifact["benchmark_actionability_reason"] is None
    assert prediction_rows
    assert all(row.fold_id == "fold_000" and row.split_name == "test" for row in prediction_rows)
    assert all(row.decision_ts == row.as_of_ts for row in prediction_rows)
    assert {row.decision_ts for row in prediction_rows}.issubset(month_end_decision_ts_values)

    assert simulation_run["prediction_source_family"] == "trained_model"
    assert simulation_run["ml_strategy_variant"] == "ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1"
    assert simulation_run["temporal_evaluation_mode"] == "latest_holdout_single_fold_only"
    assert simulation_run["promotion_readiness_status"] == "not_promotion_ready"
    assert simulation_run["promotion_lane_role"] == "bridge"
    assert simulation_run["promotion_lane_role_resolution"] == "explicit"
    assert simulation_run["strategy_validity_truth"] == "harness_compatibility_only_not_monthly_research_validated"
    assert simulation_run["label_formula_family"] == "forward_return_5_simple_return"
    assert simulation_run["target_horizon_bars"] == 5
    assert simulation_run["target_alignment_truth"] == "bridge_only_not_monthly_aligned"
    assert simulation_run["evaluation_family"] == "latest_holdout_single_fold_only"
    assert simulation_run["valuation_convention"] == "close_mark_to_market"
    assert simulation_run["provenance_resolution"] == "explicit"
    assert simulation_run["benchmark_actionability_status"] == "ready"
    assert simulation_run["benchmark_actionability_reason"] is None

    assert rebalance_rows
    assert all(row["ml_strategy_variant"] == "ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1" for row in rebalance_rows)
    assert all(row["strategy_validity_truth"] == "harness_compatibility_only_not_monthly_research_validated" for row in rebalance_rows)
    assert all(row["missing_prediction_policy"] == "exclude_and_count" for row in rebalance_rows)
    assert all(row["provenance_resolution"] == "explicit" for row in rebalance_rows)
    assert promotion_rows
    assert promotion_rows[0]["promotion_readiness_status"] == "not_promotion_ready"
    assert promotion_rows[0]["promotion_lane_role"] == "bridge"
    assert promotion_rows[0]["promotion_lane_role_resolution"] == "explicit"
    assert promotion_rows[0]["promotion_endpoint_selectable"] is False
    assert promotion_rows[0]["promotion_blocker_families"] == [
        "research_validity_blocked",
        "evaluation_truth_blocked",
        "market_data_truth_blocked",
    ]
    assert parent_promotion_rows
    bridge_parent_rows = [
        row for row in parent_promotion_rows
        if row["market_data_parent_id"] == market_data_parent_id
    ]
    assert bridge_parent_rows[0]["promotion_readiness_status"] == "not_promotion_ready"
    assert bridge_parent_rows[0]["promotion_lane_role"] == "bridge"
    assert bridge_parent_rows[0]["promotion_lane_role_resolution"] == "registry_derived"
    assert bridge_parent_rows[0]["promotion_endpoint_selectable"] is False
    assert result["model_prediction_artifact"]["promotion_lane_role"] is None
    assert result["model_prediction_artifact"]["promotion_lane_role_resolution"] is None


def test_ml_strategy_simulation_rejects_generic_trained_model_prediction_artifact(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_generic_prediction_parent(tmp_path)
    ml_strategy_spec = get_default_ml_strategy_simulation_spec()

    with pytest.raises(ValueError, match="ml strategy variant"):
        run_simulation(
            db_path=str(db_path),
            prediction_artifact_id=prediction_artifact_id,
            simulation_spec_id=ml_strategy_spec.simulation_spec_id,
        )


def test_ordinary_daily_model_prediction_artifact_does_not_serialize_strategy_role_fields(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=25,
        trading_day_count=320,
    )

    result = run_ml_strategy(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
    )

    ordinary_prediction_artifact = result["model_prediction_artifact"]
    ordinary_manifest_path = (
        Path(db_path).parent
        / "prediction_artifacts"
        / "prediction_artifacts"
        / ordinary_prediction_artifact["prediction_artifact_id"]
        / "manifest.json"
    )
    ordinary_manifest = json.loads(ordinary_manifest_path.read_text(encoding="utf-8"))

    assert ordinary_prediction_artifact["prediction_stage_family"] == "ordinary_model_scoring"
    assert ordinary_prediction_artifact["prediction_artifact_role"] == "ordinary_model_output"
    assert ordinary_prediction_artifact["promotion_lane_role"] is None
    assert ordinary_prediction_artifact["promotion_lane_role_resolution"] is None
    assert "promotion_lane_role" not in ordinary_manifest
    assert "promotion_lane_role_resolution" not in ordinary_manifest
    assert "promotion_endpoint_selectable" not in ordinary_manifest


def test_ml_strategy_simulation_rejects_unresolved_ml_hardening_provenance(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=25,
        trading_day_count=320,
    )
    result = run_ml_strategy(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
    )
    prediction_artifact_id = result["prediction_artifact"]["prediction_artifact_id"]
    manifest_path = (
        Path(db_path).parent
        / "prediction_artifacts"
        / "prediction_artifacts"
        / prediction_artifact_id
        / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.pop("label_formula_family", None)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(ValueError, match="label formula family|ml hardening provenance is unresolved"):
        run_simulation(
            db_path=str(db_path),
            prediction_artifact_id=prediction_artifact_id,
            simulation_spec_id=get_default_ml_strategy_simulation_spec().simulation_spec_id,
        )


def test_ml_strategy_simulation_rejects_benchmark_truth_mismatch(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=25,
        trading_day_count=320,
    )
    result = run_ml_strategy(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
    )
    prediction_artifact_id = result["prediction_artifact"]["prediction_artifact_id"]
    manifest_path = (
        Path(db_path).parent
        / "prediction_artifacts"
        / "prediction_artifacts"
        / prediction_artifact_id
        / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["benchmark_actionability_status"] = "blocked"
    manifest["benchmark_actionability_reason"] = "benchmark_anchor_mismatch"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(ValueError, match="benchmark actionability status|benchmark actionability reason"):
        run_simulation(
            db_path=str(db_path),
            prediction_artifact_id=prediction_artifact_id,
            simulation_spec_id=get_default_ml_strategy_simulation_spec().simulation_spec_id,
        )


def test_ml_strategy_simulation_rejects_missing_classification_truth(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=20,
        trading_day_count=420,
        include_adj_close=True,
    )
    result = run_ml_strategy(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
        ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    )
    prediction_artifact_id = result["prediction_artifact"]["prediction_artifact_id"]
    manifest_path = (
        Path(db_path).parent
        / "prediction_artifacts"
        / "prediction_artifacts"
        / prediction_artifact_id
        / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.pop("classification_truth_status", None)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(ValueError, match="classification truth status does not satisfy ml strategy simulation requirements"):
        run_simulation(
            db_path=str(db_path),
            prediction_artifact_id=prediction_artifact_id,
            simulation_spec_id=get_default_ml_strategy_simulation_spec(
                ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
            ).simulation_spec_id,
        )


def test_ml_strategy_simulation_rejects_wrong_classification_truth(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=20,
        trading_day_count=420,
        include_adj_close=True,
    )
    result = run_ml_strategy(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
        ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    )
    prediction_artifact_id = result["prediction_artifact"]["prediction_artifact_id"]
    manifest_path = (
        Path(db_path).parent
        / "prediction_artifacts"
        / "prediction_artifacts"
        / prediction_artifact_id
        / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["classification_truth_status"] = "forced_test_bad_status"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(ValueError, match="classification truth status does not satisfy ml strategy simulation requirements"):
        run_simulation(
            db_path=str(db_path),
            prediction_artifact_id=prediction_artifact_id,
            simulation_spec_id=get_default_ml_strategy_simulation_spec(
                ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
            ).simulation_spec_id,
        )


def test_ml_strategy_decision_coverage_counts_missing_predictions(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, stock_tickers = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=3,
        trading_day_count=420,
    )
    feature_artifact = materialize_feature_set(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
    )
    label_artifact = materialize_label_set(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
    )
    dataset_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
        split_strategy="latest_holdout",
    )
    dataset_build_summary = get_dataset_build_summary(str(db_path), dataset_artifact["dataset_build_id"])
    month_end_decision_ts_values = sorted(
        ts
        for ts in _resolve_month_end_decision_ts_values(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
        )
        if any(
            window["start_ts"] <= ts < window["end_ts"]
            for window in dataset_build_summary.split_config.payload["fold_definition_payload"]["folds"][0]["splits"]["test"]
        )
    )
    assert month_end_decision_ts_values
    decision_ts = month_end_decision_ts_values[0]

    coverage_rows = _build_ml_strategy_decision_coverage_rows(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        dataset_build_summary=dataset_build_summary,
        semantic_row_payloads=[
            {
                "ticker": stock_tickers[0],
                "timeframe": "1d",
                "decision_ts": decision_ts,
            },
            {
                "ticker": stock_tickers[1],
                "timeframe": "1d",
                "decision_ts": decision_ts,
            },
        ],
        classification_registry_path=str(registry_path),
        classification_overrides=None,
    )

    assert coverage_rows == [
        {
            "decision_ts": decision_ts,
            "eligible_symbol_count": 3,
            "predicted_symbol_count": 2,
            "missing_prediction_symbol_count": 1,
            "projected_owner_row_count": 2,
            "eligible_candidate_pair_count": 3,
            "missing_label_candidate_pair_count": 0,
            "missing_fold_local_prediction_pair_count": 1,
            "duplicate_candidate_pair_count_resolved_by_owner_rule": 0,
        }
    ]


def test_run_ml_strategy_promotion_eval_materializes_walk_forward_projection(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=12,
        trading_day_count=1320,
        include_adj_close=True,
    )

    result = run_ml_strategy_promotion_eval(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
    )

    prediction_artifact = result["prediction_artifact"]
    simulation_run = result["simulation_run"]
    prediction_rows = list_prediction_artifact_rows(str(db_path), prediction_artifact["prediction_artifact_id"])
    walk_forward_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="ml_strategy_walk_forward_summary",
    )

    assert result["ml_strategy_variant"] == ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
    assert result["candidate_fold_count"] >= result["realized_fold_count"] > 0
    assert len(result["source_prediction_artifact_ids"]) == result["realized_fold_count"]
    assert prediction_artifact["temporal_evaluation_mode"] == "rolling_walk_forward_36m_train_12m_test_1m"
    assert prediction_artifact["ml_strategy_variant"] == ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
    assert prediction_artifact["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert prediction_artifact["promotion_lane_role_resolution"] == "explicit"
    assert prediction_artifact["target_alignment_truth"] == "action_aligned_monthly_rebalance_exact"
    assert prediction_artifact["evaluation_family"] == "rolling_walk_forward_36m_train_12m_test_1m"
    assert prediction_artifact["promotion_readiness_status"] == "blocked"
    assert prediction_artifact["prediction_artifact_role"] == "strategy_month_end_projection"
    assert prediction_artifact["source_prediction_artifact_ids"] == tuple(result["source_prediction_artifact_ids"])
    assert simulation_run["temporal_evaluation_mode"] == "rolling_walk_forward_36m_train_12m_test_1m"
    assert simulation_run["promotion_readiness_status"] == "blocked"
    assert simulation_run["benchmark_actionability_status"] == "ready"
    assert prediction_rows
    assert all(row.source_fold_id is not None for row in prediction_rows)
    assert all(row.source_training_run_id is not None for row in prediction_rows)
    assert all(row.source_prediction_artifact_id in result["source_prediction_artifact_ids"] for row in prediction_rows)
    assert len({(row.ticker, row.decision_ts) for row in prediction_rows}) == len(prediction_rows)
    assert walk_forward_rows
    matching_rows = [
        row for row in walk_forward_rows if row["simulation_run_id"] == simulation_run["simulation_run_id"]
    ]
    assert matching_rows
    assert matching_rows[0]["realized_fold_count"] == result["realized_fold_count"]
    assert matching_rows[0]["projected_owner_row_count_total"] > 0


def test_run_ml_strategy_materializes_exact_action_aligned_candidate(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=20,
        trading_day_count=420,
        include_adj_close=True,
    )

    result = run_ml_strategy(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
        ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    )

    label_set = result["label_set"]
    prediction_artifact = result["prediction_artifact"]
    simulation_run = result["simulation_run"]
    promotion_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="ml_strategy_promotion_summary",
    )

    assert label_set["label_column_list"] == ("action_hold_monthly_return",)
    label_rows = list_label_set_artifact_rows(str(db_path), label_set["label_set_id"])
    assert any(row.action_hold_monthly_return is not None for row in label_rows)
    assert prediction_artifact["ml_strategy_variant"] == ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
    assert prediction_artifact["label_formula_family"] == "next_open_to_next_rebalance_open_simple_return"
    assert prediction_artifact["target_horizon_family"] == "monthly_rebalance_action_aligned"
    assert prediction_artifact["target_alignment_truth"] == "action_aligned_monthly_rebalance_exact"
    assert prediction_artifact["strategy_validity_truth"] == "action_aligned_monthly_candidate"
    assert prediction_artifact["promotion_readiness_status"] == "blocked"
    assert prediction_artifact["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert prediction_artifact["promotion_lane_role_resolution"] == "explicit"
    assert prediction_artifact["benchmark_actionability_status"] == "ready"
    assert prediction_artifact["provenance_resolution"] == "explicit"
    assert simulation_run["ml_strategy_variant"] == ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
    assert simulation_run["target_horizon_family"] == "monthly_rebalance_action_aligned"
    assert simulation_run["target_alignment_truth"] == "action_aligned_monthly_rebalance_exact"
    assert simulation_run["promotion_readiness_status"] == "blocked"
    assert simulation_run["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert simulation_run["promotion_lane_role_resolution"] == "explicit"
    assert simulation_run["benchmark_actionability_status"] == "ready"
    assert promotion_rows
    exact_rows = [row for row in promotion_rows if row["ml_strategy_variant"] == ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT]
    assert exact_rows
    assert exact_rows[0]["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert exact_rows[0]["promotion_lane_role_resolution"] == "explicit"
    assert exact_rows[0]["promotion_endpoint_selectable"] is True
    assert exact_rows[0]["target_alignment_truth"] == "action_aligned_monthly_rebalance_exact"
    assert exact_rows[0]["classification_truth_status"] == CLASSIFICATION_TRUTH_STATUS


def test_action_aligned_monthly_labels_require_adjusted_open_provenance(tmp_path: Path) -> None:
    db_path, market_data_parent_id, _, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=10,
        trading_day_count=420,
        include_adj_close=True,
    )
    manifest_path = (
        Path(db_path).parent
        / "market_data_artifacts"
        / "canonical_bar_sets"
        / market_data_parent_id.removeprefix("cbs_")
        / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["adjusted_open_provenance_status"] = "blocked"
    manifest["adjusted_open_provenance_reason"] = "forced_test_block"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(ValueError, match="adjusted_open_provenance_status=verified"):
        materialize_label_set(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
            label_spec_id=get_default_ml_strategy_label_spec(
                ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
            ).label_spec_id,
        )


def test_action_aligned_monthly_dataset_membership_requires_full_action_window_containment(tmp_path: Path) -> None:
    db_path, market_data_parent_id, _, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=12,
        trading_day_count=420,
        include_adj_close=True,
    )
    feature_artifact = materialize_feature_set(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        feature_spec_id=get_default_ml_strategy_feature_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
        ).feature_spec_id,
    )
    label_artifact = materialize_label_set(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        label_spec_id=get_default_ml_strategy_label_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
        ).label_spec_id,
    )
    dataset_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
        dataset_spec_id=get_default_ml_strategy_dataset_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
        ).dataset_spec_id,
        split_strategy="latest_holdout",
    )
    dataset_summary = get_dataset_build_summary(str(db_path), dataset_artifact["dataset_build_id"])
    label_rows = {
        (row.ticker, row.as_of_ts): row
        for row in list_label_set_artifact_rows(str(db_path), label_artifact["label_set_id"])
    }
    memberships = get_dataset_fold_memberships(str(db_path), dataset_artifact["dataset_build_id"])
    fold_payload = dataset_summary.split_config.payload["fold_definition_payload"]["folds"][0]["splits"]

    assert memberships
    for membership in memberships:
        row = label_rows[(membership.ticker, membership.as_of_ts)]
        role_window = fold_payload[membership.split_name][0]
        assert row.action_hold_monthly_return is not None
        assert row.label_window_start_ts >= role_window["start_ts"]
        assert row.label_window_end_ts < role_window["end_ts"]


def test_action_aligned_monthly_benchmark_preflight_blocks_missing_entry_open(tmp_path: Path) -> None:
    initial_days = _generate_trading_days_for_latest_holdout_month_end(
        date(2023, 1, 3),
        minimum_count=420,
    )
    benchmark_skip_dates = {
        day
        for index, day in enumerate(initial_days)
        if index == 0 or initial_days[index - 1].month != day.month
    }
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=12,
        trading_day_count=420,
        include_adj_close=True,
        benchmark_skip_dates=benchmark_skip_dates,
    )

    with pytest.raises(ValueError, match="benchmark actionability status does not satisfy simulation spec"):
        run_ml_strategy(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
            classification_registry_path=str(registry_path),
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
        )


def test_run_ml_strategy_promotion_eval_supports_exact_action_aligned_candidate(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=12,
        trading_day_count=1320,
        include_adj_close=True,
    )

    result = run_ml_strategy_promotion_eval(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
        ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    )

    prediction_artifact = result["prediction_artifact"]
    simulation_run = result["simulation_run"]
    assert prediction_artifact["ml_strategy_variant"] == ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
    assert prediction_artifact["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert prediction_artifact["promotion_lane_role_resolution"] == "explicit"
    assert prediction_artifact["temporal_evaluation_mode"] == "rolling_walk_forward_36m_train_12m_test_1m"
    assert prediction_artifact["target_horizon_family"] == "monthly_rebalance_action_aligned"
    assert prediction_artifact["target_alignment_truth"] == "action_aligned_monthly_rebalance_exact"
    assert prediction_artifact["promotion_readiness_status"] == "blocked"
    assert simulation_run["ml_strategy_variant"] == ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
    assert simulation_run["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert simulation_run["promotion_lane_role_resolution"] == "explicit"
    assert simulation_run["benchmark_actionability_status"] == "ready"


def test_run_ml_strategy_promotion_eval_rejects_non_candidate_variants(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=12,
        trading_day_count=1320,
        include_adj_close=True,
    )

    with pytest.raises(ValueError, match="promotion_candidate_in_principle"):
        run_ml_strategy_promotion_eval(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
            classification_registry_path=str(registry_path),
            ml_strategy_variant=ML_STRATEGY_OLS_MONTHLY_VARIANT,
        )

    with pytest.raises(ValueError, match="promotion_candidate_in_principle"):
        run_ml_strategy_promotion_eval(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
            classification_registry_path=str(registry_path),
            ml_strategy_variant=ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
        )


def test_ml_walk_forward_simulation_rejects_projection_provenance_leak(tmp_path: Path) -> None:
    db_path, market_data_parent_id, registry_path, _ = _build_ml_strategy_fixture(
        tmp_path,
        stock_symbol_count=10,
        trading_day_count=1320,
        include_adj_close=True,
    )
    result = run_ml_strategy_promotion_eval(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(registry_path),
    )
    prediction_artifact_id = result["prediction_artifact"]["prediction_artifact_id"]
    manifest_path = (
        Path(db_path).parent
        / "prediction_artifacts"
        / "prediction_artifacts"
        / prediction_artifact_id
        / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["source_prediction_artifact_ids"] = manifest["source_prediction_artifact_ids"][1:]
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(ValueError, match="walk-forward provenance closure"):
        run_simulation(
            db_path=str(db_path),
            prediction_artifact_id=prediction_artifact_id,
            simulation_spec_id=get_default_ml_strategy_simulation_spec(
                ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
                evaluation_mode="rolling_walk_forward_36m_train_12m_test_1m",
            ).simulation_spec_id,
        )


def _build_generic_prediction_parent(tmp_path: Path) -> tuple[Path, str]:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path("tests/fixtures/dataset_daily_12.csv"), input_dir / "feature.csv")
    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="ml-strategy-generic-parent-001",
    )
    import_summary = get_import_run_summary(str(db_path), "ml-strategy-generic-parent-001")
    assert import_summary.canonical_bar_set_id is not None
    feature_artifact = materialize_feature_set(
        db_path=str(db_path),
        market_data_parent_id=import_summary.canonical_bar_set_id,
    )
    label_artifact = materialize_label_set(
        db_path=str(db_path),
        market_data_parent_id=import_summary.canonical_bar_set_id,
    )
    dataset_artifact = materialize_dataset_build(
        db_path=str(db_path),
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )
    training_artifact = run_training(
        db_path=str(db_path),
        dataset_build_id=dataset_artifact["dataset_build_id"],
    )
    prediction_artifact = run_prediction(
        db_path=str(db_path),
        model_artifact_id=training_artifact["model_artifact_id"],
        dataset_build_id=dataset_artifact["dataset_build_id"],
    )
    return db_path, prediction_artifact["prediction_artifact_id"]


def _build_ml_strategy_fixture(
    tmp_path: Path,
    *,
    stock_symbol_count: int,
    trading_day_count: int,
    include_adj_close: bool = False,
    benchmark_skip_dates: set[date] | None = None,
) -> tuple[Path, str, Path, list[str]]:
    input_dir = tmp_path / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    db_path = tmp_path / "stock_data.sqlite3"
    stock_tickers = [f"MLS{i:02d}" for i in range(1, stock_symbol_count + 1)]
    trading_days = _generate_trading_days_for_latest_holdout_month_end(
        date(2023, 1, 3),
        minimum_count=trading_day_count,
    )

    for index, ticker in enumerate(stock_tickers, start=1):
        _write_symbol_csv(
            input_dir / f"{ticker}.csv",
            trading_days=trading_days,
            base_price=40.0 + index,
            daily_growth_bps=4.0 + index,
            volume=250_000,
            include_adj_close=include_adj_close,
        )
    _write_symbol_csv(
        input_dir / "SPY.csv",
        trading_days=[day for day in trading_days if benchmark_skip_dates is None or day not in benchmark_skip_dates],
        base_price=100.0,
        daily_growth_bps=5.0,
        volume=500_000,
        include_adj_close=include_adj_close,
    )

    registry_path = tmp_path / "classification_registry.json"
    registry_path.write_text(
        json.dumps(
            {
                "registry_version": "ml-strategy-test-v1",
                "registry_mode": "ticker_keyed_v1",
                "symbols": {
                    **{ticker: {"instrument_class": "common_stock"} for ticker in stock_tickers},
                    "SPY": {"instrument_class": "benchmark_etf"},
                },
            },
            sort_keys=True,
        ),
        encoding="utf-8",
    )

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="ml-strategy-test-import-001",
        adjustment_source_semantics=(
            "vendor_declared_split_adjusted" if include_adj_close else "none_raw"
        ),
    )
    import_summary = get_import_run_summary(str(db_path), "ml-strategy-test-import-001")
    if import_summary.canonical_bar_set_id is None:
        raise ValueError("expected canonical_bar_set_id for ml strategy test import")
    return db_path, import_summary.canonical_bar_set_id, registry_path, stock_tickers


def _generate_trading_days(start_date: date, *, count: int) -> list[date]:
    trading_days: list[date] = []
    current = start_date
    while len(trading_days) < count:
        if is_trading_day(current):
            trading_days.append(current)
        current += timedelta(days=1)
    return trading_days


def _generate_trading_days_for_latest_holdout_month_end(
    start_date: date,
    *,
    minimum_count: int,
) -> list[date]:
    trading_days: list[date] = []
    current = start_date
    while len(trading_days) < minimum_count or not _latest_holdout_test_is_month_end(trading_days):
        if is_trading_day(current):
            trading_days.append(current)
        current += timedelta(days=1)
    return trading_days


def _latest_holdout_test_is_month_end(trading_days: list[date], *, future_bars: int = 5) -> bool:
    if len(trading_days) <= future_bars + 1:
        return False
    latest_test_date = trading_days[-(future_bars + 1)]
    next_trading_day = trading_days[-future_bars]
    return latest_test_date.month != next_trading_day.month


def _write_symbol_csv(
    path: Path,
    *,
    trading_days: list[date],
    base_price: float,
    daily_growth_bps: float,
    volume: int,
    include_adj_close: bool = False,
) -> None:
    growth_multiplier = 1.0 + (daily_growth_bps / 10_000.0)
    lines = ["date,open,high,low,close,volume,adj_close" if include_adj_close else "date,open,high,low,close,volume"]
    close_price = base_price
    for trade_date in trading_days:
        open_price = close_price * 0.9975
        high_price = close_price * 1.0025
        low_price = close_price * 0.9925
        if include_adj_close:
            lines.append(
                f"{trade_date.isoformat()},{open_price:.6f},{high_price:.6f},{low_price:.6f},{close_price:.6f},{volume},{close_price:.6f}"
            )
        else:
            lines.append(
                f"{trade_date.isoformat()},{open_price:.6f},{high_price:.6f},{low_price:.6f},{close_price:.6f},{volume}"
            )
        close_price *= growth_multiplier
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
