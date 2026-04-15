- status: active
- canonical_for: backtesting_rule_strategy_promotion_lane_doctrine_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Backtesting - Rule Strategy Promotion Lane Doctrine

## Review Metadata

- review_id: `review_backtesting_rule_strategy_promotion_lane_doctrine`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/active/task_backtesting_rule_strategy_promotion_lane_doctrine.md](../../40_task_briefs/active/task_backtesting_rule_strategy_promotion_lane_doctrine.md)
- related_rule_promotion_review: [../accepted/review_backtesting_rule_strategy_promotion_hardening.md](../accepted/review_backtesting_rule_strategy_promotion_hardening.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `docs-only rule-strategy promotion-lane doctrine packet on top of the current rule promotion frontier`

## Review Status

This review is `active`.

The packet now exists, but the later code-bearing rule role slice remains open.

## Packet Truth

This packet freezes one narrow control truth:

- all current rule-strategy variants are `promotion_candidate_in_principle`

This packet does not authorize:

- speculative bridge or comparison-only rule lanes
- new rule variants
- a readiness upgrade by role doctrine alone

## Role Truth

The packet requires one future central rule-side field:

- `promotion_lane_role = bridge | comparison_only | promotion_candidate_in_principle`

For current repo truth, the required mapping is exact and narrow:

- `momentum_baseline_v1`
  - `promotion_candidate_in_principle`
- `momentum_regime_gated_spy_10m_sma_cash_v1`
  - `promotion_candidate_in_principle`
- `momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1`
  - `promotion_candidate_in_principle`

The packet exists to formalize authority, not to imply hidden rule-side role diversity.

## Source-Of-Truth Law

The packet requires the later code-bearing slice to make:

- `app/rule_strategy_registry.py`

the sole future authority for:

- `promotion_lane_role`

It also requires:

- `promotion_endpoint_selectable` must be derived from role truth
- docs and reports are downstream consumers, not peer authors

## State And Readiness Truth

The packet preserves the existing separation:

- role truth
- readiness truth

For current rule variants:

- role remains `promotion_candidate_in_principle`
- readiness remains governed by the existing rule promotion gates

This remains the law:

- clearing readiness blockers does not change role truth
- role truth does not imply readiness truth

## Separate Follow-Up

The packet records one unrelated follow-up that stays out of scope:

- `app/predictions/materialize.py` `fold_manifest_hash` `NameError`

That bug is not part of this doctrine slice and must not be bundled into the later rule role implementation unless it becomes an actual blocker for that future work.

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
