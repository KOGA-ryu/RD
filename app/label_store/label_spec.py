from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from app.label_store.ids import build_label_spec_id
from app.ml_strategy_registry import get_ml_strategy_profile


@dataclass(frozen=True)
class LabelSpec:
    timeframe: str = "1d"
    version: str = "v1"
    target_family: str = "forward_return"
    target_horizon_bars: int | None = 5

    @property
    def label_spec_id(self) -> str:
        return build_label_spec_id(self.payload)

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(
            json.dumps(self.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        ).hexdigest()

    @property
    def label_column_list(self) -> tuple[str, ...]:
        if self.target_family == "forward_return":
            if self.target_horizon_bars is None:
                raise ValueError("target_horizon_bars is required for forward_return labels")
            return (f"forward_return_{self.target_horizon_bars}",)
        if self.target_family == "action_hold_monthly":
            return ("action_hold_monthly_return",)
        raise ValueError(f"unsupported label target_family: {self.target_family}")

    @property
    def payload(self) -> dict[str, Any]:
        if self.target_family == "action_hold_monthly":
            return {
                "label_spec_version": self.version,
                "source_artifact_type": "canonical_bar_set",
                "timeframe": self.timeframe,
                "required_canonical_bar_manifest_fields": {
                    "symbol_namespace": "upper_ticker_v1",
                    "ts_timezone": "UTC",
                    "ts_convention": "bar_end",
                    "price_basis": "split_adjusted",
                },
                "required_canonical_bar_columns": [
                    "ticker",
                    "timeframe",
                    "ts",
                    "open",
                    "close",
                ],
                "as_of_semantics": "row_anchor_ts",
                "anchor_convention": "month_end_decision_row_close_anchor",
                "anchor_baseline_rule": "next_open_to_next_rebalance_open",
                "horizon_family": "monthly_rebalance_action_aligned",
                "horizon_parameters": {
                    "decision_spacing": "next_month_end",
                    "entry_anchor": "next_trading_day_open",
                    "exit_anchor": "next_month_end_next_trading_day_open",
                },
                "resolution_policy": "fixed_rebalance_window",
                "incomplete_horizon_policy": "exclude_row",
                "missing_input_policy": "fail_on_missing_required_inputs",
                "numeric_input_policy": {
                    "open_must_be_strictly_positive": True,
                    "close_must_be_strictly_positive": True,
                    "non_finite_open_is_error": True,
                    "non_finite_close_is_error": True,
                },
                "label_columns": [
                    {
                        "name": "action_hold_monthly_return",
                        "kind": "next_open_to_next_rebalance_open_simple_return",
                    }
                ],
                "ordering_rule": "ticker_asc_timeframe_asc_as_of_ts_asc",
            }
        return {
            "label_spec_version": self.version,
            "source_artifact_type": "canonical_bar_set",
            "timeframe": self.timeframe,
            "required_canonical_bar_manifest_fields": {
                "symbol_namespace": "upper_ticker_v1",
                "ts_timezone": "UTC",
                "ts_convention": "bar_end",
                "price_basis": "raw",
            },
            "required_canonical_bar_columns": [
                "ticker",
                "timeframe",
                "ts",
                "close",
            ],
            "as_of_semantics": "row_anchor_ts",
            "anchor_convention": "current_bar_close_at_as_of_ts",
            "anchor_baseline_rule": "close_at_as_of_ts",
            "horizon_family": "observed_bar_count_forward",
            "horizon_parameters": {
                "future_bars": self.target_horizon_bars,
            },
            "resolution_policy": "fixed_horizon",
            "incomplete_horizon_policy": "exclude_row",
            "missing_input_policy": "fail_on_missing_required_inputs",
            "numeric_input_policy": {
                "close_must_be_strictly_positive": True,
                "non_finite_close_is_error": True,
            },
            "label_columns": [
                {
                    "name": self.label_column_list[0],
                    "kind": "simple_forward_return",
                    "future_bars": self.target_horizon_bars,
                }
            ],
            "ordering_rule": "ticker_asc_timeframe_asc_as_of_ts_asc",
        }


def get_default_label_spec(*, target_horizon_bars: int = 5) -> LabelSpec:
    return LabelSpec(target_family="forward_return", target_horizon_bars=target_horizon_bars)


def get_default_ml_strategy_label_spec(*, ml_strategy_variant: str) -> LabelSpec:
    profile = get_ml_strategy_profile(ml_strategy_variant)
    if profile.target_horizon_family == "monthly_rebalance_action_aligned":
        return LabelSpec(target_family="action_hold_monthly", target_horizon_bars=None)
    return LabelSpec(target_family="forward_return", target_horizon_bars=profile.target_horizon_bars)


def get_label_spec(label_spec_id: str) -> LabelSpec:
    for future_bars in (5, 20):
        candidate = get_default_label_spec(target_horizon_bars=future_bars)
        if label_spec_id == candidate.label_spec_id:
            return candidate
    candidate = LabelSpec(target_family="action_hold_monthly", target_horizon_bars=None)
    if label_spec_id == candidate.label_spec_id:
        return candidate
    raise KeyError(f"unknown label_spec_id: {label_spec_id}")


__all__ = [
    "LabelSpec",
    "get_default_label_spec",
    "get_default_ml_strategy_label_spec",
    "get_label_spec",
]
