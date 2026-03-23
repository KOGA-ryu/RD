from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.dataset_builder.ids import build_dataset_spec_id
from app.market_data.ids import sha256_json


@dataclass(frozen=True)
class DatasetSpec:
    version: str = "v1"

    @property
    def dataset_spec_id(self) -> str:
        return build_dataset_spec_id(self.payload)

    @property
    def content_hash(self) -> str:
        return sha256_json(self.payload)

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
        return ("forward_return_5",)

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
            "row_eligibility_policy": "strict_inner_join_presence_and_null_policy",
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


def get_default_dataset_spec() -> DatasetSpec:
    return DatasetSpec()


def get_dataset_spec(dataset_spec_id: str) -> DatasetSpec:
    default_spec = get_default_dataset_spec()
    if dataset_spec_id != default_spec.dataset_spec_id:
        raise KeyError(f"unknown dataset_spec_id: {dataset_spec_id}")
    return default_spec


__all__ = [
    "DatasetSpec",
    "get_dataset_spec",
    "get_default_dataset_spec",
]
