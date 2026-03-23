from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.market_data.ids import sha256_json
from app.training.ids import build_training_spec_id


@dataclass(frozen=True)
class TrainingSpec:
    version: str = "v1"

    @property
    def training_spec_id(self) -> str:
        return build_training_spec_id(self.payload)

    @property
    def content_hash(self) -> str:
        return sha256_json(self.payload)

    @property
    def feature_column_list(self) -> tuple[str, ...]:
        return (
            "f__close_lag_1",
            "f__close_lag_5",
            "f__return_1",
            "f__return_5",
            "f__rolling_mean_5",
            "f__rolling_std_5",
        )

    @property
    def target_column_list(self) -> tuple[str, ...]:
        return ("y__forward_return_5",)

    @property
    def payload(self) -> dict[str, Any]:
        return {
            "training_spec_version": self.version,
            "objective_family": "regression",
            "model_family": "ordinary_least_squares_linear_regression",
            "implementation_library": "rudedude_internal",
            "estimator_class": "ols_closed_form_v1",
            "core_estimator_parameters": {"fit_intercept": True},
            "target_column_selection_rule": {
                "kind": "explicit_single_column",
                "column": self.target_column_list[0],
            },
            "feature_column_selection_rule": {
                "kind": "explicit_ordered_list",
                "columns": list(self.feature_column_list),
            },
            "sample_weight_column": None,
            "group_id_column": None,
            "row_filter_rule": None,
            "null_handling_strategy": "fail_on_nulls_in_required_columns",
            "fold_execution_mode": "single_fold_holdout",
            "fit_split_names": ["train"],
            "selection_split_names": [],
            "report_split_names": ["train", "test"],
            "test_metrics_produced": True,
            "train_transform_chain": [],
            "candidate_generation_policy": "single_candidate_only",
            "hyperparameter_search_policy": None,
            "early_stopping_policy": None,
            "metric_list": ["mae", "mse"],
            "primary_selection_metric": "none",
            "metric_direction": "none_required_single_candidate",
            "tie_break_rule": "none_required_single_candidate",
            "final_refit_policy": "none",
            "random_seed_policy": "none_required_deterministic_solver",
            "determinism_mode": "strict",
            "required_model_artifact_format": "json",
        }


def get_default_training_spec() -> TrainingSpec:
    return TrainingSpec()


def get_training_spec(training_spec_id: str) -> TrainingSpec:
    default_spec = get_default_training_spec()
    if training_spec_id != default_spec.training_spec_id:
        raise KeyError(f"unknown training_spec_id: {training_spec_id}")
    return default_spec


__all__ = [
    "TrainingSpec",
    "get_default_training_spec",
    "get_training_spec",
]
