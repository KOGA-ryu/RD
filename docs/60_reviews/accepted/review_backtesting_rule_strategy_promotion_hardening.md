- status: archived
- canonical_for: backtesting_rule_strategy_promotion_hardening_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Backtesting - Rule Strategy Promotion Hardening

## Review Metadata

- review_id: `review_backtesting_rule_strategy_promotion_hardening`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/completed/task_backtesting_rule_strategy_promotion_hardening.md](../../40_task_briefs/completed/task_backtesting_rule_strategy_promotion_hardening.md)
- related_rule_strategy_review: [../active/review_backtesting_rule_based_baseline_backtests.md](../active/review_backtesting_rule_based_baseline_backtests.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `code-bearing promotion hardening on the existing rule_strategy harness`

## Review Status

This review is archived as the accepted record for the completed rule-strategy promotion-hardening slice.

The repo now carries these promotion-truth surfaces explicitly:

- adjusted-parent verification now requires observed-data consistency, not only metadata agreement
- fold geometry is promoted into a persisted walk-forward truth surface with content hashes
- benchmark actionability blockers are explicit promotion blockers rather than generic fold failure
- promotion-mode reporting distinguishes completed promotion output from semantic downgrade blockage

## Current Truth

The repo already carries:

- explicit rule-strategy provenance fields
- central registry-backed formula-family semantics
- `provenance_resolution` on rule-strategy report surfaces
- strict read-time validation for current rule-strategy compatibility

The completed slice preserved these live limitations explicitly:

- `split_adjusted_verified` now depends on both source semantics and observed-data consistency, not just `adj_close` presence
- classification registry v1 is ticker-keyed and operational, not historically perfect
- promotion-mode trust still depends on strict fold/warm-up satisfaction and no semantic downgrades

## Validation Notes

Relevant implementation validation completed:

- `./.venv/bin/pytest -q tests/backtesting/test_rule_baseline.py`
- `./.venv/bin/pytest -q tests/market_data/test_inspection.py`
- `./.venv/bin/pytest -q tests/test_duckdb_reports.py`
- `python3 -m compileall app tests`
- `python3 scripts/validate_docs.py`

Current validator result is green for the repo-wide markdown set.
