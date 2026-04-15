from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.hash_utils import sha256_json
from app.ml_strategy_registry import (
    ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
    ML_EVALUATION_FAMILY_WALK_FORWARD,
    ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_VARIANT,
    PREDICTION_ARTIFACT_ROLE_ORDINARY,
    PREDICTION_ARTIFACT_ROLE_PROJECTION,
    PREDICTION_STAGE_FAMILY_ORDINARY,
    PREDICTION_STAGE_FAMILY_PROJECTION,
    build_ml_prediction_hardening_fields,
    get_ml_strategy_profile,
)
from app.predictions.ids import build_prediction_spec_id
from app.rule_strategy_registry import build_prediction_research_fields


RULE_BASELINE_RECIPE = "momentum_12_1_monthly_top20_long_only_equal_weight_raw_v1"
RULE_STRATEGY_BASELINE_VARIANT = "momentum_baseline_v1"
RULE_STRATEGY_REGIME_GATED_VARIANT = "momentum_regime_gated_spy_10m_sma_cash_v1"
RULE_STRATEGY_HYSTERESIS_VARIANT = "momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1"
PROMOTION_TEMPORAL_EVALUATION_MODE = "rolling_walk_forward_36m_train_12m_test_1m"
PROVISIONAL_TEMPORAL_EVALUATION_MODE = "full_history_single_stream_non_walk_forward"


@dataclass(frozen=True)
class PredictionSpec:
    version: str = "v1"
    mode: str = "trained_model"
    evaluation_mode: str = "provisional_full_history"
    price_basis_truth: str | None = None
    strategy_variant: str = RULE_STRATEGY_BASELINE_VARIANT
    ml_strategy_variant: str | None = None
    target_horizon_bars: int | None = 5
    target_horizon_family: str | None = None
    target_prediction_column: str | None = None
    label_column: str | None = None
    training_target_column: str | None = None
    label_formula_family: str | None = None
    target_alignment_truth: str | None = None

    @property
    def prediction_spec_id(self) -> str:
        return build_prediction_spec_id(self.payload)

    @property
    def content_hash(self) -> str:
        return sha256_json(self.payload)

    @property
    def feature_column_list(self) -> tuple[str, ...]:
        if self.mode in {"rule_baseline", "rule_strategy"}:
            return ()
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
        if self.mode in {"rule_baseline", "rule_strategy"}:
            if strategy_variant_uses_regime_gate(self.strategy_variant):
                return ("rank__momentum_score", "regime__benchmark_trend_gate")
            return ("rank__momentum_score",)
        if self.mode == "ml_strategy":
            return (get_ml_strategy_profile(self.ml_strategy_variant or ML_STRATEGY_OLS_MONTHLY_VARIANT).prediction_column,)
        if self.target_prediction_column is not None:
            return (self.target_prediction_column,)
        return (f"pred__forward_return_{self.target_horizon_bars}",)

    @property
    def payload(self) -> dict[str, Any]:
        if self.mode in {"rule_baseline", "rule_strategy"}:
            return _build_rule_strategy_payload(self)
        if self.mode == "ml_strategy":
            return _build_ml_strategy_payload(self)
        return {
            "prediction_spec_version": self.version,
            "prediction_source_family": "trained_model",
            "score_semantics": "regression_forward_return",
            "rule_baseline_recipe": None,
            "evaluation_mode": None,
            "input_artifact_type": "dataset_build",
            "prediction_stage_family": PREDICTION_STAGE_FAMILY_ORDINARY,
            "prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_ORDINARY,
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
                    "semantic_description": (
                        f"predicted forward_return_{self.target_horizon_bars} score"
                        if self.target_prediction_column is None
                        else f"predicted {self.target_prediction_column.removeprefix('pred__')} score"
                    ),
                }
            ],
            "class_ordering_policy": None,
            "postprocessing_policy": "none",
            "missing_input_policy": "fail",
            "deployability_policy": "bar_close_available_at_as_of_ts",
            "determinism_mode": "strict",
            "column_naming_policy": "explicit_flat_prediction_columns",
            "label_formula_family": self.label_formula_family,
            "label_column": self.label_column,
            "training_target_column": self.training_target_column,
            "target_horizon_family": self.target_horizon_family,
            "target_horizon_bars": self.target_horizon_bars,
            "target_alignment_truth": self.target_alignment_truth,
            "rebalance_frequency": None,
            "rebalance_calendar_basis": None,
            "basket_target_count": None,
            "benchmark_symbol": None,
            "price_basis_truth": None,
            "temporal_evaluation_mode": None,
            "decision_clock": None,
        }


def _build_ml_strategy_payload(spec: PredictionSpec) -> dict[str, Any]:
    ml_strategy_variant = spec.ml_strategy_variant or ML_STRATEGY_OLS_MONTHLY_VARIANT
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
        "prediction_spec_version": spec.version,
        "prediction_source_family": profile.prediction_source_family,
        "score_semantics": profile.score_semantics,
        "ml_strategy_variant": ml_strategy_variant,
        "ml_score_usage_semantics": profile.ml_score_usage_semantics,
        "missing_prediction_policy": profile.missing_prediction_policy,
        "strategy_validity_truth": profile.strategy_validity_truth,
        "rule_baseline_recipe": None,
        "evaluation_mode": evaluation_mode,
        "input_artifact_type": "prediction_artifact",
        "prediction_stage_family": PREDICTION_STAGE_FAMILY_PROJECTION,
        "prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_PROJECTION,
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
            "decision_ts",
        ],
        "feature_resolution_policy": "strict_model_feature_list",
        "feature_order_policy": "exact_model_feature_order",
        "output_family_list": ["regression_score"],
        "output_column_list": list(spec.output_column_list),
        "output_definitions": [
            {
                "column_name": profile.prediction_column,
                "output_family": "regression_score",
                "output_type": "float",
                "source_rule": "model_regression_output",
                "postprocessing_rule": "none",
                "nullability_rule": "non_null",
                "semantic_description": "trained-model regression output consumed as monthly cross-sectional ranking signal only",
            }
        ],
        "class_ordering_policy": None,
        "postprocessing_policy": "none",
        "missing_input_policy": "fail",
        "deployability_policy": "bar_close_available_at_as_of_ts",
        "determinism_mode": "strict",
        "column_naming_policy": "explicit_flat_prediction_columns",
        "rebalance_frequency": profile.rebalance_frequency,
        "rebalance_calendar_basis": profile.rebalance_calendar_basis,
        "basket_target_count": profile.basket_target_count,
        "benchmark_symbol": profile.benchmark_symbol,
        "price_basis_truth": None,
        "temporal_evaluation_mode": temporal_evaluation_mode,
        "decision_clock": profile.decision_clock,
        "action_timing_policy": profile.action_timing_policy,
        "promotion_readiness_status": promotion_readiness_status,
        **build_ml_prediction_hardening_fields(ml_strategy_variant),
        "evaluation_family": evaluation_family,
    }


def _build_rule_strategy_payload(spec: PredictionSpec) -> dict[str, Any]:
    evaluation_mode = spec.evaluation_mode
    strategy_variant = spec.strategy_variant
    research_fields = build_prediction_research_fields(strategy_variant)
    if evaluation_mode == "promotion_walk_forward":
        input_row_selector = {
            "fold_ids": [],
            "split_names": ["train", "test"],
            "fold_selection_mode": "all_realized_folds",
        }
        price_basis_truth = spec.price_basis_truth or "split_adjusted_verified"
        temporal_evaluation_mode = PROMOTION_TEMPORAL_EVALUATION_MODE
    else:
        input_row_selector = {
            "fold_ids": ["fold_000"],
            "split_names": ["test"],
        }
        price_basis_truth = spec.price_basis_truth or "raw_only_provisional"
        temporal_evaluation_mode = PROVISIONAL_TEMPORAL_EVALUATION_MODE
    turnover_policy_family, entry_rank_threshold, exit_rank_threshold = resolve_turnover_policy_payload(spec.strategy_variant)
    return {
        "prediction_spec_version": spec.version,
        "prediction_source_family": "rule_strategy",
        "rule_strategy_variant": strategy_variant,
        "score_semantics": "ordinal_rank_long_only",
        "rule_baseline_recipe": RULE_BASELINE_RECIPE if strategy_variant == RULE_STRATEGY_BASELINE_VARIANT else None,
        "regime_gate_semantics": (
            "benchmark_trend_binary_long_only"
            if strategy_variant_uses_regime_gate(strategy_variant)
            else None
        ),
        "gate_benchmark_symbol": "SPY" if strategy_variant_uses_regime_gate(strategy_variant) else None,
        "gate_rule": "month_end_close_gt_10m_sma" if strategy_variant_uses_regime_gate(strategy_variant) else None,
        "turnover_policy_family": turnover_policy_family,
        "entry_rank_threshold": entry_rank_threshold,
        "exit_rank_threshold": exit_rank_threshold,
        "evaluation_mode": evaluation_mode,
        "input_artifact_type": "market_data_parent",
        "input_row_selector": input_row_selector,
        "required_control_columns": [
            "observation_id",
            "fold_id",
            "split_name",
            "ticker",
            "timeframe",
            "decision_ts",
        ],
        "feature_resolution_policy": "no_features_rule_score",
        "feature_order_policy": "none",
        "output_family_list": ["ordinal_rank_score"],
        "output_column_list": list(spec.output_column_list),
        "output_definitions": [
            {
                "column_name": "rank__momentum_score",
                "output_family": "ordinal_rank_score",
                "output_type": "float",
                "source_rule": "rule_baseline_monthly_momentum_12_1",
                "postprocessing_rule": "none",
                "nullability_rule": "non_null",
                "semantic_description": "ordinal long-only cross-sectional desirability score",
            },
            *(
                [
                    {
                        "column_name": "regime__benchmark_trend_gate",
                        "output_family": "binary_gate",
                        "output_type": "integer",
                        "source_rule": "benchmark_month_end_close_gt_10m_sma",
                        "postprocessing_rule": "none",
                        "nullability_rule": "non_null",
                        "semantic_description": "1 when SPY month-end close is strictly above its 10-month SMA, else 0",
                    }
                ]
                if strategy_variant_uses_regime_gate(strategy_variant)
                else []
            ),
        ],
        "class_ordering_policy": None,
        "postprocessing_policy": "none",
        "missing_input_policy": "fail",
        "deployability_policy": "bar_close_available_at_as_of_ts",
        "determinism_mode": "strict",
        "column_naming_policy": "explicit_flat_prediction_columns",
        "rebalance_frequency": "monthly",
        "rebalance_calendar_basis": "market_calendar_month_end",
        "basket_target_count": 20,
        "benchmark_symbol": "SPY",
        "price_basis_truth": price_basis_truth,
        "temporal_evaluation_mode": temporal_evaluation_mode,
        "decision_clock": "market_calendar_month_end_close",
        **research_fields,
    }


def strategy_variant_uses_regime_gate(strategy_variant: str) -> bool:
    return strategy_variant in {
        RULE_STRATEGY_REGIME_GATED_VARIANT,
        RULE_STRATEGY_HYSTERESIS_VARIANT,
    }


def resolve_turnover_policy_payload(strategy_variant: str) -> tuple[str, int | None, int | None]:
    if strategy_variant == RULE_STRATEGY_HYSTERESIS_VARIANT:
        return ("rank_hysteresis", 20, 30)
    return ("none", None, None)


def get_default_prediction_spec(*, target_horizon_bars: int = 5) -> PredictionSpec:
    return PredictionSpec(target_horizon_bars=target_horizon_bars)


def get_default_model_prediction_spec(
    *,
    target_horizon_bars: int = 5,
    target_prediction_column: str | None = None,
    label_column: str | None = None,
    training_target_column: str | None = None,
    target_horizon_family: str | None = None,
    label_formula_family: str | None = None,
    target_alignment_truth: str | None = None,
) -> PredictionSpec:
    return PredictionSpec(
        target_horizon_bars=target_horizon_bars,
        target_prediction_column=target_prediction_column,
        label_column=label_column,
        training_target_column=training_target_column,
        target_horizon_family=target_horizon_family,
        label_formula_family=label_formula_family,
        target_alignment_truth=target_alignment_truth,
    )


def get_default_ml_strategy_model_prediction_spec(*, ml_strategy_variant: str) -> PredictionSpec:
    profile = get_ml_strategy_profile(ml_strategy_variant)
    return get_default_model_prediction_spec(
        target_horizon_bars=profile.target_horizon_bars if profile.target_horizon_bars is not None else 5,
        target_prediction_column=profile.prediction_column,
        label_column=profile.label_column,
        training_target_column=profile.training_target_column,
        target_horizon_family=profile.target_horizon_family,
        label_formula_family=profile.label_formula_family,
        target_alignment_truth=profile.target_alignment_truth,
    )


def get_default_rule_baseline_prediction_spec(
    *,
    evaluation_mode: str = "provisional_full_history",
    price_basis_truth: str | None = None,
) -> PredictionSpec:
    return PredictionSpec(
        mode="rule_strategy",
        evaluation_mode=evaluation_mode,
        price_basis_truth=price_basis_truth,
        strategy_variant=RULE_STRATEGY_BASELINE_VARIANT,
    )


def get_default_rule_strategy_prediction_spec(
    *,
    strategy_variant: str,
    evaluation_mode: str = "provisional_full_history",
    price_basis_truth: str | None = None,
) -> PredictionSpec:
    return PredictionSpec(
        mode="rule_strategy",
        evaluation_mode=evaluation_mode,
        price_basis_truth=price_basis_truth,
        strategy_variant=strategy_variant,
    )


def get_default_ml_strategy_prediction_spec(
    *,
    ml_strategy_variant: str = ML_STRATEGY_OLS_MONTHLY_VARIANT,
    evaluation_mode: str = ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
) -> PredictionSpec:
    return PredictionSpec(
        mode="ml_strategy",
        evaluation_mode=evaluation_mode,
        ml_strategy_variant=ml_strategy_variant,
    )


def get_prediction_spec(prediction_spec_id: str) -> PredictionSpec:
    specs = (
        get_default_prediction_spec(),
        get_default_ml_strategy_model_prediction_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_MONTHLY_VARIANT
        ),
        get_default_ml_strategy_model_prediction_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT
        ),
        get_default_ml_strategy_model_prediction_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
        ),
        get_default_ml_strategy_prediction_spec(),
        get_default_ml_strategy_prediction_spec(
            ml_strategy_variant="ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1"
        ),
        get_default_ml_strategy_prediction_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT
        ),
        get_default_ml_strategy_prediction_spec(
            ml_strategy_variant="ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1",
            evaluation_mode=ML_EVALUATION_FAMILY_WALK_FORWARD,
        ),
        get_default_ml_strategy_prediction_spec(
            ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
            evaluation_mode=ML_EVALUATION_FAMILY_WALK_FORWARD,
        ),
        get_default_rule_baseline_prediction_spec(evaluation_mode="provisional_full_history"),
        get_default_rule_baseline_prediction_spec(
            evaluation_mode="provisional_full_history",
            price_basis_truth="split_adjusted_verified",
        ),
        get_default_rule_baseline_prediction_spec(
            evaluation_mode="promotion_walk_forward",
            price_basis_truth="raw_only_provisional",
        ),
        get_default_rule_baseline_prediction_spec(evaluation_mode="promotion_walk_forward"),
        get_default_rule_strategy_prediction_spec(
            strategy_variant=RULE_STRATEGY_REGIME_GATED_VARIANT,
            evaluation_mode="provisional_full_history",
        ),
        get_default_rule_strategy_prediction_spec(
            strategy_variant=RULE_STRATEGY_REGIME_GATED_VARIANT,
            evaluation_mode="provisional_full_history",
            price_basis_truth="split_adjusted_verified",
        ),
        get_default_rule_strategy_prediction_spec(
            strategy_variant=RULE_STRATEGY_REGIME_GATED_VARIANT,
            evaluation_mode="promotion_walk_forward",
            price_basis_truth="raw_only_provisional",
        ),
        get_default_rule_strategy_prediction_spec(
            strategy_variant=RULE_STRATEGY_REGIME_GATED_VARIANT,
            evaluation_mode="promotion_walk_forward",
        ),
        get_default_rule_strategy_prediction_spec(
            strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
            evaluation_mode="provisional_full_history",
        ),
        get_default_rule_strategy_prediction_spec(
            strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
            evaluation_mode="provisional_full_history",
            price_basis_truth="split_adjusted_verified",
        ),
        get_default_rule_strategy_prediction_spec(
            strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
            evaluation_mode="promotion_walk_forward",
            price_basis_truth="raw_only_provisional",
        ),
        get_default_rule_strategy_prediction_spec(
            strategy_variant=RULE_STRATEGY_HYSTERESIS_VARIANT,
            evaluation_mode="promotion_walk_forward",
        ),
    )
    for spec in specs:
        if prediction_spec_id == spec.prediction_spec_id:
            return spec
    raise KeyError(f"unknown prediction_spec_id: {prediction_spec_id}")


__all__ = [
    "PROMOTION_TEMPORAL_EVALUATION_MODE",
    "PROVISIONAL_TEMPORAL_EVALUATION_MODE",
    "PredictionSpec",
    "ML_STRATEGY_OLS_MONTHLY_VARIANT",
    "RULE_BASELINE_RECIPE",
    "RULE_STRATEGY_BASELINE_VARIANT",
    "RULE_STRATEGY_HYSTERESIS_VARIANT",
    "RULE_STRATEGY_REGIME_GATED_VARIANT",
    "get_default_prediction_spec",
    "get_default_ml_strategy_prediction_spec",
    "get_default_ml_strategy_model_prediction_spec",
    "get_default_model_prediction_spec",
    "get_default_rule_baseline_prediction_spec",
    "get_default_rule_strategy_prediction_spec",
    "get_prediction_spec",
    "resolve_turnover_policy_payload",
    "strategy_variant_uses_regime_gate",
]
