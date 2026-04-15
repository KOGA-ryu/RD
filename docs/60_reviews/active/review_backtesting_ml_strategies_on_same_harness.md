- status: active
- canonical_for: backtesting_ml_strategies_on_same_harness_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Backtesting - ML Strategies On The Same Harness

## Review Metadata

- review_id: `review_backtesting_ml_strategies_on_same_harness`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/active/task_backtesting_ml_strategies_on_same_harness.md](../../40_task_briefs/active/task_backtesting_ml_strategies_on_same_harness.md)
- related_rule_strategy_review: [review_backtesting_rule_based_baseline_backtests.md](review_backtesting_rule_based_baseline_backtests.md)
- related_promotion_review: [../accepted/review_backtesting_rule_strategy_promotion_hardening.md](../accepted/review_backtesting_rule_strategy_promotion_hardening.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `docs-only ML bridge packet on the existing trained_model -> prediction_artifact -> simulation_run harness`

## Review Status

This review is `active`.

The packet now exists, but the later ML code-bearing slice remains open.

The repo now has enough stable upstream truth to define the first ML bridge slice cleanly:

- explicit rule-strategy timing and benchmark semantics on the monthly harness
- explicit market-data trust and classification surfaces for eligible-universe gating
- explicit promotion and provenance truth in the rule-strategy lane
- a stable existing ML graph from `feature_set` through `simulation_run`

## Packet Truth

This packet intentionally locks a narrow first ML posture:

- current deterministic OLS regression
- current `forward_return_5` label
- month-end calendar-driven decision clock
- monthly ranked-basket replay from trained-model scores
- latest-holdout single-fold only
- not promotion-ready
- `harness_compatibility_only_not_monthly_research_validated`

It also locks these bridge semantics explicitly:

- `pred__forward_return_5` remains a regression output
- in this first slice it is consumed only as a monthly cross-sectional ranking signal
- missing prediction rows for eligible names are excluded, counted, and surfaced explicitly
- only `fold_000` + `test` rows are replayed
- this slice proves harness compatibility only; it does not validate a research-ready monthly ML posture

## Current Truth

The packet is intentionally conservative because the repo still has these open realities:

- current ML defaults are still daily `forward_return_5` baseline semantics
- current rule-strategy promotion hardening does not automatically make ML promotion-ready
- latest-holdout remains the honest first ML evaluation posture on the existing ML graph
- cost sensitivity should remain diagnostic and post-simulation only in the first ML slice

## Validation Notes

This docs-only packet ran `python3 scripts/validate_docs.py`.

Current result: validator still fails on unrelated pre-existing repo docs outside this slice.

Observed unrelated failures:

- `.deltabench/26b4855_vs_1e507cf_benchmark_recommendation.md`
- `.deltabench/26b4855_vs_1e507cf_review_packet.md`
- `builder_handoff.md`
- `chat_commit_review_checklist.md`
- `docs/10_architecture/backtesting_library_cross_reference_plan.md`
- `docs/20_contracts/market_session_filter.md`
- `docs/30_build_phases/phase_01_market_data.md`
- `docs/30_build_phases/phase_02_features.md`
- `docs/40_task_briefs/completed/task_phase_01_market_data.md`
- `docs/40_task_briefs/completed/task_phase_02_feature_store.md`
- `docs/60_reviews/accepted/review_phase_01_market_data.md`
- `docs/60_reviews/accepted/review_phase_02_feature_store.md`
- `phase01_review_packet.md`
- `phase02_review_packet.md`
- `phase03_review_packet.md`
- `phase04_review_packet.md`
- `phase05_review_packet.md`
- `phase06_review_packet.md`
- `phase07_review_packet.md`
- `phase08_review_packet.md`
- `phase_file_map.md`
- `phase_review_packet_index.md`

These are not widened in this packet.
