from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

import app.predictions.materialize as prediction_materialize_module
from app.backtesting import run_rule_baseline_pipeline, run_rule_strategy_pipeline
from app.duckdb_support import run_duckdb_report
from app.market_data import get_import_run_summary, run_import
from app.market_data.market_calendar import is_trading_day
from app.market_data.truth_constants import CLASSIFICATION_TRUTH_STATUS
from app.predictions.artifacts import get_prediction_artifact_manifest, get_prediction_artifact_root
from app.predictions import get_prediction_artifact_summary, get_prediction_rows
from app.predictions.materialize import run_rule_strategy_prediction
from app.predictions.prediction_spec import RULE_STRATEGY_HYSTERESIS_VARIANT
from app.rule_selection import resolve_ranked_basket_selection
from app.simulation.artifacts import get_simulation_artifact_root, get_simulation_run_summary
from app.simulation import get_simulation_fill_rows
from app.simulation.artifacts import get_simulation_run_manifest
from app.simulation.materialize import _validate_prediction_artifact_compatibility
from app.simulation.simulation_spec import get_default_rule_strategy_simulation_spec


def test_rule_baseline_pipeline_materializes_provisional_artifacts_and_reports(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, stock_tickers = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )

    result = run_rule_baseline_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )

    prediction_artifact = result["prediction_artifact"]
    simulation_run = result["simulation_run"]
    simulation_metrics = result["simulation_metrics"]

    assert prediction_artifact["prediction_source_family"] == "rule_strategy"
    assert prediction_artifact["rule_strategy_variant"] == "momentum_baseline_v1"
    assert prediction_artifact["score_semantics"] == "ordinal_rank_long_only"
    assert prediction_artifact["price_basis_truth"] == "raw_only_provisional"
    assert prediction_artifact["temporal_evaluation_mode"] == "full_history_single_stream_non_walk_forward"
    assert prediction_artifact["classification_registry_mode"] == "ticker_keyed_v1"
    assert prediction_artifact["benchmark_symbol"] == "SPY"
    assert prediction_artifact["basket_target_count"] == 20
    assert prediction_artifact["momentum_formula_family"] == "12_1_skip_1m"
    assert prediction_artifact["gate_formula_family"] == "none"
    assert prediction_artifact["classification_truth_status"] == CLASSIFICATION_TRUTH_STATUS
    assert prediction_artifact["adjusted_verification_status"] == "blocked"
    assert prediction_artifact["benchmark_actionability_status"] == "ready"

    rows = get_prediction_rows(
        str(db_path),
        prediction_artifact["prediction_artifact_id"],
        "fold_000",
        "test",
    )
    assert rows
    assert all(row.rank__momentum_score is not None for row in rows)
    assert all(row.pred__forward_return_5 is None for row in rows)
    assert all(row.regime__benchmark_trend_gate is None for row in rows)
    assert all(row.as_of_ts == row.decision_ts for row in rows)
    assert len({row.decision_ts for row in rows}) >= 2

    rebalance_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_rebalance_summary",
    )
    assert rebalance_rows
    assert all(row["selected_symbol_count"] == 20 for row in rebalance_rows)
    assert all(row["fold_id"] == "fold_000" for row in rebalance_rows)
    assert all(row["benchmark_symbol"] == "SPY" for row in rebalance_rows)
    assert all(row["price_basis_truth"] == "raw_only_provisional" for row in rebalance_rows)
    assert all(row["strategy_variant"] == "momentum_baseline_v1" for row in rebalance_rows)
    assert all(row["momentum_formula_family"] == "12_1_skip_1m" for row in rebalance_rows)
    assert all(row["gate_formula_family"] == "none" for row in rebalance_rows)
    assert all(row["cost_application_truth"] == "diagnostic_post_simulation_overlay_only" for row in rebalance_rows)
    assert all(row["provenance_resolution"] == "explicit" for row in rebalance_rows)
    first_selected = rebalance_rows[0]["selected_tickers"]
    assert stock_tickers[-1] in first_selected
    assert stock_tickers[0] not in first_selected
    assert stock_tickers[1] not in first_selected

    benchmark_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_benchmark_comparison",
    )
    assert len(benchmark_rows) == 1
    assert benchmark_rows[0]["benchmark_symbol"] == "SPY"
    assert benchmark_rows[0]["ending_equity"] == simulation_metrics["ending_equity"]
    assert benchmark_rows[0]["total_return"] == simulation_metrics["total_return"]
    assert benchmark_rows[0]["excess_return_vs_benchmark"] == simulation_metrics["excess_return_vs_benchmark"]
    assert benchmark_rows[0]["prediction_artifact_id"] == prediction_artifact["prediction_artifact_id"]
    assert benchmark_rows[0]["simulation_run_id"] == simulation_run["simulation_run_id"]
    assert benchmark_rows[0]["price_basis_truth"] == "raw_only_provisional"
    assert benchmark_rows[0]["benchmark_price_basis_truth"] == "raw_only_provisional"
    assert benchmark_rows[0]["temporal_evaluation_mode"] == "full_history_single_stream_non_walk_forward"
    assert benchmark_rows[0]["decision_clock"] == "market_calendar_month_end_close"
    assert benchmark_rows[0]["momentum_formula_family"] == "12_1_skip_1m"
    assert benchmark_rows[0]["gate_formula_family"] == "none"
    assert benchmark_rows[0]["cost_application_truth"] == "diagnostic_post_simulation_overlay_only"
    assert benchmark_rows[0]["provenance_resolution"] == "explicit"
    assert benchmark_rows[0]["classification_truth_status"] == CLASSIFICATION_TRUTH_STATUS
    assert benchmark_rows[0]["adjusted_verification_status"] == "blocked"
    assert benchmark_rows[0]["benchmark_actionability_status"] == "ready"
    assert benchmark_rows[0]["benchmark_total_return"] is not None

    turnover_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_turnover_summary",
    )
    assert turnover_rows
    assert all(row["gross_trade_notional"] > 0 for row in turnover_rows)
    assert all(row["price_basis_truth"] == "raw_only_provisional" for row in turnover_rows)
    assert all(row["strategy_variant"] == "momentum_baseline_v1" for row in turnover_rows)

    cost_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_cost_sensitivity",
    )
    assert {row["scenario_name"] for row in cost_rows} == {"low", "baseline", "stress"}
    assert all(row["cost_sensitivity_status"] == "diagnostic_post_simulation_overlay" for row in cost_rows)
    assert all(row["benchmark_symbol"] == "SPY" for row in cost_rows)
    assert all(row["strategy_variant"] == "momentum_baseline_v1" for row in cost_rows)
    assert all(row["cost_application_truth"] == "diagnostic_post_simulation_overlay_only" for row in cost_rows)
    assert all(row["provenance_resolution"] == "explicit" for row in cost_rows)


def test_rule_baseline_underfilled_basket_equal_weights_available_names(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=5,
    )

    result = run_rule_baseline_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    simulation_run_id = result["simulation_run"]["simulation_run_id"]

    rebalance_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_rebalance_summary",
    )
    assert rebalance_rows
    assert all(row["selected_symbol_count"] == 5 for row in rebalance_rows)

    fill_rows = get_simulation_fill_rows(str(db_path), simulation_run_id)
    first_buy_ts = min(row.fill_ts for row in fill_rows if row.side == "buy")
    first_buy_rows = [row for row in fill_rows if row.fill_ts == first_buy_ts and row.side == "buy"]
    assert len(first_buy_rows) == 5
    first_buy_notionals = [row.fill_notional for row in first_buy_rows]
    assert max(first_buy_notionals) - min(first_buy_notionals) < 0.01


def test_rule_baseline_promotion_walk_forward_requires_verified_split_adjusted_parent(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=10,
    )

    try:
        run_rule_baseline_pipeline(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
            evaluation_mode="promotion_walk_forward",
            classification_registry_path=str(classification_registry_path),
        )
    except ValueError as error:
        assert "adjusted_verification_status=verified" in str(error)
    else:
        raise AssertionError("expected promotion walk-forward to fail on raw-only parent")


def test_rule_baseline_promotion_walk_forward_materializes_fold_aware_outputs(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, stock_tickers = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=24,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        trading_day_count=1500,
    )

    result = run_rule_baseline_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        evaluation_mode="promotion_walk_forward",
        classification_registry_path=str(classification_registry_path),
    )

    prediction_artifact = result["prediction_artifact"]
    simulation_run = result["simulation_run"]
    assert prediction_artifact["price_basis_truth"] == "split_adjusted_verified"
    assert prediction_artifact["temporal_evaluation_mode"] == "rolling_walk_forward_36m_train_12m_test_1m"
    assert prediction_artifact["prediction_source_family"] == "rule_strategy"
    assert prediction_artifact["adjusted_verification_status"] == "verified"
    assert prediction_artifact["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert prediction_artifact["promotion_lane_role_resolution"] == "explicit"
    assert prediction_artifact["promotion_readiness_status"] == "ready"
    assert prediction_artifact["walk_forward_fold_manifest_content_hash"] is not None
    assert prediction_artifact["candidate_fold_count"] == prediction_artifact["realized_fold_count"]
    assert prediction_artifact["classification_registry_mode"] == "ticker_keyed_v1"
    assert prediction_artifact["classification_registry_version"] is not None
    assert prediction_artifact["classification_registry_hash"] is not None
    assert simulation_run["fold_handling_mode"] == "independent_by_fold"
    assert simulation_run["capital_reset_policy"] == "reset_each_fold"
    assert simulation_run["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert simulation_run["promotion_lane_role_resolution"] == "explicit"

    rows = get_prediction_rows(
        str(db_path),
        prediction_artifact["prediction_artifact_id"],
        "fold_012",
        "test",
    )
    assert rows
    assert all(row.rank__momentum_score is not None for row in rows)

    fold_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_fold_metrics",
    )
    assert fold_rows
    assert any(row["metric_name"] == "total_return" for row in fold_rows)

    wf_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_walk_forward_summary",
    )
    assert wf_rows
    assert wf_rows[0]["realized_fold_count"] >= 1
    assert wf_rows[0]["price_basis_truth"] == "split_adjusted_verified"
    assert wf_rows[0]["classification_registry_mode"] == "ticker_keyed_v1"
    assert wf_rows[0]["classification_registry_version"] is not None
    assert wf_rows[0]["classification_registry_hash"] is not None

    promotion_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_promotion_summary",
    )
    assert promotion_rows
    assert promotion_rows[0]["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert promotion_rows[0]["promotion_lane_role_resolution"] == "explicit"
    assert promotion_rows[0]["promotion_endpoint_selectable"] is True
    assert promotion_rows[0]["promotion_status"] == "completed_promotion_mode"

    rebalance_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_rebalance_summary",
    )
    assert any(row["fold_id"] != "fold_000" for row in rebalance_rows)
    assert any(stock_tickers[-1] in row["selected_tickers"] for row in rebalance_rows)

    parent_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="market_data_parent_promotion_readiness",
    )
    baseline_rows = [row for row in parent_rows if row["strategy_variant"] == "momentum_baseline_v1"]
    assert baseline_rows
    assert baseline_rows[0]["promotion_lane_role"] == "promotion_candidate_in_principle"
    assert baseline_rows[0]["promotion_lane_role_resolution"] == "registry_derived"
    assert baseline_rows[0]["promotion_endpoint_selectable"] is True

    ordinary_manifest = get_prediction_artifact_manifest(
        str(db_path),
        prediction_artifact["prediction_artifact_id"],
    )
    assert "promotion_endpoint_selectable" not in ordinary_manifest
    simulation_manifest = get_simulation_run_manifest(
        str(db_path),
        simulation_run["simulation_run_id"],
    )
    assert "promotion_endpoint_selectable" not in simulation_manifest


def test_rule_baseline_promotion_walk_forward_rejects_missing_classification_registry_hash(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=24,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        trading_day_count=1500,
    )

    def _missing_hash_registry(*, classification_registry_path: str | None = None) -> dict[str, str]:
        return {
            "classification_registry_version": "test-v1",
            "classification_registry_mode": "ticker_keyed_v1",
            "classification_registry_hash": "",
            "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
        }

    monkeypatch.setattr(
        prediction_materialize_module,
        "get_classification_registry_provenance",
        _missing_hash_registry,
    )

    with pytest.raises(ValueError, match="classification_registry_hash_missing"):
        run_rule_baseline_pipeline(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
            evaluation_mode="promotion_walk_forward",
            classification_registry_path=str(classification_registry_path),
        )


def test_rule_strategy_promotion_walk_forward_rejects_non_candidate_variant(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=24,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        trading_day_count=1500,
    )

    monkeypatch.setattr(
        "app.predictions.materialize.rule_strategy_variant_is_promotion_candidate",
        lambda strategy_variant: False,
    )

    with pytest.raises(ValueError, match="promotion_candidate_in_principle"):
        run_rule_strategy_prediction(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
            strategy_variant="momentum_baseline_v1",
            evaluation_mode="promotion_walk_forward",
            classification_registry_path=str(classification_registry_path),
        )


def test_rule_strategy_read_time_validation_rejects_mismatched_explicit_role(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=24,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        trading_day_count=1500,
    )

    result = run_rule_baseline_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        evaluation_mode="promotion_walk_forward",
        classification_registry_path=str(classification_registry_path),
    )

    prediction_artifact_id = result["prediction_artifact"]["prediction_artifact_id"]
    simulation_run_id = result["simulation_run"]["simulation_run_id"]
    prediction_manifest_path = (
        get_prediction_artifact_root(str(db_path))
        / "prediction_artifacts"
        / prediction_artifact_id
        / "manifest.json"
    )
    simulation_manifest_path = (
        get_simulation_artifact_root(str(db_path))
        / "simulation_runs"
        / simulation_run_id
        / "manifest.json"
    )

    prediction_manifest = json.loads(prediction_manifest_path.read_text(encoding="utf-8"))
    prediction_manifest["promotion_lane_role"] = "comparison_only"
    prediction_manifest_path.write_text(json.dumps(prediction_manifest, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(ValueError, match="promotion lane role does not match registry truth"):
        get_prediction_artifact_summary(str(db_path), prediction_artifact_id)

    simulation_manifest = json.loads(simulation_manifest_path.read_text(encoding="utf-8"))
    simulation_manifest["promotion_lane_role"] = "comparison_only"
    simulation_manifest_path.write_text(json.dumps(simulation_manifest, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(ValueError, match="promotion lane role does not match registry truth"):
        get_simulation_run_summary(str(db_path), simulation_run_id)


def test_rule_baseline_promotion_walk_forward_blocks_missing_benchmark_next_action_bar(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=24,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        trading_day_count=1500,
        drop_last_spy_row=True,
    )

    with pytest.raises(ValueError, match="benchmark_missing_next_action_bar"):
        run_rule_baseline_pipeline(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
            evaluation_mode="promotion_walk_forward",
            classification_registry_path=str(classification_registry_path),
        )


def test_rule_baseline_promotion_walk_forward_rejects_partial_fold_realization(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=24,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        trading_day_count=1500,
    )

    original_build_fold_manifest = prediction_materialize_module.build_rule_strategy_fold_manifest

    def _partially_blocked_fold_manifest(*, parent_rows, evaluation_rows, strategy_variant, benchmark_symbol):
        manifest = original_build_fold_manifest(
            parent_rows=parent_rows,
            evaluation_rows=evaluation_rows,
            strategy_variant=strategy_variant,
            benchmark_symbol=benchmark_symbol,
        )
        folds = list(manifest["folds"])
        realized_index = next((index for index, fold in enumerate(folds) if fold["fold_status"] == "realized"), None)
        assert realized_index is not None
        folds[realized_index] = {
            **folds[realized_index],
            "fold_status": "blocked",
            "fold_blockers": ["forced_test_partial_fold_blocker"],
        }
        manifest["folds"] = folds
        manifest["candidate_fold_count"] = len(folds)
        manifest["realized_fold_count"] = sum(1 for fold in folds if fold["fold_status"] == "realized")
        manifest["first_realized_fold_id"] = next(
            (fold["fold_id"] for fold in folds if fold["fold_status"] == "realized"),
            None,
        )
        manifest["promotion_blockers"] = ["forced_test_partial_fold_blocker"]
        manifest["promotion_readiness_status"] = "blocked"
        manifest["walk_forward_fold_manifest_content_hash"] = prediction_materialize_module.sha256_json(
            {
                "decision_clock": manifest["decision_clock"],
                "action_timing_policy": manifest["action_timing_policy"],
                "benchmark_symbol": manifest["benchmark_symbol"],
                "rule_strategy_variant": manifest["rule_strategy_variant"],
                "train_month_count": manifest["train_month_count"],
                "test_month_count": manifest["test_month_count"],
                "step_month_count": manifest["step_month_count"],
                "candidate_fold_count": manifest["candidate_fold_count"],
                "realized_fold_count": manifest["realized_fold_count"],
                "first_realized_fold_id": manifest["first_realized_fold_id"],
                "benchmark_actionability_status": manifest["benchmark_actionability_status"],
                "benchmark_actionability_reason": manifest["benchmark_actionability_reason"],
                "promotion_blockers": manifest["promotion_blockers"],
                "promotion_readiness_status": manifest["promotion_readiness_status"],
                "folds": manifest["folds"],
            }
        )
        return manifest

    monkeypatch.setattr(
        prediction_materialize_module,
        "build_rule_strategy_fold_manifest",
        _partially_blocked_fold_manifest,
    )

    with pytest.raises(ValueError, match="forced_test_partial_fold_blocker"):
        run_rule_baseline_pipeline(
            db_path=str(db_path),
            market_data_parent_id=market_data_parent_id,
            evaluation_mode="promotion_walk_forward",
            classification_registry_path=str(classification_registry_path),
        )


def test_rule_strategy_regime_gated_variant_holds_cash_when_gate_is_off_on_equality(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
        benchmark_daily_growth_bps=0.0,
    )

    result = run_rule_strategy_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        strategy_variant="momentum_regime_gated_spy_10m_sma_cash_v1",
        classification_registry_path=str(classification_registry_path),
    )

    prediction_artifact = result["prediction_artifact"]
    rows = get_prediction_rows(
        str(db_path),
        prediction_artifact["prediction_artifact_id"],
        "fold_000",
        "test",
    )
    assert rows
    assert all(row.regime__benchmark_trend_gate == 0 for row in rows)

    rebalance_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_strategy_rebalance_summary",
    )
    gated_rebalance_rows = [
        row
        for row in rebalance_rows
        if row["strategy_variant"] == "momentum_regime_gated_spy_10m_sma_cash_v1"
    ]
    assert gated_rebalance_rows
    assert all(row["selected_symbol_count"] == 0 for row in gated_rebalance_rows)

    regime_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_strategy_regime_summary",
    )
    assert regime_rows
    assert all(row["strategy_variant"] == "momentum_regime_gated_spy_10m_sma_cash_v1" for row in regime_rows)
    assert all(row["regime__benchmark_trend_gate"] == 0 for row in regime_rows)
    assert all(row["cash_only_state"] is True for row in regime_rows)
    assert regime_rows[0]["regime_transition"] == "initial"
    assert all(row["benchmark_price_basis_truth"] == "raw_only_provisional" for row in regime_rows)

    turnover_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_strategy_turnover_summary",
    )
    gated_turnover_rows = [
        row
        for row in turnover_rows
        if row["strategy_variant"] == "momentum_regime_gated_spy_10m_sma_cash_v1"
    ]
    assert gated_turnover_rows == []


def test_run_rule_baseline_alias_matches_baseline_variant_generic_pipeline(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )

    baseline = run_rule_baseline_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    generic = run_rule_strategy_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        strategy_variant="momentum_baseline_v1",
        classification_registry_path=str(classification_registry_path),
    )

    assert baseline["prediction_artifact"]["rule_strategy_variant"] == "momentum_baseline_v1"
    assert generic["prediction_artifact"]["rule_strategy_variant"] == "momentum_baseline_v1"
    assert baseline["simulation_run"]["decision_rule_family"] == generic["simulation_run"]["decision_rule_family"]
    assert baseline["report_names"] == [
        "rule_baseline_rebalance_summary",
        "rule_baseline_turnover_summary",
        "rule_baseline_benchmark_comparison",
        "rule_baseline_cost_sensitivity",
        "rule_baseline_walk_forward_summary",
        "rule_baseline_fold_metrics",
        "rule_baseline_promotion_summary",
    ]
    assert generic["report_names"] == [
        "rule_strategy_rebalance_summary",
        "rule_strategy_turnover_summary",
        "rule_strategy_benchmark_comparison",
        "rule_strategy_cost_sensitivity",
        "rule_strategy_walk_forward_summary",
        "rule_strategy_fold_metrics",
        "rule_strategy_promotion_summary",
        "rule_strategy_regime_summary",
        "rule_strategy_turnover_policy_summary",
    ]


def test_rank_hysteresis_selection_keeps_names_outside_fresh_top20_and_suppresses_swaps() -> None:
    ranked_rows = [
        SimpleNamespace(
            ticker=f"STK{index:02d}",
            timeframe="1d",
            rank__momentum_score=float(1000 - index),
            observation_id=f"obs_{index:02d}",
        )
        for index in range(1, 26)
    ]
    prior_selected_keys = {(f"STK{index:02d}", "1d") for index in range(6, 26)}

    selection = resolve_ranked_basket_selection(
        ranked_rows=ranked_rows,
        prior_selected_keys=prior_selected_keys,
        basket_target_count=20,
        turnover_policy_family="rank_hysteresis",
        entry_rank_threshold=20,
        exit_rank_threshold=30,
        gate_value=1,
        gate_off_behavior="hold_cash",
    )

    assert selection.selected_name_count == 20
    assert selection.selected_name_shortfall_count == 0
    assert selection.retained_count == 20
    assert selection.new_entry_count == 0
    assert selection.dropped_count == 0
    assert selection.suppressed_swap_count == 5
    assert [row.ticker for row in selection.selected_rows][:3] == ["STK06", "STK07", "STK08"]
    assert {row.ticker for row in selection.selected_rows}.issuperset({"STK21", "STK22", "STK23", "STK24", "STK25"})
    assert {row.ticker for row in selection.selected_rows}.isdisjoint({"STK01", "STK02", "STK03", "STK04", "STK05"})


def test_rank_hysteresis_selection_threshold_edges_are_exact() -> None:
    ranked_rows = [
        SimpleNamespace(
            ticker=f"STK{index:02d}",
            timeframe="1d",
            rank__momentum_score=float(1000 - index),
            observation_id=f"obs_{index:02d}",
        )
        for index in range(1, 32)
    ]
    prior_selected_keys = {("STK30", "1d"), ("STK31", "1d")}

    selection = resolve_ranked_basket_selection(
        ranked_rows=ranked_rows,
        prior_selected_keys=prior_selected_keys,
        basket_target_count=2,
        turnover_policy_family="rank_hysteresis",
        entry_rank_threshold=20,
        exit_rank_threshold=30,
        gate_value=1,
        gate_off_behavior="hold_cash",
    )

    assert [row.ticker for row in selection.selected_rows] == ["STK01", "STK30"]
    assert selection.retained_count == 1
    assert selection.new_entry_count == 1
    assert selection.dropped_count == 1


def test_rule_strategy_hysteresis_variant_materializes_exact_turnover_payload_and_reports(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )

    result = run_rule_strategy_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
        classification_registry_path=str(classification_registry_path),
    )

    prediction_artifact = result["prediction_artifact"]
    simulation_run = result["simulation_run"]
    assert prediction_artifact["rule_strategy_variant"] == RULE_STRATEGY_HYSTERESIS_VARIANT
    assert prediction_artifact["turnover_policy_family"] == "rank_hysteresis"
    assert prediction_artifact["entry_rank_threshold"] == 20
    assert prediction_artifact["exit_rank_threshold"] == 30
    assert simulation_run["turnover_policy_family"] == "rank_hysteresis"
    assert simulation_run["entry_rank_threshold"] == 20
    assert simulation_run["exit_rank_threshold"] == 30

    turnover_policy_rows = [
        row
        for row in run_duckdb_report(
            db_path=str(db_path),
            report_name="rule_strategy_turnover_policy_summary",
        )
        if row["strategy_variant"] == RULE_STRATEGY_HYSTERESIS_VARIANT
    ]
    assert turnover_policy_rows
    assert all(row["turnover_policy_family"] == "rank_hysteresis" for row in turnover_policy_rows)
    assert all(row["entry_rank_threshold"] == 20 for row in turnover_policy_rows)
    assert all(row["exit_rank_threshold"] == 30 for row in turnover_policy_rows)
    assert all(row["selected_name_shortfall_count"] == 0 for row in turnover_policy_rows)
    assert all(row["selected_tickers"] == sorted(row["selected_tickers"]) for row in turnover_policy_rows)


def test_rule_strategy_hysteresis_variant_reports_underfill_shortfall_deterministically(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=5,
    )

    run_rule_strategy_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
        classification_registry_path=str(classification_registry_path),
    )

    turnover_policy_rows = [
        row
        for row in run_duckdb_report(
            db_path=str(db_path),
            report_name="rule_strategy_turnover_policy_summary",
        )
        if row["strategy_variant"] == RULE_STRATEGY_HYSTERESIS_VARIANT
    ]
    assert turnover_policy_rows
    assert all(row["basket_target_count"] == 20 for row in turnover_policy_rows)
    assert all(row["selected_name_count"] == 5 for row in turnover_policy_rows)
    assert all(row["selected_name_shortfall_count"] == 15 for row in turnover_policy_rows)


def test_rule_strategy_hysteresis_variant_requires_exact_turnover_payload(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_strategy_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
        classification_registry_path=str(classification_registry_path),
    )
    prediction_artifact_id = str(prediction_result["prediction_artifact_id"])
    prediction_artifact = get_prediction_artifact_summary(str(db_path), prediction_artifact_id)
    prediction_manifest = prediction_artifact.__dict__.copy()
    prediction_manifest["turnover_policy_family"] = "rank_hysteresis"
    prediction_manifest["entry_rank_threshold"] = 20
    prediction_manifest["exit_rank_threshold"] = 29

    simulation_spec = get_default_rule_strategy_simulation_spec(
        strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
        evaluation_mode="provisional_full_history",
    )

    with pytest.raises(ValueError, match="exit rank threshold"):
        _validate_prediction_artifact_compatibility(
            db_path=str(db_path),
            prediction_artifact=prediction_artifact,
            prediction_manifest=prediction_manifest,
            simulation_spec=simulation_spec,
        )


def test_rule_strategy_requires_exact_formula_family_payload(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_strategy_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
        classification_registry_path=str(classification_registry_path),
    )
    prediction_artifact_id = str(prediction_result["prediction_artifact_id"])
    prediction_artifact = get_prediction_artifact_summary(str(db_path), prediction_artifact_id)
    prediction_manifest = prediction_artifact.__dict__.copy()
    prediction_manifest["momentum_formula_family"] = "wrong_formula_family"

    simulation_spec = get_default_rule_strategy_simulation_spec(
        strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
        evaluation_mode="provisional_full_history",
    )

    with pytest.raises(ValueError, match="momentum formula family"):
        _validate_prediction_artifact_compatibility(
            db_path=str(db_path),
            prediction_artifact=prediction_artifact,
            prediction_manifest=prediction_manifest,
            simulation_spec=simulation_spec,
        )


def test_rule_strategy_reports_surface_legacy_normalization_provenance(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )

    result = run_rule_baseline_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )

    prediction_artifact_id = result["prediction_artifact"]["prediction_artifact_id"]
    simulation_run_id = result["simulation_run"]["simulation_run_id"]
    prediction_manifest = get_prediction_artifact_manifest(str(db_path), prediction_artifact_id)
    simulation_manifest = get_simulation_run_manifest(str(db_path), simulation_run_id)
    prediction_manifest.pop("momentum_formula_family", None)
    prediction_manifest.pop("gate_formula_family", None)
    simulation_manifest.pop("momentum_formula_family", None)
    simulation_manifest.pop("gate_formula_family", None)
    simulation_manifest.pop("cost_application_truth", None)

    prediction_manifest_path = (
        Path(str(db_path)).resolve().parent
        / "prediction_artifacts"
        / "prediction_artifacts"
        / prediction_artifact_id
        / "manifest.json"
    )
    prediction_manifest_path.write_text(json.dumps(prediction_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    simulation_manifest_path = (
        Path(str(db_path)).resolve().parent
        / "simulation_artifacts"
        / "simulation_runs"
        / simulation_run_id
        / "manifest.json"
    )
    simulation_manifest_path.write_text(json.dumps(simulation_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    rebalance_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_rebalance_summary",
    )
    benchmark_rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_benchmark_comparison",
    )

    assert rebalance_rows
    assert benchmark_rows
    assert all(row["momentum_formula_family"] == "12_1_skip_1m" for row in rebalance_rows)
    assert all(row["gate_formula_family"] == "none" for row in rebalance_rows)
    assert all(row["cost_application_truth"] == "diagnostic_post_simulation_overlay_only" for row in rebalance_rows)
    assert all(row["provenance_resolution"] == "normalized_legacy" for row in rebalance_rows)
    assert benchmark_rows[0]["provenance_resolution"] == "normalized_legacy"


def test_rule_strategy_simulation_rejects_missing_classification_registry_hash(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=24,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        trading_day_count=1500,
    )

    result = run_rule_baseline_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        evaluation_mode="promotion_walk_forward",
        classification_registry_path=str(classification_registry_path),
    )

    prediction_artifact_id = result["prediction_artifact"]["prediction_artifact_id"]
    prediction_artifact = get_prediction_artifact_summary(str(db_path), prediction_artifact_id)
    prediction_manifest = get_prediction_artifact_manifest(str(db_path), prediction_artifact_id)
    prediction_manifest.pop("classification_registry_hash", None)

    simulation_spec = get_default_rule_strategy_simulation_spec(
        strategy_variant="momentum_baseline_v1",
        evaluation_mode="promotion_walk_forward",
    )

    with pytest.raises(ValueError, match="classification registry provenance"):
        _validate_prediction_artifact_compatibility(
            db_path=str(db_path),
            prediction_artifact=prediction_artifact,
            prediction_manifest=prediction_manifest,
            simulation_spec=simulation_spec,
        )


def test_rule_strategy_promotion_summary_blocks_missing_classification_registry_hash(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=24,
        include_adj_close=True,
        adjustment_source_semantics="vendor_declared_split_adjusted",
        trading_day_count=1500,
    )

    result = run_rule_baseline_pipeline(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        evaluation_mode="promotion_walk_forward",
        classification_registry_path=str(classification_registry_path),
    )

    simulation_run_id = result["simulation_run"]["simulation_run_id"]
    simulation_manifest = get_simulation_run_manifest(str(db_path), simulation_run_id)
    simulation_manifest.pop("classification_registry_hash", None)

    simulation_manifest_path = (
        get_simulation_artifact_root(str(db_path))
        / "simulation_runs"
        / simulation_run_id
        / "manifest.json"
    )
    simulation_manifest_path.write_text(
        json.dumps(simulation_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    rows = run_duckdb_report(
        db_path=str(db_path),
        report_name="rule_baseline_promotion_summary",
    )

    assert rows
    assert rows[0]["classification_registry_hash"] is None
    assert rows[0]["promotion_status"] == "blocked_parent_readiness"


def _build_rule_baseline_parent(
    tmp_path: Path,
    *,
    stock_symbol_count: int,
    include_adj_close: bool = False,
    adjustment_source_semantics: str = "none_raw",
    trading_day_count: int = 340,
    benchmark_daily_growth_bps: float = 5.0,
    drop_last_spy_row: bool = False,
) -> tuple[Path, str, Path, list[str]]:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    db_path = tmp_path / "stock_data.sqlite3"
    stock_tickers = [f"STK{i:02d}" for i in range(1, stock_symbol_count + 1)]
    trading_days = _generate_trading_days(date(2020, 1, 3), count=trading_day_count)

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
        trading_days=trading_days,
        base_price=100.0,
        daily_growth_bps=benchmark_daily_growth_bps,
        volume=500_000,
        include_adj_close=include_adj_close,
        drop_last_row=drop_last_spy_row,
    )

    registry_path = tmp_path / "classification_registry.json"
    registry_payload = {
        "registry_version": "test-v1",
        "registry_mode": "ticker_keyed_v1",
        "symbols": {
            **{ticker: {"instrument_class": "common_stock"} for ticker in stock_tickers},
            "SPY": {"instrument_class": "benchmark_etf"},
        },
    }
    registry_path.write_text(json.dumps(registry_payload, sort_keys=True), encoding="utf-8")

    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="rule-baseline-test-001",
        adjustment_source_semantics=adjustment_source_semantics,
    )
    import_summary = get_import_run_summary(str(db_path), "rule-baseline-test-001")
    if import_summary.canonical_bar_set_id is None:
        raise ValueError("expected canonical_bar_set_id for rule baseline test import")

    return db_path, import_summary.canonical_bar_set_id, registry_path, stock_tickers


def _generate_trading_days(start_date: date, *, count: int) -> list[date]:
    trading_days: list[date] = []
    current = start_date
    while len(trading_days) < count:
        if is_trading_day(current):
            trading_days.append(current)
        current += timedelta(days=1)
    return trading_days


def _write_symbol_csv(
    path: Path,
    *,
    trading_days: list[date],
    base_price: float,
    daily_growth_bps: float,
    volume: int,
    include_adj_close: bool = False,
    drop_last_row: bool = False,
) -> None:
    growth_multiplier = 1.0 + (daily_growth_bps / 10_000.0)
    lines = ["date,open,high,low,close,volume,adj_close" if include_adj_close else "date,open,high,low,close,volume"]
    close_price = base_price
    for trade_date in trading_days[: None if not drop_last_row else -1]:
        open_price = close_price * 0.9975
        high_price = close_price * 1.0025
        low_price = close_price * 0.9925
        if include_adj_close:
            adj_close = close_price * _split_adjustment_ratio(trade_date, trading_days)
            lines.append(
                f"{trade_date.isoformat()},{open_price:.6f},{high_price:.6f},{low_price:.6f},{close_price:.6f},{volume},{adj_close:.6f}"
            )
        else:
            lines.append(
                f"{trade_date.isoformat()},{open_price:.6f},{high_price:.6f},{low_price:.6f},{close_price:.6f},{volume}"
            )
        close_price *= growth_multiplier
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _split_adjustment_ratio(trade_date: date, trading_days: list[date]) -> float:
    split_cutoff = trading_days[len(trading_days) // 2]
    return 0.5 if trade_date < split_cutoff else 1.0
