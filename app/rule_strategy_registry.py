from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


PROMOTION_LANE_ROLE_BRIDGE = "bridge"
PROMOTION_LANE_ROLE_COMPARISON_ONLY = "comparison_only"
PROMOTION_LANE_ROLE_CANDIDATE = "promotion_candidate_in_principle"
PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT = "explicit"
PROMOTION_LANE_ROLE_RESOLUTION_REGISTRY_DERIVED = "registry_derived"
PROVENANCE_RESOLUTION_EXPLICIT = "explicit"
PROVENANCE_RESOLUTION_NORMALIZED_LEGACY = "normalized_legacy"
PROVENANCE_RESOLUTION_UNRESOLVED = "unresolved"

PREDICTION_RESEARCH_FIELDS = (
    "momentum_formula_family",
    "gate_formula_family",
)
SIMULATION_RESEARCH_FIELDS = (
    "momentum_formula_family",
    "gate_formula_family",
    "cost_application_truth",
)


@dataclass(frozen=True)
class RuleStrategyResearchProfile:
    rule_strategy_variant: str
    promotion_lane_role: str
    momentum_formula_family: str
    gate_formula_family: str
    cost_application_truth: str
    legacy_normalization_allowed: bool


_RULE_STRATEGY_RESEARCH_PROFILES: dict[str, RuleStrategyResearchProfile] = {
    "momentum_baseline_v1": RuleStrategyResearchProfile(
        rule_strategy_variant="momentum_baseline_v1",
        promotion_lane_role=PROMOTION_LANE_ROLE_CANDIDATE,
        momentum_formula_family="12_1_skip_1m",
        gate_formula_family="none",
        cost_application_truth="diagnostic_post_simulation_overlay_only",
        legacy_normalization_allowed=True,
    ),
    "momentum_regime_gated_spy_10m_sma_cash_v1": RuleStrategyResearchProfile(
        rule_strategy_variant="momentum_regime_gated_spy_10m_sma_cash_v1",
        promotion_lane_role=PROMOTION_LANE_ROLE_CANDIDATE,
        momentum_formula_family="12_1_skip_1m",
        gate_formula_family="spy_close_gt_sma10_month_sma",
        cost_application_truth="diagnostic_post_simulation_overlay_only",
        legacy_normalization_allowed=True,
    ),
    "momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1": RuleStrategyResearchProfile(
        rule_strategy_variant="momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1",
        promotion_lane_role=PROMOTION_LANE_ROLE_CANDIDATE,
        momentum_formula_family="12_1_skip_1m",
        gate_formula_family="spy_close_gt_sma10_month_sma",
        cost_application_truth="diagnostic_post_simulation_overlay_only",
        legacy_normalization_allowed=True,
    ),
}


def list_rule_strategy_variants() -> tuple[str, ...]:
    return tuple(_RULE_STRATEGY_RESEARCH_PROFILES.keys())


def list_promotion_candidate_rule_strategy_variants() -> tuple[str, ...]:
    return tuple(
        profile.rule_strategy_variant
        for profile in _RULE_STRATEGY_RESEARCH_PROFILES.values()
        if profile.promotion_lane_role == PROMOTION_LANE_ROLE_CANDIDATE
    )


def get_rule_strategy_research_profile(strategy_variant: str) -> RuleStrategyResearchProfile:
    try:
        return _RULE_STRATEGY_RESEARCH_PROFILES[strategy_variant]
    except KeyError as exc:
        raise KeyError(f"unknown rule_strategy_variant: {strategy_variant}") from exc


def resolve_rule_strategy_variant(payload: Mapping[str, Any]) -> str | None:
    variant = payload.get("rule_strategy_variant")
    if variant is not None:
        return str(variant)
    legacy_variant = payload.get("rule_baseline_recipe")
    if legacy_variant is not None:
        return str(legacy_variant)
    return None


def build_prediction_research_fields(strategy_variant: str) -> dict[str, str]:
    profile = get_rule_strategy_research_profile(strategy_variant)
    return {
        "momentum_formula_family": profile.momentum_formula_family,
        "gate_formula_family": profile.gate_formula_family,
    }


def build_simulation_research_fields(strategy_variant: str) -> dict[str, str]:
    profile = get_rule_strategy_research_profile(strategy_variant)
    return {
        "momentum_formula_family": profile.momentum_formula_family,
        "gate_formula_family": profile.gate_formula_family,
        "cost_application_truth": profile.cost_application_truth,
    }


def strategy_variant_uses_regime_gate(strategy_variant: str) -> bool:
    profile = get_rule_strategy_research_profile(strategy_variant)
    return profile.gate_formula_family != "none"


def derive_promotion_endpoint_selectable(*, promotion_lane_role: str | None) -> bool | None:
    if promotion_lane_role is None:
        return None
    return promotion_lane_role == PROMOTION_LANE_ROLE_CANDIDATE


def resolve_rule_promotion_lane_fields(
    payload: Mapping[str, Any],
    *,
    strategy_variant: str | None = None,
) -> dict[str, Any]:
    resolved_variant = strategy_variant or resolve_rule_strategy_variant(payload)
    if resolved_variant is None:
        return {
            "promotion_lane_role": None,
            "promotion_lane_role_resolution": None,
            "promotion_endpoint_selectable": None,
        }
    profile = get_rule_strategy_research_profile(resolved_variant)
    stored_role = payload.get("promotion_lane_role")
    if stored_role is None:
        resolution = PROMOTION_LANE_ROLE_RESOLUTION_REGISTRY_DERIVED
    else:
        if str(stored_role) != profile.promotion_lane_role:
            raise ValueError("rule strategy promotion lane role does not match registry truth")
        resolution = PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT
    return {
        "promotion_lane_role": profile.promotion_lane_role,
        "promotion_lane_role_resolution": resolution,
        "promotion_endpoint_selectable": derive_promotion_endpoint_selectable(
            promotion_lane_role=profile.promotion_lane_role
        ),
    }


def rule_strategy_variant_is_promotion_candidate(strategy_variant: str) -> bool:
    profile = get_rule_strategy_research_profile(strategy_variant)
    return profile.promotion_lane_role == PROMOTION_LANE_ROLE_CANDIDATE


def resolve_prediction_research_provenance(payload: Mapping[str, Any]) -> dict[str, Any]:
    return _resolve_research_provenance(payload, required_fields=PREDICTION_RESEARCH_FIELDS)


def resolve_simulation_research_provenance(payload: Mapping[str, Any]) -> dict[str, Any]:
    return _resolve_research_provenance(payload, required_fields=SIMULATION_RESEARCH_FIELDS)


def _resolve_research_provenance(
    payload: Mapping[str, Any],
    *,
    required_fields: tuple[str, ...],
) -> dict[str, Any]:
    strategy_variant = resolve_rule_strategy_variant(payload)
    profile = (
        None
        if strategy_variant is None
        else _RULE_STRATEGY_RESEARCH_PROFILES.get(strategy_variant)
    )
    explicit_values = {
        field_name: payload.get(field_name)
        for field_name in required_fields
    }
    all_absent = all(value is None for value in explicit_values.values())
    all_present = all(value is not None for value in explicit_values.values())

    if profile is not None and all_present:
        expected_values = _expected_values(profile=profile, required_fields=required_fields)
        if explicit_values == expected_values:
            return {
                **expected_values,
                "rule_strategy_variant": strategy_variant,
                "provenance_resolution": PROVENANCE_RESOLUTION_EXPLICIT,
            }
        return {
            **explicit_values,
            "rule_strategy_variant": strategy_variant,
            "provenance_resolution": PROVENANCE_RESOLUTION_UNRESOLVED,
        }

    if profile is not None and all_absent and profile.legacy_normalization_allowed:
        return {
            **_expected_values(profile=profile, required_fields=required_fields),
            "rule_strategy_variant": strategy_variant,
            "provenance_resolution": PROVENANCE_RESOLUTION_NORMALIZED_LEGACY,
        }

    return {
        **explicit_values,
        "rule_strategy_variant": strategy_variant,
        "provenance_resolution": PROVENANCE_RESOLUTION_UNRESOLVED,
    }


def _expected_values(
    *,
    profile: RuleStrategyResearchProfile,
    required_fields: tuple[str, ...],
) -> dict[str, str]:
    values = {
        "momentum_formula_family": profile.momentum_formula_family,
        "gate_formula_family": profile.gate_formula_family,
        "cost_application_truth": profile.cost_application_truth,
    }
    return {field_name: values[field_name] for field_name in required_fields}


__all__ = [
    "PREDICTION_RESEARCH_FIELDS",
    "PROMOTION_LANE_ROLE_BRIDGE",
    "PROMOTION_LANE_ROLE_CANDIDATE",
    "PROMOTION_LANE_ROLE_COMPARISON_ONLY",
    "PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT",
    "PROMOTION_LANE_ROLE_RESOLUTION_REGISTRY_DERIVED",
    "PROVENANCE_RESOLUTION_EXPLICIT",
    "PROVENANCE_RESOLUTION_NORMALIZED_LEGACY",
    "PROVENANCE_RESOLUTION_UNRESOLVED",
    "RuleStrategyResearchProfile",
    "SIMULATION_RESEARCH_FIELDS",
    "build_prediction_research_fields",
    "build_simulation_research_fields",
    "derive_promotion_endpoint_selectable",
    "get_rule_strategy_research_profile",
    "list_promotion_candidate_rule_strategy_variants",
    "list_rule_strategy_variants",
    "resolve_prediction_research_provenance",
    "resolve_rule_promotion_lane_fields",
    "resolve_rule_strategy_variant",
    "resolve_simulation_research_provenance",
    "rule_strategy_variant_is_promotion_candidate",
    "strategy_variant_uses_regime_gate",
]
