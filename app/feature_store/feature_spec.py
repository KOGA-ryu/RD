from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.feature_store.ids import build_feature_spec_id
from app.hash_utils import sha256_json
from app.ml_strategy_registry import (
    ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_VARIANT,
)


@dataclass(frozen=True)
class FeatureSpec:
    timeframe: str = "1d"
    version: str = "v1"
    canonical_price_basis: str = "raw"

    @property
    def feature_spec_id(self) -> str:
        return build_feature_spec_id(self.payload)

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
    def payload(self) -> dict[str, Any]:
        return {
            "feature_spec_version": self.version,
            "source_artifact_type": "canonical_bar_set",
            "timeframe": self.timeframe,
            "required_canonical_bar_manifest_fields": {
                "symbol_namespace": "upper_ticker_v1",
                "ts_timezone": "UTC",
                "ts_convention": "bar_end",
                "price_basis": self.canonical_price_basis,
            },
            "required_canonical_bar_columns": [
                "ticker",
                "timeframe",
                "ts",
                "close",
            ],
            "anchor_convention": "bar_close_available_at_as_of_ts",
            "as_of_semantics": "bars_with_ts_lte_as_of_ts_only",
            "window_type": "observed_bar_count",
            "max_lookback_bars": 5,
            "warmup_policy": "exclude_row",
            "null_policy": "no_null_feature_values_in_emitted_rows",
            "missing_input_policy": "fail_on_missing_required_inputs",
            "numeric_input_policy": {
                "close_must_be_strictly_positive": True,
                "non_finite_close_is_error": True,
            },
            "feature_columns": [
                {"name": "close_lag_1", "kind": "lag_close", "bars_back": 1},
                {"name": "close_lag_5", "kind": "lag_close", "bars_back": 5},
                {"name": "return_1", "kind": "simple_return", "bars_back": 1},
                {"name": "return_5", "kind": "simple_return", "bars_back": 5},
                {"name": "rolling_mean_5", "kind": "rolling_mean_close", "window_bars": 5},
                {
                    "name": "rolling_std_5",
                    "kind": "rolling_std_close",
                    "window_bars": 5,
                    "ddof": 0,
                    "stddev_definition": "population",
                },
            ],
            "ordering_rule": "ticker_asc_timeframe_asc_as_of_ts_asc",
        }


def get_default_feature_spec() -> FeatureSpec:
    return FeatureSpec()


def get_default_ml_strategy_feature_spec(*, ml_strategy_variant: str) -> FeatureSpec:
    if ml_strategy_variant == ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT:
        return FeatureSpec(canonical_price_basis="split_adjusted")
    if ml_strategy_variant in {
        ML_STRATEGY_OLS_MONTHLY_VARIANT,
        ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
    }:
        return FeatureSpec()
    raise KeyError(f"unknown ml_strategy_variant: {ml_strategy_variant}")


def get_feature_spec(feature_spec_id: str) -> FeatureSpec:
    candidates = (
        get_default_feature_spec(),
        get_default_ml_strategy_feature_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
        ),
    )
    for candidate in candidates:
        if feature_spec_id == candidate.feature_spec_id:
            return candidate
    raise KeyError(f"unknown feature_spec_id: {feature_spec_id}")


__all__ = [
    "FeatureSpec",
    "get_default_feature_spec",
    "get_default_ml_strategy_feature_spec",
    "get_feature_spec",
]
