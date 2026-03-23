from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.market_data.ids import sha256_json
from app.predictions.ids import build_prediction_spec_id


@dataclass(frozen=True)
class PredictionSpec:
    version: str = "v1"

    @property
    def prediction_spec_id(self) -> str:
        return build_prediction_spec_id(self.payload)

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
    def output_column_list(self) -> tuple[str, ...]:
        return ("pred__forward_return_5",)

    @property
    def payload(self) -> dict[str, Any]:
        return {
            "prediction_spec_version": self.version,
            "input_artifact_type": "dataset_build",
            "input_row_selector": {
                "fold_ids": ["fold_000"],
                "split_names": ["test"],
            },
            "required_control_columns": [
                "observation_id",
                "fold_id",
                "split_name",
                "ticker",
                "timeframe",
                "as_of_ts",
            ],
            "feature_resolution_policy": "strict_model_feature_list",
            "feature_order_policy": "exact_model_feature_order",
            "output_family_list": ["regression_score"],
            "output_column_list": list(self.output_column_list),
            "output_definitions": [
                {
                    "column_name": self.output_column_list[0],
                    "output_family": "regression_score",
                    "output_type": "float",
                    "source_rule": "model_regression_output",
                    "postprocessing_rule": "none",
                    "nullability_rule": "non_null",
                    "semantic_description": "predicted forward_return_5 score",
                }
            ],
            "class_ordering_policy": None,
            "postprocessing_policy": "none",
            "missing_input_policy": "fail",
            "deployability_policy": "bar_close_available_at_as_of_ts",
            "determinism_mode": "strict",
            "column_naming_policy": "explicit_flat_prediction_columns",
        }


def get_default_prediction_spec() -> PredictionSpec:
    return PredictionSpec()


def get_prediction_spec(prediction_spec_id: str) -> PredictionSpec:
    default_spec = get_default_prediction_spec()
    if prediction_spec_id != default_spec.prediction_spec_id:
        raise KeyError(f"unknown prediction_spec_id: {prediction_spec_id}")
    return default_spec


__all__ = [
    "PredictionSpec",
    "get_default_prediction_spec",
    "get_prediction_spec",
]
