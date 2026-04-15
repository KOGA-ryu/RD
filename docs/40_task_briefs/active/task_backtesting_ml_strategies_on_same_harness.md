- status: active
- canonical_for: backtesting_ml_strategies_on_same_harness_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief: Backtesting - ML Strategies On The Same Harness

## Objective

Define the next docs-only control packet for the first trained-model strategy slice on the existing `prediction_artifact -> simulation_run` harness.

This packet is the entrypoint for the later code-bearing ML bridge slice. It does not authorize new model families, new target horizons, or ML promotion claims.

## Scope

The later ML code slice should be bounded to one first posture only:

- `ml_strategy_variant = ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
- current deterministic OLS regression
- current `forward_return_5` label
- month-end calendar-driven selection
- monthly `Top 20`, `long_only`, `equal_weight`
- `SPY` benchmark
- latest-holdout single-fold only
- explicitly not promotion-ready
- explicitly `harness_compatibility_only_not_monthly_research_validated`

## Non-Goals

This packet does not authorize:

- new label horizons such as `forward_return_20` or `forward_return_21`
- richer model families beyond current deterministic OLS
- ML walk-forward or ML promotion hardening
- factor-neutralization, residualization, or target redesign
- generic unification of rule-strategy and ML report families
- a second artifact family

## Required Control Questions

The later code slice must answer, explicitly:

1. how `pred__forward_return_5` is consumed as a monthly cross-sectional ranking signal without pretending it is calibrated expected-return truth or a target weight
2. how month-end `decision_ts` is derived from the market-calendar spine and kept separate from derived `action_ts`
3. how eligible symbols with missing prediction rows are excluded, counted explicitly, and surfaced in reports
4. how the existing ML artifact graph is reused without widening the first slice into ML walk-forward or promotion semantics

## Required Outputs

The later code slice should be expected to produce:

- one operator surface: `run-ml-strategy`
- one first ML variant:
  - `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
- one monthly ranked-basket simulation-spec family for trained-model regression outputs
- one ML report family:
  - `ml_strategy_rebalance_summary`
  - `ml_strategy_turnover_summary`
  - `ml_strategy_benchmark_comparison`
  - `ml_strategy_cost_sensitivity`
  - `ml_strategy_latest_holdout_summary`
- explicit provisional truth fields carried through manifests and reports:
  - `ml_score_usage_semantics = monthly_cross_sectional_ranking_only`
  - `missing_prediction_policy = exclude_and_count`
  - `temporal_evaluation_mode = latest_holdout_single_fold_only`
  - `promotion_readiness_status = not_promotion_ready`

## First-Variant Semantics

The later code slice must lock these semantics exactly:

- `prediction_source_family = trained_model`
- score column consumed by simulation: `pred__forward_return_5`
- score usage meaning: monthly cross-sectional ranking only
- ranking rule: `pred__forward_return_5 DESC`, then `ticker ASC`
- basket target count: `20`
- underfill rule:
  - equal-weight what exists
  - hold cash if zero names qualify
- eligible universe source:
  - existing market-data trust, classification, and benchmark surfaces
- missing prediction rule:
  - if a symbol is eligible at `decision_ts` but has no prediction row, it is excluded from ranking
  - that exclusion must be counted explicitly
- benchmark:
  - `SPY`
  - same first-actionability anchor and valuation convention as the strategy

## Time And Evaluation Truth

The later code slice must keep timing and evaluation posture exact:

- `decision_ts` is the canonical strategy key
- decision dates come from the market-calendar month-end spine, not sparse symbol rows
- `action_ts` is the next trading-day open
- only `fold_000` + `test` rows are replayed
- no `train` replay
- no `validation` replay
- no ML walk-forward in this first slice
- no promotion-ready reporting in this first slice
- this slice proves harness compatibility only; it does not validate a research-ready monthly ML posture

## Inputs

Use these current repo truths as prerequisites:

- [task_post_phase_hardening_massive_backtesting_program_v1.md](task_post_phase_hardening_massive_backtesting_program_v1.md)
- [task_backtesting_rule_based_baseline_backtests.md](task_backtesting_rule_based_baseline_backtests.md)
- [../completed/task_backtesting_rule_strategy_promotion_hardening.md](../completed/task_backtesting_rule_strategy_promotion_hardening.md)
- [../../60_reviews/active/review_backtesting_rule_based_baseline_backtests.md](../../60_reviews/active/review_backtesting_rule_based_baseline_backtests.md)
- [../../10_architecture/strategy_calculator_blueprint.md](../../10_architecture/strategy_calculator_blueprint.md)
- [../../10_architecture/research_adoption_matrix.md](../../10_architecture/research_adoption_matrix.md)
- [../../10_architecture/quant_research_doctrine.md](../../10_architecture/quant_research_doctrine.md)
- [../../20_contracts/label_spec.md](../../20_contracts/label_spec.md)
- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md)
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)

## Review Pair

Use [../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md](../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md) as the live review pair for this packet.
