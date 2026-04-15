- status: active
- canonical_for: promotion_frontier
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Promotion Frontier

## Purpose

This is the repo's hard-truth promotion surface.

It keeps:

- `role_truth`
- `readiness_truth`
- `promotion_endpoint_selectable`
- current blocker families
- current blockers
- `control_source`

explicit and separate.

One cleared blocker clears one blocker only.

## Role Vocabulary

- `bridge`
- `comparison_only`
- `promotion_candidate_in_principle`

## Readiness Vocabulary

- `not_promotion_ready`
- `blocked`
- `ready`

## Rule-Strategy Frontier

### `momentum_baseline_v1`

- role_truth: `promotion_candidate_in_principle`
- readiness_truth: `blocked | ready` depending on current promotion gate result
- promotion_endpoint_selectable: `true`
- blocker_families: rule-strategy promotion doctrine controlled
- blockers: rule-strategy promotion doctrine controlled
- control_source:
  - `app/rule_strategy_registry.py`
  - `app/rule_strategy_promotion.py`

### `momentum_regime_gated_spy_10m_sma_cash_v1`

- role_truth: `promotion_candidate_in_principle`
- readiness_truth: `blocked | ready` depending on current promotion gate result
- promotion_endpoint_selectable: `true`
- blocker_families: rule-strategy promotion doctrine controlled
- blockers: rule-strategy promotion doctrine controlled
- control_source:
  - `app/rule_strategy_registry.py`
  - `app/rule_strategy_promotion.py`

### `momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1`

- role_truth: `promotion_candidate_in_principle`
- readiness_truth: `blocked | ready` depending on current promotion gate result
- promotion_endpoint_selectable: `true`
- blocker_families: rule-strategy promotion doctrine controlled
- blockers: rule-strategy promotion doctrine controlled
- control_source:
  - `app/rule_strategy_registry.py`
  - `app/rule_strategy_promotion.py`

Rule-strategy blocker truth is not re-derived here. This doc summarizes the frontier and points to the current doctrine packet and current code-bearing blocker source above.

Today, rule-side role mapping resolves from `app/rule_strategy_registry.py`. Readiness and blocker truth remain downstream of `app/rule_strategy_promotion.py`. Docs and reports must consume that code truth rather than authoring a parallel role map.

Current hardening truth on the rule promotion path is now code-enforced:

- promotion-mode artifacts require `split_adjusted_verified` parent truth, not just a favorable price-basis label
- classification truth must be present as `operational_ticker_keyed_not_historical` with registry `version`, `mode`, and `hash`
- `promotion_walk_forward` remains blocked unless every candidate fold is realized
- legacy semantic normalization may remain visible historically, but it does not satisfy promotion-mode truth

Current hardening truth on the ML promotion path is now also code-enforced on strategy-facing artifacts:

- bridge, comparison-only, and promotion-candidate roles are code-backed in `app/ml_strategy_registry.py`
- benchmark preflight is checked on the same decision spine, action timing, and valuation surface as the strategy
- classification truth must satisfy `operational_ticker_keyed_not_historical` on strategy-facing promotion paths
- generic trained-model artifacts and unresolved promotion provenance do not satisfy ML promotion truth through normalization guesswork

## ML Frontier

### `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`

- role_truth: `bridge`
- readiness_truth: `not_promotion_ready`
- promotion_endpoint_selectable: `false`
- blocker_families:
  - `research_validity_blocked`
  - `evaluation_truth_blocked`
- blockers:
  - `bridge_variant_not_monthly_research_validated`
  - `target_horizon_not_monthly_aligned`
  - `evaluation_family_latest_holdout_only`
- control_source:
  - `app/ml_strategy_registry.py`
  - `app/ml_strategy_promotion.py`

### `ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`

- role_truth: `comparison_only`
- readiness_truth: `blocked`
- promotion_endpoint_selectable: `false`
- blocker_families:
  - `evaluation_truth_blocked`
  - other blocker families remain possible depending on current hardening truth
- blockers:
  - `evaluation_family_latest_holdout_only`
  - proxy-target truth remains visible in reports but does not create promotion eligibility
- control_source:
  - `app/ml_strategy_registry.py`
  - `app/ml_strategy_promotion.py`

### `ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1`

- role_truth: `promotion_candidate_in_principle`
- readiness_truth: `blocked`
- promotion_endpoint_selectable: `true`
- blocker_families:
  - `evaluation_truth_blocked`
  - `market_data_truth_blocked`
  - `benchmark_actionability_blocked`
  - `provenance_blocked`
  - other blocker families remain possible depending on current hardening truth
- blockers:
  - walk-forward can clear only the evaluation blocker it actually solves
  - classification truth is a code-enforced gate under `market_data_truth_blocked`, with missing or bad truth resolving to `classification_truth_not_operational_ticker_keyed_not_historical`
  - adjusted-open provenance, benchmark readiness, classification truth, adjusted-parent truth, provenance resolution, and semantic payload exact-match requirements remain independent blockers
- control_source:
  - `app/ml_strategy_registry.py`
  - `app/ml_strategy_promotion.py`

## Frontier Laws

- role truth and readiness truth stay separate
- bridge and comparison-only variants remain visible but non-selectable for promotion
- walk-forward clears only the evaluation blocker it actually solves
- no cleared blocker implies any unrelated blocker is cleared
- `ready` is impossible unless blocker families are empty and all required gates pass deterministically
