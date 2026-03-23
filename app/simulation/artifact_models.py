from __future__ import annotations

from dataclasses import dataclass

from app.simulation.simulation_spec import SimulationSpec


@dataclass(frozen=True)
class SimulationRunSummary:
    simulation_run_id: str
    prediction_artifact_id: str
    prediction_run_id: str
    model_artifact_id: str
    training_run_id: str
    dataset_build_id: str
    simulation_spec_id: str
    simulation_spec: SimulationSpec
    canonical_bar_set_id: str
    input_row_selector: dict[str, object]
    fold_handling_mode: str
    capital_reset_policy: str
    prediction_column_list: tuple[str, ...]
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
