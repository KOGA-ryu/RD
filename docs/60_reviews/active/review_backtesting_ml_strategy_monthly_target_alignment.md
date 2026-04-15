- status: active
- canonical_for: backtesting_ml_strategy_monthly_target_alignment_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Backtesting - ML Strategy Monthly Target Alignment

## Review Metadata

- review_id: `review_backtesting_ml_strategy_monthly_target_alignment`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/active/task_backtesting_ml_strategy_monthly_target_alignment.md](../../40_task_briefs/active/task_backtesting_ml_strategy_monthly_target_alignment.md)
- related_ml_bridge_review: [review_backtesting_ml_strategies_on_same_harness.md](review_backtesting_ml_strategies_on_same_harness.md)
- related_ml_promotion_review: [review_backtesting_ml_strategy_promotion_hardening.md](review_backtesting_ml_strategy_promotion_hardening.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `docs-only monthly-proxy ML target-alignment packet on top of the existing trained_model monthly bridge`

## Review Status

This review is `active`.

The packet now exists, but the later code-bearing target-alignment slice remains open.

## Packet Truth

This packet intentionally introduces only the first monthly-proxy ML candidate:

- `ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`

It locks these truths:

- the candidate uses exact close-to-close `20`-bar label math from the ordinary daily graph anchor row at month-end `decision_ts`
- the candidate is a monthly proxy, not a true calendar-month target
- daily `pred__forward_return_20` rows outside month-end remain ordinary prediction artifacts with no strategy meaning until filtered
- benchmark `SPY` remains on the same `decision_ts -> action_ts` anchor and valuation convention as the strategy

## State-Machine Truth

This packet also locks the transition law between the current bridge and the future candidate.

Current bridge remains:

- `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
- `promotion_readiness_status = not_promotion_ready`
- blocked reasons still surfaced:
  - `research_validity_blocked -> bridge_variant_not_monthly_research_validated`
  - `research_validity_blocked -> target_horizon_not_monthly_aligned`
  - `evaluation_truth_blocked -> evaluation_family_latest_holdout_only`

New monthly-proxy candidate is defined as:

- promotion candidate in principle
- `promotion_readiness_status = blocked`
- clears only the target-alignment blocker
- remains blocked on evaluation truth

Control laws locked by this packet:

- `not_promotion_ready` means intentionally outside promotion consideration
- `blocked` means promotion candidate in principle, but hard gates failed
- `ready` is impossible unless all remaining promotion-hardening gates are satisfied
- clearing target alignment alone does not imply `ready`
- clearing evaluation truth alone does not imply `ready`

## Current Truth

The repo currently has:

- one implemented ML bridge variant using `forward_return_5`
- month-end `decision_ts` and next-open `action_ts`
- explicit bridge-only validity truth
- explicit ML promotion hardening state and blocker surfaces

What it does not yet have:

- a monthly-proxy `forward_return_20` label family
- a second ML strategy variant using `pred__forward_return_20`
- a code-bearing state transition from `not_promotion_ready` bridge to `blocked` monthly-proxy candidate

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
- `docs/30_build_phases/phase_01_market_data.md`
- `docs/30_build_phases/phase_01_market_data.md: invalid status completed`
- `docs/30_build_phases/phase_02_features.md`
- `docs/30_build_phases/phase_02_features.md: invalid status completed`
- `docs/40_task_briefs/completed/task_phase_01_market_data.md`
- `docs/40_task_briefs/completed/task_phase_01_market_data.md: invalid status completed`
- `docs/40_task_briefs/completed/task_phase_01_market_data.md: file in completed/ has invalid status completed`
- `docs/40_task_briefs/completed/task_phase_02_feature_store.md`
- `docs/40_task_briefs/completed/task_phase_02_feature_store.md: invalid status completed`
- `docs/40_task_briefs/completed/task_phase_02_feature_store.md: file in completed/ has invalid status completed`
- `docs/60_reviews/accepted/review_phase_01_market_data.md`
- `docs/60_reviews/accepted/review_phase_01_market_data.md: invalid status accepted`
- `docs/60_reviews/accepted/review_phase_01_market_data.md: file in accepted/ has invalid status accepted`
- `docs/60_reviews/accepted/review_phase_02_feature_store.md`
- `docs/60_reviews/accepted/review_phase_02_feature_store.md: invalid status accepted`
- `docs/60_reviews/accepted/review_phase_02_feature_store.md: file in accepted/ has invalid status accepted`
- `phase01_review_packet.md`
- `phase01_review_packet.md: invalid status scratch`
- `phase02_review_packet.md`
- `phase02_review_packet.md: invalid status scratch`
- `phase03_review_packet.md`
- `phase03_review_packet.md: invalid status scratch`
- `phase04_review_packet.md`
- `phase04_review_packet.md: invalid status scratch`
- `phase05_review_packet.md`
- `phase05_review_packet.md: invalid status scratch`
- `phase06_review_packet.md`
- `phase06_review_packet.md: invalid status scratch`
- `phase07_review_packet.md`
- `phase07_review_packet.md: invalid status scratch`
- `phase08_review_packet.md`
- `phase08_review_packet.md: invalid status scratch`
- `phase_file_map.md`
- `phase_file_map.md: invalid status scratch`
- `phase_file_map.md: broken repo-relative link app/market_data/lineage_registry.py (twice)`
- `phase_file_map.md: broken repo-relative link tests/market_data/test_legacy_bridges.py`
- `phase_review_packet_index.md`
- `phase_review_packet_index.md: invalid status scratch`

These are not widened in this packet.
