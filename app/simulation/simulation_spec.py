from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.market_data.ids import sha256_json
from app.ml_strategy_registry import (
    ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
    ML_EVALUATION_FAMILY_WALK_FORWARD,
    ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
    PREDICTION_ARTIFACT_ROLE_PROJECTION,
    PREDICTION_STAGE_FAMILY_PROJECTION,
    build_ml_simulation_hardening_fields,
    get_ml_strategy_profile,
)
from app.predictions.prediction_spec import (
    PROMOTION_TEMPORAL_EVALUATION_MODE,
    PROVISIONAL_TEMPORAL_EVALUATION_MODE,
    RULE_STRATEGY_BASELINE_VARIANT,
    RULE_STRATEGY_HYSTERESIS_VARIANT,
    RULE_STRATEGY_REGIME_GATED_VARIANT,
    resolve_turnover_policy_payload,
    strategy_variant_uses_regime_gate,
)
from app.rule_strategy_registry import build_prediction_research_fields, build_simulation_research_fields
from app.rule_strategy_promotion import PROMOTION_PROVENANCE_REQUIRED
from app.simulation.ids import build_simulation_spec_id


@dataclass(frozen=True)
class SimulationSpec:
    version: str = "v1"
    mode: str = "threshold_long_only"
    evaluation_mode: str = "provisional_full_history"
    price_basis_truth: str | None = None
    strategy_variant: str = RULE_STRATEGY_BASELINE_VARIANT

    @property
    def simulation_spec_id(self) -> str:
        return build_simulation_spec_id(self.payload)

    @property
    def content_hash(self) -> str:
        return sha256_json(self.payload)

    @property
    def payload(self) -> dict[str, Any]:
        if self.mode in {"rule_baseline", "rule_strategy"}:
            return _build_rule_strategy_payload(self)
        if self.mode == "ml_strategy":
            return _build_ml_strategy_payload(self)
        return {
            "simulation_spec_version": self.version,
            "input_row_selector": {
                "fold_ids": ["fold_000"],
                "split_names": ["test"],
            },
            "required_prediction_columns": ["pred__forward_return_5"],
            "accepted_prediction_source_family": "trained_model",
            "accepted_score_semantics": "regression_forward_return",
            "fold_handling_mode": "single_fold_only",
            "capital_reset_policy": "single_run_start_only",
            "decision_rule_family": "threshold_long_only",
            "decision_rule_parameters": {
                "prediction_column": "pred__forward_return_5",
                "threshold_gt": 0.0,
            },
            "rebalance_frequency": None,
            "benchmark_symbol": None,
            "action_timing_policy": "next_bar_open",
            "same_bar_action_policy": "disallowed",
            "latency_policy": "one_bar_delay",
            "sizing_policy": {"kind": "all_in_single_position"},
            "risk_constraint_set": {"max_positions": 1, "shorting_allowed": False},
            "order_model": "market_next_bar_open",
            "fill_model": "full_fill_next_bar_open",
            "fee_model": "none",
            "slippage_model": "none",
            "borrow_model": "none",
            "mark_price_policy": "close",
            "missing_market_data_policy": "fail",
            "forced_liquidation_policy": "none",
            "end_of_run_close_policy": "close_on_last_available_bar",
            "metric_list": ["ending_equity", "total_return"],
            "determinism_mode": "strict",
            "portfolio_base_currency": "USD",
            "initial_capital": "10000.000000000000",
            "leverage_policy": "cash_only",
            "shorting_policy": "disallowed",
            "basket_target_count": None,
            "price_basis_truth": None,
            "temporal_evaluation_mode": None,
            "decision_clock": None,
        }


def _build_ml_strategy_payload(spec: SimulationSpec) -> dict[str, Any]:
    ml_strategy_variant = spec.strategy_variant or ML_STRATEGY_OLS_MONTHLY_VARIANT
    profile = get_ml_strategy_profile(ml_strategy_variant)
    evaluation_mode = spec.evaluation_mode or ML_EVALUATION_FAMILY_LATEST_HOLDOUT
    if evaluation_mode == ML_EVALUATION_FAMILY_WALK_FORWARD:
        temporal_evaluation_mode = ML_EVALUATION_FAMILY_WALK_FORWARD
        evaluation_family = ML_EVALUATION_FAMILY_WALK_FORWARD
        promotion_readiness_status = "blocked"
    else:
        temporal_evaluation_mode = profile.temporal_evaluation_mode
        evaluation_family = profile.evaluation_family
        promotion_readiness_status = profile.promotion_readiness_status
    return {
        "simulation_spec_version": spec.version,
        "input_row_selector": {
            "fold_ids": ["fold_000"],
            "split_names": ["test"],
        },
        "required_prediction_columns": [profile.prediction_column],
        "accepted_prediction_source_family": profile.prediction_source_family,
        "accepted_score_semantics": profile.score_semantics,
        "accepted_prediction_stage_family": PREDICTION_STAGE_FAMILY_PROJECTION,
        "accepted_prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_PROJECTION,
        "accepted_ml_strategy_variant": ml_strategy_variant,
        "accepted_ml_score_usage_semantics": profile.ml_score_usage_semantics,
        "accepted_missing_prediction_policy": profile.missing_prediction_policy,
        "accepted_decision_clock": profile.decision_clock,
        "accepted_temporal_evaluation_mode": temporal_evaluation_mode,
        "accepted_promotion_readiness_status": promotion_readiness_status,
        "accepted_strategy_validity_truth": profile.strategy_validity_truth,
        "accepted_label_formula_family": profile.label_formula_family,
        "accepted_target_horizon_family": profile.target_horizon_family,
        "accepted_target_horizon_bars": profile.target_horizon_bars,
        "accepted_target_alignment_truth": profile.target_alignment_truth,
        "accepted_evaluation_family": evaluation_family,
        "accepted_valuation_convention": profile.valuation_convention,
        "accepted_cost_application_truth": profile.cost_application_truth,
        "fold_handling_mode": "single_fold_only",
        "capital_reset_policy": "single_run_start_only",
        "decision_rule_family": "ranked_long_only_monthly_rebalance",
        "decision_rule_parameters": {
            "prediction_column": profile.prediction_column,
            "basket_target_count": profile.basket_target_count,
            "ranking_direction": "descending",
            "tie_break_policy": "ticker_ascending",
            "ml_strategy_variant": ml_strategy_variant,
            "regime_gate_column": None,
            "gate_off_behavior": None,
            "turnover_policy_family": "none",
            "entry_rank_threshold": None,
            "exit_rank_threshold": None,
        },
        "rebalance_frequency": profile.rebalance_frequency,
        "benchmark_symbol": profile.benchmark_symbol,
        "action_timing_policy": profile.action_timing_policy,
        "same_bar_action_policy": "disallowed",
        "latency_policy": "one_bar_delay",
        "sizing_policy": {"kind": "equal_weight_basket"},
        "risk_constraint_set": {"max_positions": profile.basket_target_count, "shorting_allowed": False},
        "order_model": "market_next_bar_open",
        "fill_model": "full_fill_next_bar_open",
        "fee_model": "none",
        "slippage_model": "none",
        "borrow_model": "none",
        "mark_price_policy": "close",
        "missing_market_data_policy": "fail",
        "forced_liquidation_policy": "none",
        "end_of_run_close_policy": "close_on_last_available_bar",
        "metric_list": [
            "ending_equity",
            "total_return",
            "benchmark_ending_equity",
            "benchmark_total_return",
            "excess_return_vs_benchmark",
        ],
        "determinism_mode": "strict",
        "portfolio_base_currency": "USD",
        "initial_capital": "10000.000000000000",
        "leverage_policy": "cash_only",
        "shorting_policy": "disallowed",
        "basket_target_count": profile.basket_target_count,
        "price_basis_truth": None,
        "benchmark_price_basis_truth": None,
        "temporal_evaluation_mode": temporal_evaluation_mode,
        "evaluation_mode": temporal_evaluation_mode,
        "decision_clock": profile.decision_clock,
        "ml_score_usage_semantics": profile.ml_score_usage_semantics,
        "missing_prediction_policy": profile.missing_prediction_policy,
        "promotion_readiness_status": promotion_readiness_status,
        "strategy_validity_truth": profile.strategy_validity_truth,
        "cost_application_truth": profile.cost_application_truth,
        **build_ml_simulation_hardening_fields(ml_strategy_variant),
        "evaluation_family": evaluation_family,
    }


def _build_rule_strategy_payload(spec: SimulationSpec) -> dict[str, Any]:
    evaluation_mode = spec.evaluation_mode
    strategy_variant = spec.strategy_variant
    prediction_research_fields = build_prediction_research_fields(strategy_variant)
    simulation_research_fields = build_simulation_research_fields(strategy_variant)
    if evaluation_mode == "promotion_walk_forward":
        input_row_selector = {
            "fold_ids": [],
            "split_names": ["test"],
            "fold_selection_mode": "all_realized_folds",
        }
        fold_handling_mode = "independent_by_fold"
        capital_reset_policy = "reset_each_fold"
        price_basis_truth = spec.price_basis_truth or "split_adjusted_verified"
        temporal_evaluation_mode = PROMOTION_TEMPORAL_EVALUATION_MODE
    else:
        input_row_selector = {
            "fold_ids": ["fold_000"],
            "split_names": ["test"],
        }
        fold_handling_mode = "single_fold_only"
        capital_reset_policy = "single_run_start_only"
        price_basis_truth = spec.price_basis_truth or "raw_only_provisional"
        temporal_evaluation_mode = PROVISIONAL_TEMPORAL_EVALUATION_MODE
    turnover_policy_family, entry_rank_threshold, exit_rank_threshold = resolve_turnover_policy_payload(strategy_variant)
    return {
        "simulation_spec_version": spec.version,
        "input_row_selector": input_row_selector,
        "required_prediction_columns": (
            ["rank__momentum_score", "regime__benchmark_trend_gate"]
            if strategy_variant_uses_regime_gate(strategy_variant)
            else ["rank__momentum_score"]
        ),
        "accepted_prediction_source_family": "rule_strategy",
        "legacy_accepted_prediction_source_families": ["rule_baseline"],
        "accepted_rule_strategy_variant": strategy_variant,
        "accepted_score_semantics": "ordinal_rank_long_only",
        "accepted_regime_gate_semantics": (
            "benchmark_trend_binary_long_only"
            if strategy_variant_uses_regime_gate(strategy_variant)
            else None
        ),
        "accepted_gate_benchmark_symbol": "SPY" if strategy_variant_uses_regime_gate(strategy_variant) else None,
        "accepted_gate_rule": "month_end_close_gt_10m_sma" if strategy_variant_uses_regime_gate(strategy_variant) else None,
        "accepted_momentum_formula_family": prediction_research_fields["momentum_formula_family"],
        "accepted_gate_formula_family": prediction_research_fields["gate_formula_family"],
        "required_provenance_resolution": (
            PROMOTION_PROVENANCE_REQUIRED if evaluation_mode == "promotion_walk_forward" else None
        ),
        "accepted_turnover_policy_family": turnover_policy_family,
        "accepted_entry_rank_threshold": entry_rank_threshold,
        "accepted_exit_rank_threshold": exit_rank_threshold,
        "fold_handling_mode": fold_handling_mode,
        "capital_reset_policy": capital_reset_policy,
        "decision_rule_family": "ranked_long_only_monthly_rebalance",
        "decision_rule_parameters": {
            "prediction_column": "rank__momentum_score",
            "basket_target_count": 20,
            "ranking_direction": "descending",
            "tie_break_policy": "ticker_ascending",
            "strategy_variant": strategy_variant,
            "regime_gate_column": (
                "regime__benchmark_trend_gate"
                if strategy_variant_uses_regime_gate(strategy_variant)
                else None
            ),
            "gate_off_behavior": "hold_cash" if strategy_variant_uses_regime_gate(strategy_variant) else None,
            "turnover_policy_family": turnover_policy_family,
            "entry_rank_threshold": entry_rank_threshold,
            "exit_rank_threshold": exit_rank_threshold,
        },
        "rebalance_frequency": "monthly",
        "benchmark_symbol": "SPY",
        "action_timing_policy": "next_bar_open",
        "same_bar_action_policy": "disallowed",
        "latency_policy": "one_bar_delay",
        "sizing_policy": {"kind": "equal_weight_basket"},
        "risk_constraint_set": {"max_positions": 20, "shorting_allowed": False},
        "order_model": "market_next_bar_open",
        "fill_model": "full_fill_next_bar_open",
        "fee_model": "none",
        "slippage_model": "none",
        "borrow_model": "none",
        "mark_price_policy": "close",
        "missing_market_data_policy": "fail",
        "forced_liquidation_policy": "none",
        "end_of_run_close_policy": "close_on_last_available_bar",
        "metric_list": [
            "ending_equity",
            "total_return",
            "benchmark_ending_equity",
            "benchmark_total_return",
            "excess_return_vs_benchmark",
        ],
        "determinism_mode": "strict",
        "portfolio_base_currency": "USD",
        "initial_capital": "10000.000000000000",
        "leverage_policy": "cash_only",
        "shorting_policy": "disallowed",
        "basket_target_count": 20,
        "price_basis_truth": price_basis_truth,
        "benchmark_price_basis_truth": price_basis_truth,
        "temporal_evaluation_mode": temporal_evaluation_mode,
        "evaluation_mode": evaluation_mode,
        "decision_clock": "market_calendar_month_end_close",
        **simulation_research_fields,
    }


def get_default_simulation_spec() -> SimulationSpec:
    return SimulationSpec()


def get_default_rule_baseline_simulation_spec(
    *,
    evaluation_mode: str = "provisional_full_history",
    price_basis_truth: str | None = None,
) -> SimulationSpec:
    return SimulationSpec(
        mode="rule_strategy",
        evaluation_mode=evaluation_mode,
        price_basis_truth=price_basis_truth,
        strategy_variant=RULE_STRATEGY_BASELINE_VARIANT,
    )


def get_default_rule_strategy_simulation_spec(
    *,
    strategy_variant: str,
    evaluation_mode: str = "provisional_full_history",
    price_basis_truth: str | None = None,
) -> SimulationSpec:
    return SimulationSpec(
        mode="rule_strategy",
        evaluation_mode=evaluation_mode,
        price_basis_truth=price_basis_truth,
        strategy_variant=strategy_variant,
    )


def get_default_ml_strategy_simulation_spec(
    *,
    ml_strategy_variant: str = ML_STRATEGY_OLS_MONTHLY_VARIANT,
    evaluation_mode: str = ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
) -> SimulationSpec:
    return SimulationSpec(
        mode="ml_strategy",
        evaluation_mode=evaluation_mode,
        strategy_variant=ml_strategy_variant,
    )


def get_simulation_spec(simulation_spec_id: str) -> SimulationSpec:
    specs = (
        get_default_simulation_spec(),
        get_default_ml_strategy_simulation_spec(),
        get_default_ml_strategy_simulation_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
        ),
        get_default_ml_strategy_simulation_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
        ),
        get_default_ml_strategy_simulation_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
            evaluation_mode=ML_EVALUATION_FAMILY_WALK_FORWARD,
        ),
        get_default_ml_strategy_simulation_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
            evaluation_mode=ML_EVALUATION_FAMILY_WALK_FORWARD,
        ),
        get_default_rule_baseline_simulation_spec(evaluation_mode="provisional_full_history"),
        get_default_rule_baseline_simulation_spec(
            evaluation_mode="provisional_full_history",
            price_basis_truth="split_adjusted_verified",
        ),
        get_default_rule_baseline_simulation_spec(
            evaluation_mode="promotion_walk_forward",
            price_basis_truth="raw_only_provisional",
        ),
        get_default_rule_baseline_simulation_spec(evaluation_mode="promotion_walk_forward"),
        get_default_rule_strategy_simulation_spec(
            strategy_variant=RULE_STRATEGY_REGIME_GATED_VARIANT,
            evaluation_mode="provisional_full_history",
        ),
        get_default_rule_strategy_simulation_spec(
            strategy_variant=RULE_STRATEGY_REGIME_GATED_VARIANT,
            evaluation_mode="provisional_full_history",
            price_basis_truth="split_adjusted_verified",
        ),
        get_default_rule_strategy_simulation_spec(
            strategy_variant=RULE_STRATEGY_REGIME_GATED_VARIANT,
            evaluation_mode="promotion_walk_forward",
            price_basis_truth="raw_only_provisional",
        ),
        get_default_rule_strategy_simulation_spec(
            strategy_variant=RULE_STRATEGY_REGIME_GATED_VARIANT,
            evaluation_mode="promotion_walk_forward",
        ),
        get_default_rule_strategy_simulation_spec(
            strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
            evaluation_mode="provisional_full_history",
        ),
        get_default_rule_strategy_simulation_spec(
            strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
            evaluation_mode="provisional_full_history",
            price_basis_truth="split_adjusted_verified",
        ),
        get_default_rule_strategy_simulation_spec(
            strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
            evaluation_mode="promotion_walk_forward",
            price_basis_truth="raw_only_provisional",
        ),
        get_default_rule_strategy_simulation_spec(
            strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
            evaluation_mode="promotion_walk_forward",
        ),
    )
    for spec in specs:
        if simulation_spec_id == spec.simulation_spec_id:
            return spec
    raise KeyError(f"unknown simulation_spec_id: {simulation_spec_id}")


__all__ = [
    "SimulationSpec",
    "ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT",
    "ML_STRATEGY_OLS_MONTHLY_VARIANT",
    "ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT",
    "get_default_simulation_spec",
    "get_default_ml_strategy_simulation_spec",
    "get_default_rule_baseline_simulation_spec",
    "get_default_rule_strategy_simulation_spec",
    "get_simulation_spec",
]
