- status: active
- canonical_for: backtesting_ml_strategy_promotion_hardening_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Backtesting - ML Strategy Promotion Hardening

## Review Metadata

- review_id: `review_backtesting_ml_strategy_promotion_hardening`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/active/task_backtesting_ml_strategy_promotion_hardening.md](../../40_task_briefs/active/task_backtesting_ml_strategy_promotion_hardening.md)
- related_ml_bridge_review: [review_backtesting_ml_strategies_on_same_harness.md](review_backtesting_ml_strategies_on_same_harness.md)
- related_rule_strategy_promotion_review: [../accepted/review_backtesting_rule_strategy_promotion_hardening.md](../accepted/review_backtesting_rule_strategy_promotion_hardening.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `code-bearing ML promotion hardening on top of the existing trained_model monthly strategy harness`

## Review Status

This review is `active`.

This slice is now implemented and the review remains open for follow-on scrutiny.

The repo now carries these ML promotion-truth surfaces explicitly:

- hierarchical ML promotion-readiness states and blocker families
- benchmark preflight on the same decision spine, action-timing posture, and valuation surface as the strategy
- explicit ML promotion provenance with no silent legacy promotion upgrades
- strict strategy-facing ML validation that rejects missing or wrong classification truth, benchmark truth, or walk-forward provenance closure

## Packet Truth

This slice intentionally does not authorize ML promotion-ready claims for the current bridge.

It preserves these truths explicitly:

- `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1` remains a harness-only bridge
- the current bridge stays `promotion_readiness_status = not_promotion_ready`
- the current bridge still has known blockers that must be surfaced explicitly
- solving evaluation truth later must not silently clear research-validity blockers such as target/horizon misalignment

It also keeps benchmark truth as first-class promotion truth:

- same month-end `decision_ts` spine as the strategy
- same next-open `action_ts` convention
- same first actionable anchor
- same valuation convention on the comparison surface

## Current Truth

The repo now carries the first ML bridge slice and the exact action-aligned promotion candidate on the same harness, but bridge truth remains intentionally narrow:

- current deterministic OLS
- current `forward_return_5` label
- monthly cross-sectional ranking bridge only
- latest-holdout single-fold only
- explicit `harness_compatibility_only_not_monthly_research_validated`

That means the active ML hardening slice had to harden state, blockers, benchmark truth, and provenance without pretending the repo already has:

- research-valid monthly ML target/horizon semantics
- walk-forward ML promotion truth
- promotion-ready benchmark/comparison semantics by default

## Validation Notes

Relevant implementation validation completed:

- `./.venv/bin/pytest -q tests/test_ml_strategy.py`
- `./.venv/bin/pytest -q tests/test_duckdb_reports.py`
- `./.venv/bin/pytest -q tests/market_data/test_inspection.py -k ml_strategy`
- `python3 -m compileall app tests`
- `python3 scripts/validate_docs.py`

Current validator result is green for the repo-wide markdown set.
