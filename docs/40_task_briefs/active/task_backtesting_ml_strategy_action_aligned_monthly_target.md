- status: active
- canonical_for: backtesting_ml_strategy_action_aligned_monthly_target_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief: Backtesting - ML Strategy Action-Aligned Monthly Target

## Objective

Define the next docs-only control packet for the first exact monthly ML target on the existing trained-model strategy harness.

This packet introduces one new exact-target candidate while preserving both existing ML variants exactly as they are:

- the `forward_return_5` bridge remains harness-only and `not_promotion_ready`
- the `forward_return_20` candidate remains a monthly proxy and stays `blocked`

This packet does not authorize implementation yet. It freezes the exact target semantics and state-machine consequences for the next code-bearing slice.

## Scope

The later code-bearing slice defined by this packet should be bounded to:

- add one exact action-aligned monthly label family
- add one matching trained-model strategy variant
- preserve daily ordinary prediction generation plus month-end strategy projection
- preserve month-end `decision_ts` and next-open `action_ts`
- preserve `SPY` benchmark symmetry on the same semantic surface
- keep score usage as ranking-only
- keep missing-prediction handling as `exclude_and_count`
- keep all remaining promotion-hardening gates separate from target correctness

## Non-Goals

This packet does not authorize:

- new model families beyond current deterministic OLS
- reinterpretation of the `forward_return_20` proxy candidate as exact
- cost-engine realism
- generic unification with rule-strategy reports
- a promotion-ready claim by target change alone
- any widening of generic prediction semantics away from ordinary dataset-backed scoring

## Candidate Locked By This Packet

Define one new future candidate only:

- `ml_strategy_variant = ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1`
- `prediction_source_family = trained_model`
- `score_semantics = regression_forward_return`
- `prediction_column = pred__action_hold_monthly_return`
- `label_column = action_hold_monthly_return`
- `training_target_column = y__action_hold_monthly_return`
- `ml_score_usage_semantics = monthly_cross_sectional_ranking_only`
- `missing_prediction_policy = exclude_and_count`
- `decision_clock = market_calendar_month_end_close`
- `action_timing_policy = next_bar_open`
- `rebalance_frequency = monthly`
- `basket_target_count = 20`
- `benchmark_symbol = SPY`

Keep the model family fixed as current deterministic OLS.

## Exact Label Math

The later code slice must implement this label with exact action-aligned semantics:

- anchor row is the ordinary daily graph row at month-end `decision_ts = d0`
- `action_entry_ts = next_trading_day_open(d0)`
- `d1` is the next market-calendar month-end decision after `d0`
- `action_exit_ts = next_trading_day_open(d1)`
- label value is `adjusted_open(action_exit_ts) / adjusted_open(action_entry_ts) - 1`

These anchor rules are mandatory:

- `decision_ts` comes from the market-calendar month-end spine
- `action_entry_ts` and `action_exit_ts` must exist exactly
- the label is not allowed to substitute a month-end close, nearest bar, or synthetic monthly series
- the label is not allowed to use a separately materialized month-end-only bar set

If either exact anchor is missing:

- the label is absent
- the row is excluded
- the exclusion is counted and surfaced

No padding, nearest-bar fallback, or “calendar-month enough” substitution is allowed.

## Required Exact-Target Truth

The later code slice must carry exact target truth surfaces for this candidate:

- `label_formula_family = next_open_to_next_rebalance_open_simple_return`
- `target_horizon_family = monthly_rebalance_action_aligned`
- `target_alignment_truth = action_aligned_monthly_rebalance_exact`
- `strategy_validity_truth = action_aligned_monthly_candidate`

This packet is the first one that authorizes an ML candidate that is not a proxy target by design.

## Prediction Generation Shape

The later code slice must preserve the current graph shape:

- predictions are generated daily on the ordinary ML graph
- those daily `pred__action_hold_monthly_return` rows remain ordinary prediction artifacts with no strategy meaning by themselves
- strategy meaning begins only after filtering to market-calendar month-end `decision_ts`
- `decision_ts` remains the canonical strategy key
- `action_ts` remains next trading-day open
- symbols do not define the strategy clock

This packet does not authorize switching to decision-date-only prediction generation.

## Month-End Strategy Consumption Rules

The later code slice must preserve these strategy rules:

- ranking is `pred__action_hold_monthly_return DESC`, then `ticker ASC`
- missing prediction rows at a month-end `decision_ts` are excluded and counted
- underfilled basket equal-weights what exists
- zero-selected month holds cash

## Required State Machine

The later code slice must preserve a three-variant ML target state machine.

Current bridge remains:

- `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
- `promotion_readiness_status = not_promotion_ready`
- blockers still surfaced:
  - `research_validity_blocked -> bridge_variant_not_monthly_research_validated`
  - `research_validity_blocked -> target_horizon_not_monthly_aligned`
  - `evaluation_truth_blocked -> evaluation_family_latest_holdout_only`

Current monthly-proxy candidate remains:

- `ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`
- `promotion_readiness_status = blocked`
- still carries proxy-target truth and remains blocked on remaining promotion-hardening gates

New exact action-aligned candidate is defined as:

- promotion candidate in principle
- `promotion_readiness_status = blocked`
- clears only the target/proxy blocker family
- still remains blocked until all remaining promotion-hardening gates pass

These laws must be enforced:

- `not_promotion_ready` means intentionally outside promotion consideration
- `blocked` means promotion candidate in principle, but hard gates failed
- `ready` is impossible unless all remaining promotion-hardening gates are satisfied
- clearing target semantics alone does not imply `ready`
- clearing evaluation truth alone does not imply `ready`
- clearing both target semantics and evaluation truth still does not imply `ready` unless benchmark, provenance, adjusted-parent, classification, and exact semantic-payload gates also pass

## Required Benchmark Symmetry

The later code slice must preserve benchmark symmetry for all three ML variants:

- `SPY` uses the same month-end `decision_ts`
- `SPY` uses the same derived next-open `action_ts`
- `SPY` uses the same valuation convention as the strategy comparison surface

This packet does not authorize benchmark comparison on a different anchor simply because raw `SPY` bars exist.

## Required Outputs

The later code slice should be expected to produce:

- one new exact action-aligned monthly label family
- one new trained-model strategy variant using that exact target
- explicit exact-target truth in manifests and reports
- explicit preservation of the existing bridge and proxy candidate state
- unchanged benchmark symmetry on the same semantic surface

## Required Future Tests

The later code slice must prove:

1. label math is exactly `adjusted_open(action_exit_ts) / adjusted_open(action_entry_ts) - 1`
2. `action_entry_ts` is the next trading-day open after the month-end `decision_ts`
3. `action_exit_ts` is the next trading-day open after the next month-end `decision_ts`
4. missing exact entry or exit anchors make the label absent and counted
5. prediction generation remains daily
6. non-month-end prediction rows carry no strategy meaning until month-end filtering
7. ranking uses `pred__action_hold_monthly_return DESC`, then `ticker ASC`
8. missing month-end predictions are excluded and counted explicitly
9. `SPY` stays on the same `decision_ts -> action_ts` anchor and valuation convention as the strategy
10. current `forward_return_5` bridge remains unchanged and `not_promotion_ready`
11. current `forward_return_20` candidate remains `blocked` as a proxy-target candidate
12. new `action_hold_monthly` candidate enters as `blocked`, not `ready`
13. manifests and reports carry the exact-target truth and do not describe the new candidate as `proxy`

## Inputs

Use these current repo truths as prerequisites:

- [task_backtesting_ml_strategies_on_same_harness.md](task_backtesting_ml_strategies_on_same_harness.md)
- [task_backtesting_ml_strategy_promotion_hardening.md](task_backtesting_ml_strategy_promotion_hardening.md)
- [task_backtesting_ml_strategy_monthly_target_alignment.md](task_backtesting_ml_strategy_monthly_target_alignment.md)
- [task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md](task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md)
- [../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md](../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md)
- [../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md](../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md)
- [../../60_reviews/active/review_backtesting_ml_strategy_monthly_target_alignment.md](../../60_reviews/active/review_backtesting_ml_strategy_monthly_target_alignment.md)
- [../../60_reviews/active/review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md](../../60_reviews/active/review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md)
- [../../10_architecture/research_adoption_matrix.md](../../10_architecture/research_adoption_matrix.md)
- [../../20_contracts/label_spec.md](../../20_contracts/label_spec.md)
- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)

## Review Pair

Use [../../60_reviews/active/review_backtesting_ml_strategy_action_aligned_monthly_target.md](../../60_reviews/active/review_backtesting_ml_strategy_action_aligned_monthly_target.md) as the live review pair for this packet.
