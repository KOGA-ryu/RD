- status: active
- canonical_for: backtesting_ml_strategy_action_aligned_promotion_lane_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief: Backtesting - ML Strategy Action-Aligned Promotion Lane

## Objective

Define the next docs-only control packet for the ML promotion lane after the exact action-aligned target slice.

This packet does not authorize new models, new targets, or code changes by itself. It freezes one control truth:

- the exact action-aligned target is the only serious ML promotion candidate in principle

It also freezes two supporting truths:

- the `forward_return_5` bridge remains harness-only
- the `forward_return_20` proxy remains visible for comparison, but impossible to select as a promotion endpoint

## Scope

The later code-bearing slice defined by this packet should be bounded to:

- formalize candidate-role truth in one central ML authority
- expose that role truth in readiness summaries, reports, and promotion-endpoint filters
- keep the exact action-aligned target as the only promotion candidate in principle
- keep the proxy visible in research comparisons without allowing it into promotion selection
- preserve all existing benchmark, provenance, and blocker semantics

## Non-Goals

This packet does not authorize:

- new model families beyond current deterministic OLS
- reinterpretation of the `forward_return_20` proxy as promotion-valid
- any softening of adjusted-open provenance, benchmark truth, classification truth, or semantic payload exact-match requirements
- cost-engine realism
- generic unification of ML and rule-strategy reporting
- a promotion-ready claim by walk-forward implementation alone

## Required Candidate-Role Authority

The later code slice must formalize one central ML role field:

- `promotion_lane_role = bridge | comparison_only | promotion_candidate_in_principle`

This role mapping must be owned in one central authority and resolved consistently by:

- ML strategy registry truth
- promotion state logic
- promotion summaries
- ML strategy report surfaces
- promotion-eval endpoint selection logic

Role truth must not be duplicated across layers.

## Locked Role Mapping

The later code slice must lock this exact mapping:

- `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
  - `promotion_lane_role = bridge`
  - `promotion_endpoint_selectable = false`
  - `promotion_readiness_status = not_promotion_ready`
- `ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`
  - `promotion_lane_role = comparison_only`
  - `promotion_endpoint_selectable = false`
  - `promotion_readiness_status = blocked`
- `ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1`
  - `promotion_lane_role = promotion_candidate_in_principle`
  - `promotion_endpoint_selectable = true`
  - `promotion_readiness_status = blocked`

## Required Meaning Of Each Role

The later code slice must preserve these meanings exactly:

- `bridge`
  - visible for historical and harness comparison
  - intentionally outside promotion consideration
  - not promotion-selectable
- `comparison_only`
  - visible for research comparison
  - not promotion-selectable
  - visibility does not imply promotability
- `promotion_candidate_in_principle`
  - eligible for promotion evaluation flows
  - still not `ready` unless all hard gates pass

## Required Promotion-Lane Truth

The exact action-aligned target is the only ML promotion candidate in principle:

- `ml_strategy_variant = ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1`
- `label_formula_family = next_open_to_next_rebalance_open_simple_return`
- `target_horizon_family = monthly_rebalance_action_aligned`
- `target_alignment_truth = action_aligned_monthly_rebalance_exact`
- `strategy_validity_truth = action_aligned_monthly_candidate`
- `evaluation_family = rolling_walk_forward_36m_train_12m_test_1m`

The proxy remains comparison-only:

- `ml_strategy_variant = ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`
- may appear in research comparisons and summary reports
- may not be selected as a promotion endpoint
- remains `blocked`

## Required State-Machine Law

The later code slice must preserve these laws:

- `forward_return_5` bridge stays `not_promotion_ready`
- `forward_return_20` proxy stays `blocked` and `comparison_only`
- `action_hold_monthly` is the only `promotion_candidate_in_principle`
- `action_hold_monthly` remains `blocked` by default

Walk-forward clears only the blocker it actually solves:

- clearing walk-forward evaluation truth clears only:
  - `evaluation_truth_blocked -> evaluation_family_latest_holdout_only`

It must not soften or clear any unrelated blockers, including:

- adjusted-open provenance
- benchmark readiness
- adjusted-parent truth
- classification truth
- provenance resolution
- semantic payload exact-match requirements

This is the law:

- one cleared blocker clears one blocker only
- no blocker clearance implies any unrelated blocker clearance
- `ready` is impossible unless blocker families are empty and all required gates pass deterministically

## Required Benchmark Symmetry

The later code slice must preserve benchmark truth for the exact target on the same exact action-aligned surface:

- same month-end `decision_ts`
- same `action_entry_ts = next_trading_day_open(d0)`
- same `action_exit_ts = next_trading_day_open(d1)`
- same split-adjusted/open-provenance surface
- same valuation convention

The same fail-closed benchmark blockers remain mandatory:

- `benchmark_missing_entry_open`
- `benchmark_missing_exit_open`
- `benchmark_parent_truth_mismatch`
- `benchmark_valuation_convention_mismatch`

## Required Outputs

The later code slice should be expected to produce:

- one central ML role authority
- explicit `promotion_lane_role` truth on manifests and summaries
- explicit `promotion_endpoint_selectable` truth on promotion-facing surfaces
- exact-target promotion lane truth for `action_hold_monthly`
- comparison-only truth for the `forward_return_20` proxy
- unchanged bridge truth for `forward_return_5`

## Required Future Tests

The later code slice must prove:

1. the central registry is the sole authority for `promotion_lane_role`
2. `forward_return_5` resolves to `bridge`
3. `forward_return_20` resolves to `comparison_only`
4. `action_hold_monthly` resolves to `promotion_candidate_in_principle`
5. comparison-only variants remain visible in reports but are rejected by promotion-endpoint selection
6. walk-forward clears only the evaluation blocker it actually solves
7. adjusted-open provenance, benchmark readiness, classification truth, adjusted-parent truth, provenance resolution, and semantic payload checks remain independent blockers
8. `ready` is impossible until every remaining blocker is cleared
9. reports surface `promotion_lane_role` and `promotion_endpoint_selectable` explicitly

## Inputs

Use these current repo truths as prerequisites:

- [task_backtesting_ml_strategy_promotion_hardening.md](task_backtesting_ml_strategy_promotion_hardening.md)
- [task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md](task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md)
- [task_backtesting_ml_strategy_action_aligned_monthly_target.md](task_backtesting_ml_strategy_action_aligned_monthly_target.md)
- [../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md](../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md)
- [../../60_reviews/active/review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md](../../60_reviews/active/review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md)
- [../../60_reviews/active/review_backtesting_ml_strategy_action_aligned_monthly_target.md](../../60_reviews/active/review_backtesting_ml_strategy_action_aligned_monthly_target.md)
- [../../10_architecture/research_adoption_matrix.md](../../10_architecture/research_adoption_matrix.md)

## Review Pair

Use [../../60_reviews/active/review_backtesting_ml_strategy_action_aligned_promotion_lane.md](../../60_reviews/active/review_backtesting_ml_strategy_action_aligned_promotion_lane.md) as the live review pair for this packet.
