- status: active
- canonical_for: backtesting_ml_strategy_monthly_target_alignment_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief: Backtesting - ML Strategy Monthly Target Alignment

## Objective

Define the next docs-only control packet for the first monthly-proxy ML candidate on the existing `trained_model -> prediction_artifact -> simulation_run` harness.

This packet introduces one future monthly-proxy candidate while keeping the current `forward_return_5` bridge unchanged.

It is not permission to widen into new model families, new evaluation families, or promotion-ready claims.

## Scope

The later code-bearing slice defined by this packet should be bounded to:

- add the first monthly-proxy ML label horizon
- add one matching trained-model strategy variant
- preserve the current month-end `decision_ts` and next-open `action_ts` harness
- preserve `SPY` benchmark symmetry on the same semantic surface
- keep score usage as ranking-only, not calibrated expected return or target weight
- preserve `exclude_and_count` handling for missing predictions

## Non-Goals

This packet does not authorize:

- model families beyond current deterministic OLS
- new target redesign beyond the first `20`-bar monthly-proxy candidate
- ML walk-forward implementation
- promotion-ready claims
- cost-engine realism
- generic unification with rule-strategy reports

## Candidate Locked By This Packet

Define one future ML candidate only:

- `ml_strategy_variant = ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`
- `prediction_source_family = trained_model`
- `score_semantics = regression_forward_return`
- `prediction_column = pred__forward_return_20`
- `ml_score_usage_semantics = monthly_cross_sectional_ranking_only`
- `missing_prediction_policy = exclude_and_count`
- `decision_clock = market_calendar_month_end_close`
- `action_timing_policy = next_bar_open`
- `rebalance_frequency = monthly`
- `basket_target_count = 20`
- `benchmark_symbol = SPY`

Keep the model family fixed as current deterministic OLS.

## Exact Label Math

The later code slice must implement the candidate label with this exact anchor and window:

- anchor row is the strategy month-end `decision_ts = t`
- `close(t)` means the anchor row's daily-bar close from the ordinary daily prediction/label graph
- `close(t)` does not mean a separately materialized month-end-only series
- label value is `close(t+20 bars) / close(t) - 1`
- `label_window_start_ts = t+1 bar`
- `label_window_end_ts = t+20 bars`
- anchor convention is close-to-close, not next-open-to-future-close

## Required Proxy Truth

This candidate is a monthly proxy, not a true calendar-month target.

The later code slice must carry the word `proxy` through manifests and reports.

Required future truth surfaces:

- `label_formula_family = forward_return_20_simple_return`
- `target_horizon_bars = 20`
- `target_alignment_truth = monthly_proxy_20_bar_close_to_close_not_calendar_month_exact`

The packet must not allow this target to be described as a true calendar-month horizon.

## Prediction Generation Shape

The later code slice must preserve the current graph shape:

- predictions are generated daily on the ordinary ML graph
- those daily `pred__forward_return_20` rows remain ordinary prediction artifacts with no strategy meaning by themselves
- strategy meaning begins only after filtering to market-calendar month-end `decision_ts`
- `decision_ts` remains the canonical strategy key
- `action_ts` remains next trading-day open
- symbols do not define the strategy clock

This packet does not authorize switching to decision-date-only prediction generation.

## Month-End Strategy Consumption Rules

The later code slice must preserve these strategy rules:

- ranking is `pred__forward_return_20 DESC`, then `ticker ASC`
- missing prediction rows at a month-end `decision_ts` are excluded and counted
- underfilled basket equal-weights what exists
- zero-selected month holds cash

## Required State Machine Transition

The later code slice must treat the current bridge and the new candidate as distinct state-machine cases.

Current bridge remains:

- `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
- `promotion_readiness_status = not_promotion_ready`
- blockers still surfaced:
  - `research_validity_blocked -> bridge_variant_not_monthly_research_validated`
  - `research_validity_blocked -> target_horizon_not_monthly_aligned`
  - `evaluation_truth_blocked -> evaluation_family_latest_holdout_only`

New `forward_return_20` candidate must be defined as:

- promotion candidate in principle
- `promotion_readiness_status = blocked`
- clears only:
  - `research_validity_blocked -> target_horizon_not_monthly_aligned`
- still blocked on:
  - `evaluation_truth_blocked -> evaluation_family_latest_holdout_only`

The later code slice must enforce these laws:

- `not_promotion_ready` means intentionally outside promotion consideration
- `blocked` means promotion candidate in principle, but hard gates failed
- `ready` is impossible unless all remaining promotion-hardening gates are satisfied
- clearing target alignment alone does not imply `ready`
- clearing evaluation truth alone does not imply `ready`

## Required Benchmark Symmetry

The later code slice must preserve benchmark symmetry for both the old bridge and the new candidate:

- `SPY` uses the same month-end `decision_ts`
- `SPY` uses the same derived next-open `action_ts`
- `SPY` uses the same valuation convention as the strategy comparison surface

The packet does not authorize benchmark comparison on a different anchor just because raw `SPY` bars exist.

## Required Outputs

The later code slice should be expected to produce:

- one new monthly-proxy label family and prediction column
- one new trained-model monthly strategy variant
- explicit proxy truth in manifests and reports
- explicit state-machine transition between the current bridge and the new candidate
- explicit benchmark symmetry on the same semantic surface as the strategy

## Required Future Tests

The later code slice must prove:

1. `forward_return_20` label math is exactly `close(t+20) / close(t) - 1`
2. `close(t)` is sourced from the anchor row in the ordinary daily graph, not a separate month-end series
3. `label_window_start_ts` and `label_window_end_ts` follow exact `t+1` / `t+20` bar semantics
4. prediction generation remains daily
5. non-month-end `pred__forward_return_20` rows carry no strategy meaning until month-end filtering
6. ranking uses `pred__forward_return_20 DESC`, then `ticker ASC`
7. missing month-end predictions are excluded and counted explicitly
8. `SPY` stays on the same `decision_ts -> action_ts` anchor as the strategy
9. current `forward_return_5` bridge remains unchanged and `not_promotion_ready`
10. new `forward_return_20` candidate is `blocked`, not `ready`
11. clearing evaluation truth later still does not imply `ready` without the remaining promotion-hardening gates
12. manifests and reports carry the explicit proxy truth, including the word `proxy`

## Inputs

Use these current repo truths as prerequisites:

- [task_backtesting_ml_strategies_on_same_harness.md](task_backtesting_ml_strategies_on_same_harness.md)
- [task_backtesting_ml_strategy_promotion_hardening.md](task_backtesting_ml_strategy_promotion_hardening.md)
- [../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md](../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md)
- [../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md](../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md)
- [../../10_architecture/research_adoption_matrix.md](../../10_architecture/research_adoption_matrix.md)
- [../../10_architecture/quant_research_doctrine.md](../../10_architecture/quant_research_doctrine.md)
- [../../20_contracts/label_spec.md](../../20_contracts/label_spec.md)
- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)

## Review Pair

Use [../../60_reviews/active/review_backtesting_ml_strategy_monthly_target_alignment.md](../../60_reviews/active/review_backtesting_ml_strategy_monthly_target_alignment.md) as the live review pair for this packet.
