from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


ML_STRATEGY_OLS_MONTHLY_VARIANT = "ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1"
ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT = "ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1"
ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT = "ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1"
PROMOTION_LANE_ROLE_BRIDGE = "bridge"
PROMOTION_LANE_ROLE_COMPARISON_ONLY = "comparison_only"
PROMOTION_LANE_ROLE_CANDIDATE = "promotion_candidate_in_principle"
PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT = "explicit"
PROMOTION_LANE_ROLE_RESOLUTION_REGISTRY_DERIVED = "registry_derived"
ML_STRATEGY_VALIDITY_TRUTH = "harness_compatibility_only_not_monthly_research_validated"
ML_EVALUATION_FAMILY_LATEST_HOLDOUT = "latest_holdout_single_fold_only"
ML_EVALUATION_FAMILY_WALK_FORWARD = "rolling_walk_forward_36m_train_12m_test_1m"
PROVENANCE_RESOLUTION_EXPLICIT = "explicit"
PROVENANCE_RESOLUTION_UNRESOLVED = "unresolved"
PREDICTION_STAGE_FAMILY_ORDINARY = "ordinary_model_scoring"
PREDICTION_STAGE_FAMILY_PROJECTION = "ml_strategy_month_end_projection"
PREDICTION_ARTIFACT_ROLE_ORDINARY = "ordinary_model_output"
PREDICTION_ARTIFACT_ROLE_PROJECTION = "strategy_month_end_projection"
ML_PREDICTION_HARDENING_FIELDS = (
    "label_formula_family",
    "target_horizon_bars",
    "target_alignment_truth",
    "evaluation_family",
    "valuation_convention",
    "cost_application_truth",
)
ML_SIMULATION_HARDENING_FIELDS = ML_PREDICTION_HARDENING_FIELDS


@dataclass(frozen=True)
class MLStrategyProfile:
    ml_strategy_variant: str
    promotion_lane_role: str
    prediction_source_family: str
    score_semantics: str
    prediction_column: str
    ml_score_usage_semantics: str
    missing_prediction_policy: str
    decision_clock: str
    action_timing_policy: str
    rebalance_frequency: str
    rebalance_calendar_basis: str
    basket_target_count: int
    benchmark_symbol: str
    temporal_evaluation_mode: str
    promotion_readiness_status: str
    strategy_validity_truth: str
    label_column: str
    training_target_column: str
    label_formula_family: str
    target_horizon_family: str
    target_horizon_bars: int | None
    target_alignment_truth: str
    evaluation_family: str
    valuation_convention: str
    cost_application_truth: str
    legacy_normalization_allowed: bool


_ML_STRATEGY_PROFILES: dict[str, MLStrategyProfile] = {
    ML_STRATEGY_OLS_MONTHLY_VARIANT: MLStrategyProfile(
        ml_strategy_variant=ML_STRATEGY_OLS_MONTHLY_VARIANT,
        promotion_lane_role=PROMOTION_LANE_ROLE_BRIDGE,
        prediction_source_family="trained_model",
        score_semantics="regression_forward_return",
        prediction_column="pred__forward_return_5",
        ml_score_usage_semantics="monthly_cross_sectional_ranking_only",
        missing_prediction_policy="exclude_and_count",
        decision_clock="market_calendar_month_end_close",
        action_timing_policy="next_bar_open",
        rebalance_frequency="monthly",
        rebalance_calendar_basis="market_calendar_month_end",
        basket_target_count=20,
        benchmark_symbol="SPY",
        temporal_evaluation_mode=ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
        promotion_readiness_status="not_promotion_ready",
        strategy_validity_truth=ML_STRATEGY_VALIDITY_TRUTH,
        label_column="forward_return_5",
        training_target_column="y__forward_return_5",
        label_formula_family="forward_return_5_simple_return",
        target_horizon_family="observed_bar_count_forward",
        target_horizon_bars=5,
        target_alignment_truth="bridge_only_not_monthly_aligned",
        evaluation_family=ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
        valuation_convention="close_mark_to_market",
        cost_application_truth="diagnostic_post_simulation_overlay_only",
        legacy_normalization_allowed=False,
    ),
    ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT: MLStrategyProfile(
        ml_strategy_variant=ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
        promotion_lane_role=PROMOTION_LANE_ROLE_COMPARISON_ONLY,
        prediction_source_family="trained_model",
        score_semantics="regression_forward_return",
        prediction_column="pred__forward_return_20",
        ml_score_usage_semantics="monthly_cross_sectional_ranking_only",
        missing_prediction_policy="exclude_and_count",
        decision_clock="market_calendar_month_end_close",
        action_timing_policy="next_bar_open",
        rebalance_frequency="monthly",
        rebalance_calendar_basis="market_calendar_month_end",
        basket_target_count=20,
        benchmark_symbol="SPY",
        temporal_evaluation_mode=ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
        promotion_readiness_status="blocked",
        strategy_validity_truth="monthly_target_horizon_aligned_candidate",
        label_column="forward_return_20",
        training_target_column="y__forward_return_20",
        label_formula_family="forward_return_20_simple_return",
        target_horizon_family="observed_bar_count_forward",
        target_horizon_bars=20,
        target_alignment_truth="monthly_proxy_20_bar_close_to_close_not_calendar_month_exact",
        evaluation_family=ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
        valuation_convention="close_mark_to_market",
        cost_application_truth="diagnostic_post_simulation_overlay_only",
        legacy_normalization_allowed=False,
    ),
    ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT: MLStrategyProfile(
        ml_strategy_variant=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
        promotion_lane_role=PROMOTION_LANE_ROLE_CANDIDATE,
        prediction_source_family="trained_model",
        score_semantics="regression_forward_return",
        prediction_column="pred__action_hold_monthly_return",
        ml_score_usage_semantics="monthly_cross_sectional_ranking_only",
        missing_prediction_policy="exclude_and_count",
        decision_clock="market_calendar_month_end_close",
        action_timing_policy="next_bar_open",
        rebalance_frequency="monthly",
        rebalance_calendar_basis="market_calendar_month_end",
        basket_target_count=20,
        benchmark_symbol="SPY",
        temporal_evaluation_mode=ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
        promotion_readiness_status="blocked",
        strategy_validity_truth="action_aligned_monthly_candidate",
        label_column="action_hold_monthly_return",
        training_target_column="y__action_hold_monthly_return",
        label_formula_family="next_open_to_next_rebalance_open_simple_return",
        target_horizon_family="monthly_rebalance_action_aligned",
        target_horizon_bars=None,
        target_alignment_truth="action_aligned_monthly_rebalance_exact",
        evaluation_family=ML_EVALUATION_FAMILY_LATEST_HOLDOUT,
        valuation_convention="next_rebalance_open_to_next_rebalance_open",
        cost_application_truth="diagnostic_post_simulation_overlay_only",
        legacy_normalization_allowed=False,
    ),
}


def list_ml_strategy_variants() -> tuple[str, ...]:
    return tuple(_ML_STRATEGY_PROFILES.keys())


def list_promotion_candidate_ml_strategy_variants() -> tuple[str, ...]:
    return tuple(
        profile.ml_strategy_variant
        for profile in _ML_STRATEGY_PROFILES.values()
        if profile.promotion_lane_role == PROMOTION_LANE_ROLE_CANDIDATE
    )


def get_ml_strategy_profile(ml_strategy_variant: str) -> MLStrategyProfile:
    try:
        return _ML_STRATEGY_PROFILES[ml_strategy_variant]
    except KeyError as exc:
        raise KeyError(f"unknown ml_strategy_variant: {ml_strategy_variant}") from exc


def resolve_ml_strategy_variant(payload: Mapping[str, Any]) -> str | None:
    variant = payload.get("ml_strategy_variant")
    if variant is None:
        return None
    return str(variant)


def build_ml_strategy_fields(ml_strategy_variant: str) -> dict[str, Any]:
    profile = get_ml_strategy_profile(ml_strategy_variant)
    return {
        "ml_strategy_variant": profile.ml_strategy_variant,
        "ml_score_usage_semantics": profile.ml_score_usage_semantics,
        "missing_prediction_policy": profile.missing_prediction_policy,
        "decision_clock": profile.decision_clock,
        "action_timing_policy": profile.action_timing_policy,
        "rebalance_frequency": profile.rebalance_frequency,
        "rebalance_calendar_basis": profile.rebalance_calendar_basis,
        "basket_target_count": profile.basket_target_count,
        "benchmark_symbol": profile.benchmark_symbol,
        "temporal_evaluation_mode": profile.temporal_evaluation_mode,
        "promotion_readiness_status": profile.promotion_readiness_status,
        "strategy_validity_truth": profile.strategy_validity_truth,
        "prediction_stage_family": PREDICTION_STAGE_FAMILY_PROJECTION,
        "prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_PROJECTION,
        "label_column": profile.label_column,
        "training_target_column": profile.training_target_column,
        "label_formula_family": profile.label_formula_family,
        "target_horizon_family": profile.target_horizon_family,
        "target_horizon_bars": profile.target_horizon_bars,
        "target_alignment_truth": profile.target_alignment_truth,
        "evaluation_family": profile.evaluation_family,
        "valuation_convention": profile.valuation_convention,
        "cost_application_truth": profile.cost_application_truth,
    }


def derive_promotion_endpoint_selectable(*, promotion_lane_role: str | None) -> bool | None:
    if promotion_lane_role is None:
        return None
    return promotion_lane_role == PROMOTION_LANE_ROLE_CANDIDATE


def resolve_ml_promotion_lane_fields(
    payload: Mapping[str, Any],
    *,
    ml_strategy_variant: str | None = None,
) -> dict[str, Any]:
    resolved_variant = ml_strategy_variant or resolve_ml_strategy_variant(payload)
    if resolved_variant is None:
        return {
            "promotion_lane_role": None,
            "promotion_lane_role_resolution": None,
            "promotion_endpoint_selectable": None,
        }
    profile = get_ml_strategy_profile(resolved_variant)
    stored_role = payload.get("promotion_lane_role")
    resolution = (
        PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT
        if stored_role == profile.promotion_lane_role
        else PROMOTION_LANE_ROLE_RESOLUTION_REGISTRY_DERIVED
    )
    return {
        "promotion_lane_role": profile.promotion_lane_role,
        "promotion_lane_role_resolution": resolution,
        "promotion_endpoint_selectable": derive_promotion_endpoint_selectable(
            promotion_lane_role=profile.promotion_lane_role
        ),
    }


def ml_strategy_variant_is_promotion_candidate(ml_strategy_variant: str) -> bool:
    profile = get_ml_strategy_profile(ml_strategy_variant)
    return profile.promotion_lane_role == PROMOTION_LANE_ROLE_CANDIDATE


def build_ml_prediction_hardening_fields(ml_strategy_variant: str) -> dict[str, Any]:
    profile = get_ml_strategy_profile(ml_strategy_variant)
    return {
        "label_column": profile.label_column,
        "training_target_column": profile.training_target_column,
        "label_formula_family": profile.label_formula_family,
        "target_horizon_family": profile.target_horizon_family,
        "target_horizon_bars": profile.target_horizon_bars,
        "target_alignment_truth": profile.target_alignment_truth,
        "evaluation_family": profile.evaluation_family,
        "valuation_convention": profile.valuation_convention,
        "cost_application_truth": profile.cost_application_truth,
    }


def build_ml_simulation_hardening_fields(ml_strategy_variant: str) -> dict[str, Any]:
    return build_ml_prediction_hardening_fields(ml_strategy_variant)


def resolve_ml_prediction_provenance(payload: Mapping[str, Any]) -> dict[str, Any]:
    return _resolve_ml_provenance(payload, required_fields=ML_PREDICTION_HARDENING_FIELDS)


def resolve_ml_simulation_provenance(payload: Mapping[str, Any]) -> dict[str, Any]:
    return _resolve_ml_provenance(payload, required_fields=ML_SIMULATION_HARDENING_FIELDS)


def _resolve_ml_provenance(
    payload: Mapping[str, Any],
    *,
    required_fields: tuple[str, ...],
) -> dict[str, Any]:
    ml_strategy_variant = resolve_ml_strategy_variant(payload)
    profile = None if ml_strategy_variant is None else _ML_STRATEGY_PROFILES.get(ml_strategy_variant)
    explicit_values = {
        field_name: payload.get(field_name)
        for field_name in required_fields
    }
    if profile is not None and all(field_name in payload for field_name in required_fields):
        expected_values = _expected_ml_values(profile=profile, payload=payload, required_fields=required_fields)
        if explicit_values == expected_values:
            return {
                **expected_values,
                "ml_strategy_variant": ml_strategy_variant,
                "provenance_resolution": PROVENANCE_RESOLUTION_EXPLICIT,
            }
    return {
        **explicit_values,
        "ml_strategy_variant": ml_strategy_variant,
        "provenance_resolution": PROVENANCE_RESOLUTION_UNRESOLVED,
    }


def payload_matches_ml_strategy_profile(
    payload: Mapping[str, Any],
    *,
    ml_strategy_variant: str | None = None,
) -> bool:
    resolved_variant = ml_strategy_variant or resolve_ml_strategy_variant(payload)
    if resolved_variant is None:
        return False
    profile = get_ml_strategy_profile(resolved_variant)
    evaluation_family = _resolve_expected_evaluation_family(profile=profile, observed_payload=payload)
    temporal_evaluation_mode = _resolve_expected_temporal_evaluation_mode(profile=profile, evaluation_family=evaluation_family)
    promotion_readiness_status = _resolve_expected_promotion_readiness_status(
        profile=profile,
        evaluation_family=evaluation_family,
    )
    if evaluation_family is None or temporal_evaluation_mode is None or promotion_readiness_status is None:
        return False
    return all(
        payload.get(field_name) == expected_value
        for field_name, expected_value in {
            "prediction_source_family": profile.prediction_source_family,
            "score_semantics": profile.score_semantics,
            "ml_strategy_variant": profile.ml_strategy_variant,
            "ml_score_usage_semantics": profile.ml_score_usage_semantics,
            "missing_prediction_policy": profile.missing_prediction_policy,
            "prediction_stage_family": PREDICTION_STAGE_FAMILY_PROJECTION,
            "prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_PROJECTION,
            "decision_clock": profile.decision_clock,
            "action_timing_policy": profile.action_timing_policy,
            "rebalance_frequency": profile.rebalance_frequency,
            "rebalance_calendar_basis": profile.rebalance_calendar_basis,
            "basket_target_count": profile.basket_target_count,
            "benchmark_symbol": profile.benchmark_symbol,
            "temporal_evaluation_mode": temporal_evaluation_mode,
            "promotion_readiness_status": promotion_readiness_status,
            "strategy_validity_truth": profile.strategy_validity_truth,
            "label_column": profile.label_column,
            "training_target_column": profile.training_target_column,
            "label_formula_family": profile.label_formula_family,
            "target_horizon_family": profile.target_horizon_family,
            "target_horizon_bars": profile.target_horizon_bars,
            "target_alignment_truth": profile.target_alignment_truth,
            "evaluation_family": evaluation_family,
            "valuation_convention": profile.valuation_convention,
            "cost_application_truth": profile.cost_application_truth,
        }.items()
    )


def _expected_ml_values(
    *,
    profile: MLStrategyProfile,
    payload: Mapping[str, Any],
    required_fields: tuple[str, ...],
) -> dict[str, Any]:
    evaluation_family = _resolve_expected_evaluation_family(profile=profile, observed_payload=payload)
    values = {
        "label_column": profile.label_column,
        "training_target_column": profile.training_target_column,
        "label_formula_family": profile.label_formula_family,
        "target_horizon_family": profile.target_horizon_family,
        "target_horizon_bars": profile.target_horizon_bars,
        "target_alignment_truth": profile.target_alignment_truth,
        "evaluation_family": evaluation_family,
        "valuation_convention": profile.valuation_convention,
        "cost_application_truth": profile.cost_application_truth,
    }
    return {field_name: values[field_name] for field_name in required_fields}


def _resolve_expected_evaluation_family(
    *,
    profile: MLStrategyProfile,
    observed_payload: Mapping[str, Any],
) -> str | None:
    observed = observed_payload.get("evaluation_family")
    if observed is None:
        return profile.evaluation_family
    observed = str(observed)
    if observed == profile.evaluation_family:
        return observed
    if (
        profile.ml_strategy_variant in {
            ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
            ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
        }
        and observed == ML_EVALUATION_FAMILY_WALK_FORWARD
    ):
        return observed
    return None


def _resolve_expected_temporal_evaluation_mode(
    *,
    profile: MLStrategyProfile,
    evaluation_family: str | None,
) -> str | None:
    if evaluation_family is None:
        return None
    if evaluation_family == ML_EVALUATION_FAMILY_WALK_FORWARD:
        return ML_EVALUATION_FAMILY_WALK_FORWARD
    return profile.temporal_evaluation_mode


def _resolve_expected_promotion_readiness_status(
    *,
    profile: MLStrategyProfile,
    evaluation_family: str | None,
) -> str | None:
    if evaluation_family is None:
        return None
    if evaluation_family == ML_EVALUATION_FAMILY_WALK_FORWARD:
        return "blocked"
    return profile.promotion_readiness_status


__all__ = [
    "ML_PREDICTION_HARDENING_FIELDS",
    "ML_SIMULATION_HARDENING_FIELDS",
    "MLStrategyProfile",
    "ML_STRATEGY_OLS_MONTHLY_VARIANT",
    "ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT",
    "ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT",
    "ML_STRATEGY_VALIDITY_TRUTH",
    "PROMOTION_LANE_ROLE_BRIDGE",
    "PROMOTION_LANE_ROLE_COMPARISON_ONLY",
    "PROMOTION_LANE_ROLE_CANDIDATE",
    "PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT",
    "PROMOTION_LANE_ROLE_RESOLUTION_REGISTRY_DERIVED",
    "PREDICTION_ARTIFACT_ROLE_ORDINARY",
    "PREDICTION_ARTIFACT_ROLE_PROJECTION",
    "PREDICTION_STAGE_FAMILY_ORDINARY",
    "PREDICTION_STAGE_FAMILY_PROJECTION",
    "derive_promotion_endpoint_selectable",
    "build_ml_strategy_fields",
    "build_ml_prediction_hardening_fields",
    "build_ml_simulation_hardening_fields",
    "get_ml_strategy_profile",
    "list_promotion_candidate_ml_strategy_variants",
    "ml_strategy_variant_is_promotion_candidate",
    "list_ml_strategy_variants",
    "payload_matches_ml_strategy_profile",
    "PROVENANCE_RESOLUTION_EXPLICIT",
    "PROVENANCE_RESOLUTION_UNRESOLVED",
    "resolve_ml_prediction_provenance",
    "resolve_ml_promotion_lane_fields",
    "resolve_ml_simulation_provenance",
    "resolve_ml_strategy_variant",
]
