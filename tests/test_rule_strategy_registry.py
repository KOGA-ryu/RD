from __future__ import annotations

from app.rule_strategy_registry import (
    PROMOTION_LANE_ROLE_CANDIDATE,
    PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT,
    PROMOTION_LANE_ROLE_RESOLUTION_REGISTRY_DERIVED,
    PROVENANCE_RESOLUTION_EXPLICIT,
    PROVENANCE_RESOLUTION_NORMALIZED_LEGACY,
    PROVENANCE_RESOLUTION_UNRESOLVED,
    build_prediction_research_fields,
    derive_promotion_endpoint_selectable,
    build_simulation_research_fields,
    get_rule_strategy_research_profile,
    list_promotion_candidate_rule_strategy_variants,
    resolve_prediction_research_provenance,
    resolve_rule_promotion_lane_fields,
    resolve_simulation_research_provenance,
)


def test_rule_strategy_registry_returns_exact_current_variant_payloads() -> None:
    baseline = get_rule_strategy_research_profile("momentum_baseline_v1")
    gated = get_rule_strategy_research_profile("momentum_regime_gated_spy_10m_sma_cash_v1")
    hysteresis = get_rule_strategy_research_profile("momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1")

    assert baseline.momentum_formula_family == "12_1_skip_1m"
    assert baseline.gate_formula_family == "none"
    assert baseline.cost_application_truth == "diagnostic_post_simulation_overlay_only"
    assert baseline.promotion_lane_role == PROMOTION_LANE_ROLE_CANDIDATE
    assert gated.momentum_formula_family == "12_1_skip_1m"
    assert gated.gate_formula_family == "spy_close_gt_sma10_month_sma"
    assert hysteresis.gate_formula_family == "spy_close_gt_sma10_month_sma"
    assert gated.promotion_lane_role == PROMOTION_LANE_ROLE_CANDIDATE
    assert hysteresis.promotion_lane_role == PROMOTION_LANE_ROLE_CANDIDATE


def test_rule_strategy_registry_derives_lane_fields_and_selectability_from_role() -> None:
    derived = resolve_rule_promotion_lane_fields({"rule_strategy_variant": "momentum_baseline_v1"})
    explicit = resolve_rule_promotion_lane_fields(
        {
            "rule_strategy_variant": "momentum_baseline_v1",
            "promotion_lane_role": PROMOTION_LANE_ROLE_CANDIDATE,
        }
    )

    assert derived == {
        "promotion_lane_role": PROMOTION_LANE_ROLE_CANDIDATE,
        "promotion_lane_role_resolution": PROMOTION_LANE_ROLE_RESOLUTION_REGISTRY_DERIVED,
        "promotion_endpoint_selectable": True,
    }
    assert explicit == {
        "promotion_lane_role": PROMOTION_LANE_ROLE_CANDIDATE,
        "promotion_lane_role_resolution": PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT,
        "promotion_endpoint_selectable": True,
    }
    assert derive_promotion_endpoint_selectable(promotion_lane_role=PROMOTION_LANE_ROLE_CANDIDATE) is True
    assert list_promotion_candidate_rule_strategy_variants() == (
        "momentum_baseline_v1",
        "momentum_regime_gated_spy_10m_sma_cash_v1",
        "momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1",
    )


def test_rule_strategy_registry_rejects_explicit_role_mismatch() -> None:
    try:
        resolve_rule_promotion_lane_fields(
            {
                "rule_strategy_variant": "momentum_baseline_v1",
                "promotion_lane_role": "comparison_only",
            }
        )
    except ValueError as error:
        assert "does not match registry truth" in str(error)
    else:
        raise AssertionError("expected explicit rule strategy role mismatch to fail")


def test_rule_strategy_prediction_research_provenance_distinguishes_explicit_and_legacy() -> None:
    explicit = resolve_prediction_research_provenance(
        {
            "rule_strategy_variant": "momentum_baseline_v1",
            **build_prediction_research_fields("momentum_baseline_v1"),
        }
    )
    normalized = resolve_prediction_research_provenance(
        {
            "rule_strategy_variant": "momentum_baseline_v1",
        }
    )

    assert explicit["provenance_resolution"] == PROVENANCE_RESOLUTION_EXPLICIT
    assert normalized["provenance_resolution"] == PROVENANCE_RESOLUTION_NORMALIZED_LEGACY
    assert normalized["momentum_formula_family"] == "12_1_skip_1m"
    assert normalized["gate_formula_family"] == "none"


def test_rule_strategy_research_provenance_marks_partial_or_unknown_payloads_unresolved() -> None:
    partial = resolve_prediction_research_provenance(
        {
            "rule_strategy_variant": "momentum_regime_gated_spy_10m_sma_cash_v1",
            "momentum_formula_family": "12_1_skip_1m",
        }
    )
    unknown = resolve_simulation_research_provenance(
        {
            "rule_strategy_variant": "unknown_variant_v1",
            **build_simulation_research_fields("momentum_baseline_v1"),
        }
    )

    assert partial["provenance_resolution"] == PROVENANCE_RESOLUTION_UNRESOLVED
    assert unknown["provenance_resolution"] == PROVENANCE_RESOLUTION_UNRESOLVED
