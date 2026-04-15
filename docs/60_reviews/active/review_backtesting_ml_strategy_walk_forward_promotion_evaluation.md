- status: active
- canonical_for: backtesting_ml_strategy_walk_forward_promotion_evaluation_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Backtesting - ML Strategy Walk-Forward Promotion Evaluation

## Review Metadata

- review_id: `review_backtesting_ml_strategy_walk_forward_promotion_evaluation`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/active/task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md](../../40_task_briefs/active/task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md)
- related_ml_bridge_review: [review_backtesting_ml_strategies_on_same_harness.md](review_backtesting_ml_strategies_on_same_harness.md)
- related_ml_promotion_review: [review_backtesting_ml_strategy_promotion_hardening.md](review_backtesting_ml_strategy_promotion_hardening.md)
- related_monthly_proxy_review: [review_backtesting_ml_strategy_monthly_target_alignment.md](review_backtesting_ml_strategy_monthly_target_alignment.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `docs-only walk-forward promotion-evaluation packet for the monthly-proxy ML candidate`

## Review Status

This review is `active`.

The packet now exists, but the later code-bearing walk-forward ML evaluation slice remains open.

## Packet Truth

This packet intentionally introduces no new strategy family and no new target redesign.

It defines the first honest promotion-evaluation architecture for:

- `ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`

It locks these truths:

- real ML promotion evaluation must be true walk-forward, not relabeled latest-holdout
- fold-local daily predictions remain ordinary prediction artifacts with no strategy meaning by themselves
- the final strategy-facing artifact must be an aggregated month-end projection artifact
- row-level provenance survives into the final strategy artifact
- the `forward_return_20` target remains explicitly `proxy`

## Fold-Ownership Truth

This packet freezes overlap handling now.

Chosen owner rule:

- `latest_fold_wins`

Meaning:

- full 12-month fold-local `test` windows stay available for fold-local diagnostics
- if the same `(ticker, decision_ts)` appears in multiple realized folds, the owning fold is the realized fold with the latest `test_start_decision_ts` that still contains that `decision_ts`
- only owner rows may enter the final aggregated strategy projection artifact

Control invariant:

- exactly one projected row per `(ticker, decision_ts)` in the final strategy artifact

This was frozen here to avoid leaving duplicate ownership to implementation mood.

## Label-Boundary Truth

This packet also freezes label-window leakage rules for `forward_return_20`.

The required later code slice must enforce:

- train rows may not have `label_window_end_ts` crossing into that fold's test horizon
- test rows counted for fold-local evaluation or strategy ownership must have fully realizable labels inside that fold's test horizon
- no padding, nearest-bar fallback, or calendar-month cosplay is allowed when `t+20` does not exist cleanly

## State-Machine Truth

The packet preserves the ML state machine:

Current bridge remains:

- `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
- `promotion_readiness_status = not_promotion_ready`

Current monthly-proxy candidate remains before walk-forward:

- `ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`
- `promotion_readiness_status = blocked`
- blocker includes `evaluation_truth_blocked -> evaluation_family_latest_holdout_only`

Law locked by this packet:

- clearing evaluation truth is necessary
- clearing evaluation truth alone is not sufficient for `ready`

## Benchmark Truth

This packet keeps benchmark truth on the same semantic surface as the strategy:

- same month-end `decision_ts`
- same next-open `action_ts`
- same valuation convention
- same shared ML benchmark-preflight helper

The packet does not allow benchmark comparison on a different anchor simply because `SPY` bars exist.

## Current Truth

The repo currently has:

- an implemented `forward_return_5` monthly bridge
- an implemented `forward_return_20` monthly-proxy candidate
- explicit ML blocker, provenance, benchmark, and state-machine truth

What it does not yet have:

- a real rolling walk-forward ML split config
- per-fold ML training and per-fold ordinary daily prediction runs
- a final aggregated owner-resolved month-end strategy projection artifact for promotion evaluation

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
