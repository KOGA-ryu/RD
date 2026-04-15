- status: active
- canonical_for: backtesting_rule_strategy_promotion_lane_doctrine_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief: Backtesting - Rule Strategy Promotion Lane Doctrine

## Objective

Define the next docs-only control packet for rule-strategy promotion-lane doctrine.

This packet does not authorize new rule variants, new role diversity, or rule/ML unification work. It freezes one control truth:

- current rule-strategy variants are all `promotion_candidate_in_principle`

The purpose of this packet is to formalize authority, not to invent fake bridge or comparison-only rule lanes for symmetry with ML.

## Scope

The later code-bearing slice defined by this packet should be bounded to:

- add one central rule-side role authority in `app/rule_strategy_registry.py`
- derive `promotion_endpoint_selectable` from `promotion_lane_role` everywhere
- expose rule-side role truth on strategy-facing manifests and reports
- gate `promotion_walk_forward` entry on `promotion_candidate_in_principle`
- keep current rule readiness and blocker computation unchanged except for surfacing role truth beside it

## Non-Goals

This packet does not authorize:

- new rule variants
- speculative future bridge or comparison-only rule lanes
- fold-geometry redesign
- cost-engine realism
- ML changes
- bundling the unrelated `fold_manifest_hash` `NameError` into this doctrine slice

## Required Role Authority

The later code slice must formalize one central rule-side role field:

- `promotion_lane_role = bridge | comparison_only | promotion_candidate_in_principle`

For current repo truth, the later code slice must lock this exact mapping only:

- `momentum_baseline_v1`
  - `promotion_lane_role = promotion_candidate_in_principle`
- `momentum_regime_gated_spy_10m_sma_cash_v1`
  - `promotion_lane_role = promotion_candidate_in_principle`
- `momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1`
  - `promotion_lane_role = promotion_candidate_in_principle`

This packet must be read narrowly:

- it formalizes authority
- it does not imply hidden rule-side role diversity
- it does not authorize future bridge or comparison-only mappings for current rule variants

## Required Source-Of-Truth Law

The later code slice must make `app/rule_strategy_registry.py` the sole authority for:

- `promotion_lane_role`

The later code slice must also preserve this rule:

- `promotion_endpoint_selectable` is derived from `promotion_lane_role`
- it is authored nowhere else

All downstream surfaces must resolve from registry truth:

- strategy-facing manifests
- promotion summaries
- rule strategy reports
- `promotion_walk_forward` entry validation
- control docs and discovery docs

## Required Meaning Of Current Role Truth

For current rule variants, `promotion_candidate_in_principle` means:

- eligible for promotion evaluation flows
- still `blocked | ready` only according to the existing rule promotion gates
- role truth does not imply readiness truth

The later code slice must preserve:

- clearing readiness blockers does not change role truth
- role truth and readiness truth stay separate

## Required Later Outputs

The later code slice should be expected to produce:

- one central rule-side role authority in `app/rule_strategy_registry.py`
- explicit `promotion_lane_role` on strategy-facing rule manifests and summaries
- derived `promotion_endpoint_selectable` on promotion-facing rule reports
- `promotion_walk_forward` validation that accepts only `promotion_candidate_in_principle`
- no speculative role diversity for current rule variants

## Required Future Tests

The later code slice must prove:

1. `app/rule_strategy_registry.py` is the sole authority for `promotion_lane_role`
2. `momentum_baseline_v1` resolves to `promotion_candidate_in_principle`
3. `momentum_regime_gated_spy_10m_sma_cash_v1` resolves to `promotion_candidate_in_principle`
4. `momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1` resolves to `promotion_candidate_in_principle`
5. `promotion_endpoint_selectable` is derived from role and not stored as an independent source of truth
6. rule strategy reports surface role truth explicitly
7. `promotion_walk_forward` accepts only `promotion_candidate_in_principle`
8. clearing readiness blockers does not change role truth
9. no speculative bridge or comparison-only rule lanes are introduced for current variants

## Follow-Up Explicitly Out Of Scope

Record this separately from the doctrine slice:

- `app/predictions/materialize.py` `fold_manifest_hash` `NameError`

It is a separate follow-up only. It must not be bundled into the later rule role implementation unless it becomes an actual execution blocker for that slice.

## Inputs

Use these current repo truths as prerequisites:

- [../completed/task_backtesting_rule_strategy_promotion_hardening.md](../completed/task_backtesting_rule_strategy_promotion_hardening.md)
- [../../60_reviews/accepted/review_backtesting_rule_strategy_promotion_hardening.md](../../60_reviews/accepted/review_backtesting_rule_strategy_promotion_hardening.md)
- [../../10_architecture/current_control_state.md](../../10_architecture/current_control_state.md)
- [../../10_architecture/promotion_frontier.md](../../10_architecture/promotion_frontier.md)

## Review Pair

Use [../../60_reviews/active/review_backtesting_rule_strategy_promotion_lane_doctrine.md](../../60_reviews/active/review_backtesting_rule_strategy_promotion_lane_doctrine.md) as the live review pair for this packet.
