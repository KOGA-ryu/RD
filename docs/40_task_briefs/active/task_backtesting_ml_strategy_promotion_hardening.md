- status: active
- canonical_for: backtesting_ml_strategy_promotion_hardening_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief: Backtesting - ML Strategy Promotion Hardening

## Objective

Implement promotion hardening on the existing `trained_model -> prediction_artifact -> simulation_run` ML strategy harness.

This is the bounded code-bearing ML hardening slice. It is not permission to widen into new ML strategy variants, new target horizons, or new model families.

## Scope

This ML hardening slice is bounded to:

- explicit ML promotion-readiness state and blocker semantics
- explicit benchmark-actionability truth on the same semantic surface as the strategy
- explicit ML promotion provenance and no silent semantic downgrades
- reuse of existing market-data promotion truth where applicable:
  - adjusted-parent verification
  - classification truth status
- explicit future ML promotion evaluation-family truth without overclaiming on the current bridge

## Non-Goals

This packet does not authorize:

- new label horizons or target redesign
- new model families beyond current deterministic OLS
- new ML strategy variants
- generic unification of ML and rule-strategy reports
- cost-engine realism work
- a second artifact family
- promotion-ready claims for the current `forward_return_5` monthly bridge

## Required Control Questions

This code slice must answer, explicitly:

1. how `promotion_readiness_status = not_promotion_ready | blocked | ready` is distinguished cleanly for ML strategies
2. how blocker taxonomy is made hierarchical so clearing evaluation truth does not silently clear research-validity truth
3. how benchmark truth is validated on the same month-end decision spine, next-open actionability surface, and valuation convention as the strategy
4. how old or generic trained-model artifacts are prevented from silently masquerading as ML promotion artifacts

## Current Bridge Truth That Must Stay Locked

The current ML bridge variant remains:

- `ml_strategy_variant = ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
- `prediction_source_family = trained_model`
- `score_semantics = regression_forward_return`
- `ml_score_usage_semantics = monthly_cross_sectional_ranking_only`
- `missing_prediction_policy = exclude_and_count`
- `temporal_evaluation_mode = latest_holdout_single_fold_only`
- `promotion_readiness_status = not_promotion_ready`
- `strategy_validity_truth = harness_compatibility_only_not_monthly_research_validated`

This ML hardening slice must not relax those truths for the current bridge.

It must state directly that:

- `forward_return_5` driving a monthly rebalance is acceptable as a bridge test and only as a bridge test
- the current bridge is not promotion-ready and has known blocker reasons

## Required State Machine

This code slice must define these exact ML promotion states:

- `not_promotion_ready`
  - intentional bridge or incomplete posture
  - promotion evaluation must not run
  - known blocker reasons may still be surfaced
- `blocked`
  - promotion candidate in principle, but explicit truth gates failed
  - blocker reasons must be enumerated
- `ready`
  - all required promotion truth gates passed
  - promotion-facing evaluation and reporting may proceed

For the current bridge, the packet must preserve:

- `promotion_readiness_status = not_promotion_ready`
- explicit known blocker reasons must still be surfaced alongside that state

## Required Blocker Taxonomy

This code slice must use hierarchical blocker families, not a flat string soup.

Required top-level blocker families:

- `research_validity_blocked`
- `evaluation_truth_blocked`
- `market_data_truth_blocked`
- `benchmark_actionability_blocked`
- `provenance_blocked`

Required current bridge blocker mapping:

- `research_validity_blocked`
  - `target_horizon_not_monthly_aligned`
  - `bridge_variant_not_monthly_research_validated`
- `evaluation_truth_blocked`
  - `evaluation_family_latest_holdout_only`

The packet must also lock this invariant:

- clearing `evaluation_truth_blocked` does not clear `research_validity_blocked`
- future walk-forward support may remove `evaluation_family_latest_holdout_only`, but it must not magically clear target/horizon misalignment or bridge-only research validity blockers

## Required Benchmark Truth

This code slice must treat benchmark truth as first-class ML promotion truth.

Promotion-facing benchmark semantics must require:

- same `decision_clock` as the strategy
- same month-end decision calendar spine
- same derived `action_ts` convention
- same first actionable anchor
- same valuation convention as the strategy comparison surface

Required benchmark blocker reasons must include:

- `benchmark_missing_decision_bar`
- `benchmark_missing_next_action_bar`
- `benchmark_anchor_mismatch`
- `benchmark_valuation_convention_mismatch`

This code slice must not treat raw `SPY` bar presence alone as sufficient benchmark truth.

## Required Outputs

This code slice should produce:

- explicit ML promotion-readiness and blocker surfaces
- exact benchmark-actionability blocker reporting on the same semantic surface as the strategy
- explicit ML promotion provenance fields with no silent legacy normalization
- promotion-facing reports that fail or block rather than quietly upgrade bridge truth

## Required Contract Truths

This code slice should formalize ML-side fields such as:

- `label_formula_family = forward_return_5_simple_return`
- `target_horizon_bars = 5`
- `target_alignment_truth = bridge_only_not_monthly_aligned`
- `evaluation_family = latest_holdout_single_fold_only | rolling_walk_forward_36m_train_12m_test_1m`
- `promotion_readiness_status = not_promotion_ready | blocked | ready`
- `promotion_blocker_families`
- `promotion_blockers`
- `benchmark_actionability_status = ready | blocked`
- `benchmark_actionability_reason`
- `decision_clock`
- `action_timing_policy`
- `valuation_convention`
- `walk_forward_fold_manifest`
- `provenance_resolution = explicit | unresolved`

This code slice must also lock this rule:

- ML promotion-facing surfaces require explicit provenance
- generic trained-model artifacts and legacy bridge artifacts must not be silently upgraded into ML promotion truth through normalization guesswork

## Inputs

Use these current repo truths as prerequisites:

- [task_backtesting_ml_strategies_on_same_harness.md](task_backtesting_ml_strategies_on_same_harness.md)
- [../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md](../../60_reviews/active/review_backtesting_ml_strategies_on_same_harness.md)
- [../completed/task_backtesting_rule_strategy_promotion_hardening.md](../completed/task_backtesting_rule_strategy_promotion_hardening.md)
- [../../60_reviews/accepted/review_backtesting_rule_strategy_promotion_hardening.md](../../60_reviews/accepted/review_backtesting_rule_strategy_promotion_hardening.md)
- [../../10_architecture/research_adoption_matrix.md](../../10_architecture/research_adoption_matrix.md)
- [../../10_architecture/quant_research_doctrine.md](../../10_architecture/quant_research_doctrine.md)
- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)

## Review Pair

Use [../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md](../../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md) as the live review pair for this packet.
