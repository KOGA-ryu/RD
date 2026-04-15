- status: active
- canonical_for: backtesting_ml_strategy_walk_forward_promotion_evaluation_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief: Backtesting - ML Strategy Walk-Forward Promotion Evaluation

## Objective

Define the next docs-only control packet for the first real ML promotion-evaluation family on the existing `trained_model -> prediction_artifact -> simulation_run` harness.

This packet does not authorize new model families, new target redesign, or promotion-ready claims by default. It freezes the architecture and truth surfaces required for an honest walk-forward evaluation slice.

## Scope

The later code-bearing slice defined by this packet should be bounded to:

- add real ML walk-forward split geometry on the current harness
- train one model per realized fold
- score fold-local daily `test` rows per fold
- aggregate fold-local predictions into one final month-end strategy projection artifact
- preserve the existing month-end `decision_ts` and next-open `action_ts` strategy surface
- preserve `SPY` benchmark symmetry on the same semantic surface
- preserve explicit promotion blockers and state-machine truth

## Non-Goals

This packet does not authorize:

- new model families beyond current deterministic OLS
- new target redesign beyond the existing `forward_return_20` monthly-proxy candidate
- reinterpretation of the current `forward_return_5` bridge as promotable
- cost-engine realism
- generic unification of ML and rule-strategy reports
- weakening generic prediction into a free-form multi-stage abstraction

## Candidate Locked By This Packet

The only ML candidate that may enter real promotion evaluation under this packet is:

- `ml_strategy_variant = ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`

Current bridge remains outside promotion consideration:

- `ml_strategy_variant = ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
- `promotion_readiness_status = not_promotion_ready`

## Required Walk-Forward Architecture

The later code slice must implement this exact shape:

1. one multi-fold `dataset_build` using `rolling_walk_forward_36m_train_12m_test_1m`
2. one `training_run` per realized fold
3. one ordinary daily `prediction_run` per realized fold, consuming that fold's `model_artifact`
4. one final aggregated ML strategy month-end projection artifact built from fold-local daily `test` predictions

The wall stays hard:

- generic prediction remains `dataset_build -> prediction_artifact`
- walk-forward orchestration is a higher-level ML strategy evaluation flow
- the repo must not generalize `input_artifact_type = prediction_artifact` into a casual generic prediction option
- the final strategy artifact must be a projection-stage artifact with explicit role semantics

## Required Fold Geometry

The later code slice must use:

- `train_month_count = 36`
- `test_month_count = 12`
- `step_month_count = 1`
- decision spine = market-calendar month-end `decision_ts`
- `action_ts = next_bar_open`

Fold realization must be calendar-driven, not inferred from sparse surviving symbol rows.

## Required Fold Ownership Rule

The packet freezes overlap handling now.

Use:

- full 12-month fold-local `test` windows remain available for fold-local diagnostics
- aggregated strategy projection uses `latest_fold_wins`

Exact owner rule:

- if the same `(ticker, decision_ts)` appears in more than one realized fold-local `test` prediction set, the owning fold is the realized fold with the latest `test_start_decision_ts` that still contains that `decision_ts`
- only owner rows may enter the final aggregated strategy projection artifact

This is a hard invariant:

- exactly one projected row per `(ticker, decision_ts)` in the final strategy artifact
- no duplicates
- no tie-breaking at report time
- no lossy de-duplication after simulation input is built

## Required Row-Level Provenance

Every row in the final aggregated strategy projection artifact must preserve:

- `source_fold_id`
- `source_training_run_id`
- `source_prediction_artifact_id`

The later code slice must make those fields auditable on the final strategy-facing artifact, not only in a top-level fold manifest.

## Required Label-Boundary Rules

The `forward_return_20` label remains:

- `close(t+20 bars) / close(t) - 1`
- `close(t)` is the anchor row's close from the ordinary daily graph
- no separate month-end series
- no padding, nearest-bar fallback, or calendar-month substitution

Fold eligibility must obey these exact rules:

- a row may enter a fold's `train` split only if:
  - `decision_ts` is inside that fold's train decision window
  - `label_window_end_ts < train_end_decision_ts_exclusive`
- a row may enter a fold's `test` split only if:
  - `decision_ts` is inside that fold's test decision window
  - `label_window_end_ts < test_end_decision_ts_exclusive`

This is the law:

- training labels may not cross into that fold's test horizon
- test rows counted for fold-local evaluation or strategy ownership must have fully realizable labels inside that fold's test horizon

## Required State-Machine Transition

The later code slice must preserve this ML state machine:

Current bridge remains:

- `promotion_readiness_status = not_promotion_ready`

Current monthly-proxy candidate remains, before walk-forward:

- `promotion_readiness_status = blocked`
- blocker includes `evaluation_truth_blocked -> evaluation_family_latest_holdout_only`

After the later code slice:

- the monthly-proxy candidate may clear `evaluation_family_latest_holdout_only`
- it is still not `ready` unless all remaining promotion-hardening gates pass

These laws must be enforced:

- clearing evaluation truth is necessary
- clearing evaluation truth alone is not sufficient for `ready`
- `ready` requires explicit provenance, benchmark readiness, adjusted-parent truth, classification truth, exact semantic payload match, and all remaining hard gates cleared

## Required Benchmark Symmetry

The later code slice must preserve benchmark symmetry on the final aggregated strategy artifact:

- `SPY` uses the same month-end `decision_ts`
- `SPY` uses the same derived next-open `action_ts`
- `SPY` uses the same valuation convention as the strategy comparison surface
- benchmark actionability must be evaluated by the same shared ML benchmark-preflight helper already used by ML promotion hardening

The packet does not authorize benchmark comparison on a different anchor simply because raw `SPY` bars exist.

## Required Outputs

The later code slice should be expected to produce:

- a real walk-forward split-config path for ML evaluation
- one fold manifest for the ML evaluation battery
- one training run per realized fold
- one ordinary daily prediction artifact per realized fold
- one final aggregated month-end strategy projection artifact
- explicit row-level provenance on the final strategy artifact
- unchanged `proxy` truth on the `forward_return_20` candidate

## Required Future Tests

The later code slice must prove:

1. split config is real `rolling_walk_forward_36m_train_12m_test_1m`, not relabeled latest-holdout
2. training executes per realized fold, not only `fold_000`
3. each fold's ordinary daily prediction artifact is `test`-scoped and carries no strategy meaning by itself
4. the aggregated strategy projection artifact contains only owner rows under `latest_fold_wins`
5. the aggregated strategy projection artifact has exactly one row per `(ticker, decision_ts)`
6. every aggregated projection row carries `source_fold_id`, `source_training_run_id`, and `source_prediction_artifact_id`
7. train/test row eligibility obeys the `label_window_end_ts` boundary rules exactly
8. `SPY` remains on the same `decision_ts -> action_ts` anchor and valuation convention as the strategy
9. the current `forward_return_5` bridge remains `not_promotion_ready`
10. the `forward_return_20` candidate clears `evaluation_family_latest_holdout_only` only when this walk-forward family is actually implemented
11. the `forward_return_20` candidate is still not `ready` unless all remaining promotion gates pass
12. manifests and reports continue to carry the explicit `proxy` truth for the 20-bar candidate

## Inputs

Use these current repo truths as prerequisites:

- [task_backtesting_ml_strategies_on_same_harness.md](task_backtesting_ml_strategies_on_same_harness.md)
- [task_backtesting_ml_strategy_promotion_hardening.md](task_backtesting_ml_strategy_promotion_hardening.md)
- [task_backtesting_ml_strategy_monthly_target_alignment.md](task_backtesting_ml_strategy_monthly_target_alignment.md)
- [../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md](../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md)
- [../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md](../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md)
- [../../60_reviews/active/review_backtesting_ml_strategy_monthly_target_alignment.md](../../60_reviews/active/review_backtesting_ml_strategy_monthly_target_alignment.md)
- [../../10_architecture/research_adoption_matrix.md](../../10_architecture/research_adoption_matrix.md)
- [../../20_contracts/split_config.md](../../20_contracts/split_config.md)
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md)
- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)

## Review Pair

Use [../../60_reviews/active/review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md](../../60_reviews/active/review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md) as the live review pair for this packet.
