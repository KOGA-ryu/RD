from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.market_data.ids import sha256_json
from app.simulation.ids import build_simulation_spec_id


@dataclass(frozen=True)
class SimulationSpec:
    version: str = "v1"

    @property
    def simulation_spec_id(self) -> str:
        return build_simulation_spec_id(self.payload)

    @property
    def content_hash(self) -> str:
        return sha256_json(self.payload)

    @property
    def payload(self) -> dict[str, Any]:
        return {
            "simulation_spec_version": self.version,
            "input_row_selector": {
                "fold_ids": ["fold_000"],
                "split_names": ["test"],
            },
            "required_prediction_columns": ["pred__forward_return_5"],
            "fold_handling_mode": "single_fold_only",
            "capital_reset_policy": "single_run_start_only",
            "decision_rule_family": "threshold_long_only",
            "decision_rule_parameters": {
                "prediction_column": "pred__forward_return_5",
                "threshold_gt": 0.0,
            },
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
        }


def get_default_simulation_spec() -> SimulationSpec:
    return SimulationSpec()


def get_simulation_spec(simulation_spec_id: str) -> SimulationSpec:
    default_spec = get_default_simulation_spec()
    if simulation_spec_id != default_spec.simulation_spec_id:
        raise KeyError(f"unknown simulation_spec_id: {simulation_spec_id}")
    return default_spec


__all__ = [
    "SimulationSpec",
    "get_default_simulation_spec",
    "get_simulation_spec",
]
