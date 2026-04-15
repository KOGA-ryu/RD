from __future__ import annotations

from dataclasses import dataclass

from app.simulation.simulation_spec import SimulationSpec


@dataclass(frozen=True)
class SimulationRunSummary:
    simulation_run_id: str
    prediction_artifact_id: str
    prediction_run_id: str
    model_artifact_id: str | None
    training_run_id: str | None
    dataset_build_id: str | None
    simulation_spec_id: str
    simulation_spec: SimulationSpec
    canonical_bar_set_id: str
    market_data_parent_id: str | None
    input_row_selector: dict[str, object]
    fold_handling_mode: str
    capital_reset_policy: str
    prediction_column_list: tuple[str, ...]
    prediction_source_family: str | None
    rule_strategy_variant: str | None
    ml_strategy_variant: str | None
    promotion_lane_role: str | None
    promotion_lane_role_resolution: str | None
    ml_score_usage_semantics: str | None
    missing_prediction_policy: str | None
    strategy_validity_truth: str | None
    label_formula_family: str | None
    target_horizon_family: str | None
    target_horizon_bars: int | None
    target_alignment_truth: str | None
    evaluation_family: str | None
    valuation_convention: str | None
    score_semantics: str | None
    regime_gate_semantics: str | None
    gate_benchmark_symbol: str | None
    gate_rule: str | None
    turnover_policy_family: str | None
    entry_rank_threshold: int | None
    exit_rank_threshold: int | None
    action_timing_policy: str
    decision_rule_family: str
    sizing_policy: dict[str, object]
    order_model: str
    fill_model: str
    fee_model: str
    slippage_model: str
    mark_price_policy: str
    missing_market_data_policy: str
    determinism_mode: str
    portfolio_base_currency: str
    initial_capital: float
    leverage_policy: str
    shorting_policy: str
    row_count_input: int
    row_count_selected: int
    row_count_selected_by_fold_and_split: dict[str, dict[str, int]]
    excluded_row_count_total: int
    excluded_row_count_by_reason: dict[str, int]
    decision_count_total: int
    order_count_total: int
    rejected_order_count_total: int
    fill_count_total: int
    trade_count_total: int
    benchmark_symbol: str | None
    basket_target_count: int | None
    price_basis_truth: str | None
    benchmark_price_basis_truth: str | None
    temporal_evaluation_mode: str | None
    decision_clock: str | None
    momentum_formula_family: str | None
    gate_formula_family: str | None
    cost_application_truth: str | None
    provenance_resolution: str
    adjusted_verification_status: str | None
    adjusted_verification_reason: str | None
    classification_truth_status: str | None
    promotion_readiness_status: str | None
    promotion_blocker_families: list[str] | None
    promotion_blockers_by_family: dict[str, list[str]] | None
    promotion_blockers: list[str] | None
    benchmark_actionability_status: str | None
    benchmark_actionability_reason: str | None
    walk_forward_fold_manifest: list[dict[str, object]] | None
    walk_forward_fold_manifest_content_hash: str | None
    walk_forward_fold_policy_hash: str | None
    candidate_fold_count: int | None
    realized_fold_count: int | None
    classification_registry_version: str | None
    classification_registry_mode: str | None
    classification_registry_hash: str | None
    portfolio_start_ts: str
    portfolio_end_ts: str
    content_hash: str
    code_version: str | None
    environment_reference: str | None
    run_started_at: str
    run_completed_at: str


@dataclass(frozen=True)
class SimulationSummaryMetric:
    simulation_run_id: str
    metric_name: str
    metric_value: float


@dataclass(frozen=True)
class SimulationDecisionRow:
    simulation_run_id: str
    decision_id: str
    origin_type: str
    origin_observation_id: str | None
    origin_fold_id: str | None
    origin_split_name: str | None
    ticker: str
    timeframe: str
    decision_ts: str
    first_actionable_ts: str
    intended_side: str
    intended_quantity: float
    suppression_reason: str | None


@dataclass(frozen=True)
class SimulationFillRow:
    simulation_run_id: str
    fill_id: str
    order_id: str
    decision_id: str
    origin_type: str
    origin_observation_id: str | None
    origin_fold_id: str | None
    origin_split_name: str | None
    ticker: str
    timeframe: str
    fill_ts: str
    side: str
    fill_price: float
    fill_quantity: float
    fill_notional: float


@dataclass(frozen=True)
class SimulationPositionRow:
    simulation_run_id: str
    event_ts: str
    ticker: str
    timeframe: str
    quantity: float
    market_price: float
    position_value: float
    cash_balance: float
    equity: float


@dataclass(frozen=True)
class SimulationRunVerification:
    simulation_run_id: str
    ok: bool
    issues: tuple[str, ...]


__all__ = [
    "SimulationDecisionRow",
    "SimulationFillRow",
    "SimulationPositionRow",
    "SimulationRunSummary",
    "SimulationRunVerification",
    "SimulationSummaryMetric",
]
