- status: archived
- canonical_for: backtesting_rule_strategy_promotion_hardening_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief: Backtesting - Rule Strategy Promotion Hardening

## Objective

Record the completed code-bearing promotion-hardening slice on the existing `rule_strategy` harness.

This task is now historical scope for the implemented hardening pass. It is not permission to widen into new strategy families.

## Scope

The implemented hardening slice was bounded to:

- split-adjusted verification provenance
- classification-registry truth hardening
- strict walk-forward generator and validation
- no silent semantic downgrades at read time or report time

## Non-Goals

This packet does not authorize:

- new strategy variants
- long-short behavior
- inverse-vol or realized-vol sizing expansion
- cost-engine realism work
- a second artifact family

## Required Control Questions

The implemented code slice answered, explicitly:

1. what exact source semantics qualify a parent for `split_adjusted_verified`
2. how classification-registry truth is versioned, audited, and kept honest when ticker-keyed v1 is only operationally useful
3. how `promotion_walk_forward` fails hard when fold geometry or warm-up requirements cannot be satisfied
4. how old artifacts and reports avoid silently downgrading explicit provenance into legacy-normalized convenience

## Required Outputs

The implemented code slice produced:

- hardened manifests and validation for adjusted-parent provenance
- stricter walk-forward fold validation on the month-end decision spine
- hardened classification-registry truth surfaces
- promotion reports that fail or block rather than quietly downgrade semantics

## Inputs

Use these current repo truths as prerequisites:

- [../active/task_backtesting_rule_based_baseline_backtests.md](../active/task_backtesting_rule_based_baseline_backtests.md)
- [../../60_reviews/active/review_backtesting_rule_based_baseline_backtests.md](../../60_reviews/active/review_backtesting_rule_based_baseline_backtests.md)
- [../../10_architecture/research_adoption_matrix.md](../../10_architecture/research_adoption_matrix.md)
- [../../10_architecture/strategy_calculator_blueprint.md](../../10_architecture/strategy_calculator_blueprint.md)

## Review Pair

See [../../60_reviews/accepted/review_backtesting_rule_strategy_promotion_hardening.md](../../60_reviews/accepted/review_backtesting_rule_strategy_promotion_hardening.md) for the accepted review record for this slice.
