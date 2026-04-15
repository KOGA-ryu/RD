- status: active
- canonical_for: backtesting_ml_strategy_action_aligned_promotion_lane_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Backtesting - ML Strategy Action-Aligned Promotion Lane

## Review Metadata

- review_id: `review_backtesting_ml_strategy_action_aligned_promotion_lane`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/active/task_backtesting_ml_strategy_action_aligned_promotion_lane.md](../../40_task_briefs/active/task_backtesting_ml_strategy_action_aligned_promotion_lane.md)
- related_ml_promotion_review: [review_backtesting_ml_strategy_promotion_hardening.md](review_backtesting_ml_strategy_promotion_hardening.md)
- related_walk_forward_review: [review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md](review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md)
- related_exact_target_review: [review_backtesting_ml_strategy_action_aligned_monthly_target.md](review_backtesting_ml_strategy_action_aligned_monthly_target.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `docs-only ML promotion-lane role packet on top of the existing bridge, proxy, exact-target, and walk-forward packets`

## Review Status

This review is `active`.

The packet now exists, but the later code-bearing promotion-lane slice remains open.

## Packet Truth

This packet freezes one control truth:

- the exact action-aligned monthly target is the only ML promotion candidate in principle

It also freezes two supporting truths:

- the `forward_return_5` bridge remains a bridge
- the `forward_return_20` proxy remains visible for research comparison, but impossible to select as a promotion endpoint

## Candidate Role Truth

The packet requires one central future field:

- `promotion_lane_role = bridge | comparison_only | promotion_candidate_in_principle`

Required mapping:

- `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
  - `promotion_lane_role = bridge`
- `ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`
  - `promotion_lane_role = comparison_only`
- `ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1`
  - `promotion_lane_role = promotion_candidate_in_principle`

The packet also requires:

- `promotion_endpoint_selectable = false` for bridge and comparison-only variants
- `promotion_endpoint_selectable = true` only for variants that are promotion candidates in principle

This is a control doctrine packet, not only wording cleanup. The proxy must remain visible in research reports while being impossible to route into promotion-endpoint selection.

## State-Machine Truth

The packet keeps the ML state machine strict:

- `forward_return_5` remains `not_promotion_ready`
- `forward_return_20` remains `blocked`
- `action_hold_monthly` remains `blocked`

Role truth is separate from readiness truth:

- bridge and comparison-only variants are non-selectable by role
- the exact target is selectable by role, but still blocked by readiness until hard gates clear

The packet also freezes the blocker law:

- walk-forward can clear only the evaluation blocker it actually solves
- it must not soften or clear adjusted-open provenance, benchmark readiness, classification truth, adjusted-parent truth, provenance resolution, or semantic payload exact-match requirements
- one cleared blocker clears one blocker only

## Current Truth

The repo currently has:

- an implemented bridge variant
- an implemented monthly-proxy candidate
- an implemented exact action-aligned target
- an implemented walk-forward ML promotion-eval flow
- explicit blocker, provenance, and benchmark truth

What it does not yet have:

- a central role field that formally distinguishes bridge vs comparison-only vs promotion-candidate-in-principle
- promotion-endpoint selection logic tied to that role field
- reports that surface role truth explicitly

## Validation Notes

This docs-only packet runs `python3 scripts/validate_docs.py`.

Current result: validator still fails on unrelated pre-existing repo docs outside this slice.

Observed unrelated failures remain the same general set already recorded in other active reviews, including:

- `.deltabench/*`
- `builder_handoff.md`
- `chat_commit_review_checklist.md`
- `docs/10_architecture/backtesting_library_cross_reference_plan.md`
- `docs/20_contracts/market_session_filter.md`
- older historical docs under `docs/30_build_phases/`, `docs/40_task_briefs/completed/`, and `docs/60_reviews/accepted/`
- legacy root `phase*_review_packet.md` files

These are not widened in this packet.
