from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from app.dataset_builder.ids import build_dataset_spec_id
from app.ml_strategy_registry import get_ml_strategy_profile


@dataclass(frozen=True)
class DatasetSpec:
    version: str = "v1"
    target_family: str = "forward_return"
    target_horizon_bars: int | None = 5

    @property
    def dataset_spec_id(self) -> str:
        return build_dataset_spec_id(self.payload)

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(
            json.dumps(self.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        ).hexdigest()

    @property
    def feature_column_list(self) -> tuple[str, ...]:
        return (
            "close_lag_1",
            "close_lag_5",
            "return_1",
            "return_5",
            "rolling_mean_5",
            "rolling_std_5",
        )

    @property
    def label_column_list(self) -> tuple[str, ...]:
        if self.target_family == "forward_return":
            if self.target_horizon_bars is None:
                raise ValueError("target_horizon_bars is required for forward_return datasets")
            return (f"forward_return_{self.target_horizon_bars}",)
        if self.target_family == "action_hold_monthly":
            return ("action_hold_monthly_return",)
        raise ValueError(f"unsupported dataset target_family: {self.target_family}")

    @property
    def payload(self) -> dict[str, Any]:
        return {
            "dataset_spec_version": self.version,
            "task_family": "regression",
            "feature_selection_rule": {
                "kind": "explicit_allowlist",
                "columns": list(self.feature_column_list),
            },
            "label_selection_rule": {
                "kind": "explicit_allowlist",
                "columns": list(self.label_column_list),
            },
            "required_control_columns": [
                "ticker",
                "timeframe",
                "as_of_ts",
                "label_window_start_ts",
                "label_window_end_ts",
            ],
            "passthrough_column_policy": "none",
            "row_universe_rule": "all_rows_from_compatible_parents",
            "row_filter_rule_set": "none",
            "null_policy": "exclude_if_required_feature_or_label_missing",
            "row_eligibility_policy": (
                "strict_inner_join_presence_null_policy_and_full_action_window_containment"
                if self.target_family == "action_hold_monthly"
                else "strict_inner_join_presence_and_null_policy"
            ),
            "duplicate_key_policy": "fail",
            "output_column_naming_policy": {
                "feature_prefix": "f__",
                "label_prefix": "y__",
                "collision_policy": "fail",
            },
            "ordering_rule": "as_of_ts_asc_then_ticker_asc",
            "split_compatibility_policy": "time_aware_single_holdout_allowed",
            "sample_weight_rule": "none",
            "group_id_rule": "none",
        }


def get_default_dataset_spec(*, target_horizon_bars: int = 5) -> DatasetSpec:
    return DatasetSpec(target_family="forward_return", target_horizon_bars=target_horizon_bars)


def get_default_ml_strategy_dataset_spec(*, ml_strategy_variant: str) -> DatasetSpec:
    profile = get_ml_strategy_profile(ml_strategy_variant)
    if profile.target_horizon_family == "monthly_rebalance_action_aligned":
        return DatasetSpec(target_family="action_hold_monthly", target_horizon_bars=None)
    return DatasetSpec(target_family="forward_return", target_horizon_bars=profile.target_horizon_bars)


def get_dataset_spec(dataset_spec_id: str) -> DatasetSpec:
    for future_bars in (5, 20):
        candidate = get_default_dataset_spec(target_horizon_bars=future_bars)
        if dataset_spec_id == candidate.dataset_spec_id:
            return candidate
    candidate = DatasetSpec(target_family="action_hold_monthly", target_horizon_bars=None)
    if dataset_spec_id == candidate.dataset_spec_id:
        return candidate
    raise KeyError(f"unknown dataset_spec_id: {dataset_spec_id}")


__all__ = [
    "DatasetSpec",
    "get_dataset_spec",
    "get_default_dataset_spec",
    "get_default_ml_strategy_dataset_spec",
]
