- status: active
- canonical_for: backtesting_ml_strategy_action_aligned_monthly_target_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Backtesting - ML Strategy Action-Aligned Monthly Target

## Review Metadata

- review_id: `review_backtesting_ml_strategy_action_aligned_monthly_target`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/active/task_backtesting_ml_strategy_action_aligned_monthly_target.md](../../40_task_briefs/active/task_backtesting_ml_strategy_action_aligned_monthly_target.md)
- related_ml_bridge_review: [review_backtesting_ml_strategies_on_same_harness.md](review_backtesting_ml_strategies_on_same_harness.md)
- related_ml_promotion_review: [review_backtesting_ml_strategy_promotion_hardening.md](review_backtesting_ml_strategy_promotion_hardening.md)
- related_monthly_proxy_review: [review_backtesting_ml_strategy_monthly_target_alignment.md](review_backtesting_ml_strategy_monthly_target_alignment.md)
- related_walk_forward_review: [review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md](review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `docs-only exact action-aligned monthly target packet on top of the existing ML bridge, proxy, and walk-forward packets`

## Review Status

This review is `active`.

The packet now exists, but the later code-bearing exact-target slice remains open.

## Packet Truth

This packet intentionally introduces one new exact-target ML candidate:

- `ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1`

It locks these truths:

- the target is action-aligned to the real strategy holding window, not a proxy month-like return
- the label uses exact next-open entry and exact next-rebalance-open exit anchors
- daily prediction rows outside month-end remain ordinary prediction artifacts with no strategy meaning by themselves
- benchmark `SPY` remains on the same `decision_ts -> action_ts` anchor and valuation convention as the strategy

## Exact-Target Truth

This packet is the first one that freezes a non-proxy ML target candidate.

Required future truth surfaces for the later code slice:

- `label_formula_family = next_open_to_next_rebalance_open_simple_return`
- `target_horizon_family = monthly_rebalance_action_aligned`
- `target_alignment_truth = action_aligned_monthly_rebalance_exact`
- `strategy_validity_truth = action_aligned_monthly_candidate`

The packet does not allow the new candidate to be described as `proxy`.

## State-Machine Truth

The packet preserves the ML state machine and adds one new exact-target branch.

Current bridge remains:

- `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
- `promotion_readiness_status = not_promotion_ready`

Current monthly-proxy candidate remains:

- `ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`
- `promotion_readiness_status = blocked`
- still carries proxy-target truth

New exact action-aligned candidate is defined as:

- promotion candidate in principle
- `promotion_readiness_status = blocked`
- clears the target/proxy blocker family only
- still remains blocked until all remaining promotion-hardening gates pass

Control laws locked by this packet:

- clearing target semantics alone does not imply `ready`
- clearing evaluation truth alone does not imply `ready`
- clearing both still does not imply `ready` unless every remaining hard gate also passes

## Current Truth

The repo currently has:

- an implemented `forward_return_5` bridge
- an implemented `forward_return_20` monthly-proxy candidate
- an implemented ML walk-forward promotion-evaluation flow for the monthly-proxy candidate
- explicit ML blocker, provenance, benchmark, and state-machine truth

What it does not yet have:

- an exact action-aligned monthly label family
- a trained-model ML strategy variant using that exact target
- a code-bearing exact-target state transition beyond the existing bridge and proxy candidates

## Validation Notes

This docs-only packet ran `python3 scripts/validate_docs.py`.

Current result: validator still fails on unrelated pre-existing repo docs outside this slice.

Observed unrelated failures:

- `.deltabench/26b4855_vs_1e507cf_benchmark_recommendation.md`
- `.deltabench/26b4855_vs_1e507cf_review_packet.md`
- `builder_handoff.md`
- `builder_handoff.md: contains machine-local absolute path`
- `chat_commit_review_checklist.md`
- `chat_commit_review_checklist.md: broken repo-relative link app/market_data/lineage_registry.py`
- `docs/10_architecture/backtesting_library_cross_reference_plan.md`
- `docs/10_architecture/backtesting_library_cross_reference_plan.md: contains machine-local absolute path`
- `docs/20_contracts/market_session_filter.md`
- `docs/20_contracts/market_session_filter.md: invalid owner market_data`
- older phase docs under `docs/30_build_phases/`, `docs/40_task_briefs/completed/`, and `docs/60_reviews/accepted/`
- legacy root docs such as `phase01_review_packet.md`, `phase02_review_packet.md`, `phase03_review_packet.md`, `phase04_review_packet.md`, `phase05_review_packet.md`, `phase06_review_packet.md`, `phase07_review_packet.md`, `phase08_review_packet.md`, `phase_file_map.md`, and `phase_review_packet_index.md`

These are not widened in this packet.
