- status: active
- canonical_for: phase_07_simulation_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 07 Implementation Packet

## Objective

Implement the first bounded simulation slice so one compatible `prediction_artifact` can be turned into one truthful `simulation_run` with durable decision, fill, portfolio, and summary outputs.

## Why This Task Exists

Phase 06 proved that reusable prediction artifacts can be built cleanly from one deterministic model artifact and one deterministic dataset.

This slice exists now because the next missing ML-first substrate is a reproducible simulation layer:

- evaluation must consume durable prediction artifacts, not model code
- decision timing, fills, positions, and metrics must become explicit and reviewable
- simulation outputs must preserve lineage to both predictions and replay market data

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_07_simulation.md](../../30_build_phases/phase_07_simulation.md)
- accepted review: [../../60_reviews/accepted/review_phase_07_simulation.md](../../60_reviews/accepted/review_phase_07_simulation.md)
- related question packet, if any: none

## Task Class

- code-bearing

Allowed secondary work:

- narrow control-surface sync only where required to keep simulation implementation aligned with canonical contracts

## Scope

### In Scope

- one deterministic `simulation_spec`
- one bounded `simulation_run`
- one bounded decision rule family
- one bounded fill model
- durable decision, fill, position, portfolio, and summary outputs
- exact retrieval by `simulation_run_id`
- manifest, typed-ID, lineage, and verification support required for the slice
- targeted fixtures and tests for the above

### Out Of Scope

- training
- prediction generation
- live execution
- broker integration
- broad analytics-platform work beyond the bounded slice

## Canonical Inputs

- [../../../current_phase.md](../../../current_phase.md)
- [../../30_build_phases/phase_07_simulation.md](../../30_build_phases/phase_07_simulation.md)
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Contracts Touched

- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md): rely only
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md): rely only
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md): rely only
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md): rely only
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md): rely only
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md): rely only

## Files Expected To Change

- `app/simulation/`
- `app/db/schema.sql`
- `app/market_data/lineage_registry.py`
- `tests/simulation/`

## Files Not Expected To Change

- `app/feature_store/`
- `app/label_store/`
- `app/dataset_builder/`
- `app/training/`
- `app/predictions/`

## Constraints

- retrieval must be typed-ID keyed only
- no live execution or broker semantics in this slice
- runtime provenance must stay out of deterministic `simulation_spec` identity
- simulation must consume durable `prediction_artifact` rows, not model code
- replay prices must come only from lineage-resolved `canonical_bar_set`

## Locked First-Slice Decisions

The first bounded simulation slice is locked as follows.

### First parents

Use exactly:

- one phase-06 `prediction_artifact`
- one deterministic `simulation_spec`

The first slice must resolve:

- one upstream `canonical_bar_set_id` from prediction lineage
- one fold only: `fold_000`
- one split only: `test`

### First simulation family

Use:

- fold-handling mode: `single_fold_only`
- capital reset policy: `single_run_start_only`
- decision rule family: `threshold_long_only`
- required prediction column: `pred__forward_return_5`
- threshold: `pred__forward_return_5 > 0`
- sizing policy: `all_in_single_position`
- order model: `market_next_bar_open`
- fill model: `full_fill_next_bar_open`
- fee model: `none`
- slippage model: `none`
- borrow model: `none`
- shorting policy: `disallowed`
- mark price policy: `close`
- missing_market_data_policy: `fail`
- forced_liquidation_policy: `none`
- end_of_run_close_policy: `close_on_last_available_bar`
- determinism mode: `strict`

### First simulation_spec shape

The first real `simulation_spec` must contain at minimum:

- `simulation_spec_version`
- `input_row_selector = {fold_ids: [fold_000], split_names: [test]}`
- `required_prediction_columns = [pred__forward_return_5]`
- `fold_handling_mode = single_fold_only`
- `capital_reset_policy = single_run_start_only`
- `decision_rule_family = threshold_long_only`
- `decision_rule_parameters = {prediction_column: pred__forward_return_5, threshold_gt: 0}`
- `action_timing_policy = next_bar_open`
- `same_bar_action_policy = disallowed`
- `latency_policy = one_bar_delay`
- `sizing_policy = {kind: all_in_single_position}`
- `risk_constraint_set = {max_positions: 1, shorting_allowed: false}`
- `order_model = market_next_bar_open`
- `fill_model = full_fill_next_bar_open`
- `fee_model = none`
- `slippage_model = none`
- `borrow_model = none`
- `mark_price_policy = close`
- `missing_market_data_policy = fail`
- `forced_liquidation_policy = none`
- `end_of_run_close_policy = close_on_last_available_bar`
- `metric_list = [ending_equity, total_return]`
- `determinism_mode = strict`

### First simulation_run boundary

Semantic parent set for `simulation_run`:

- `prediction_artifact_id`
- `simulation_spec_id`

The first slice must keep:

- `simulation_run` as the execution record
- decision, order, fill, trade, position, portfolio, and metric outputs as payload components of the run

## Resolved Boundary From Phase 06

The earlier phase-07 blocker has been resolved by a narrow phase-06 follow-on.

Active prediction artifacts now use:

- `deployability_policy = bar_close_available_at_as_of_ts`
- `prediction_available_ts = as_of_ts`

That means phase 07 may consume prediction artifacts directly without inventing actionability timestamps.

This does not authorize same-bar action.
It only makes prediction availability explicit.

## Retrieval Surface Required In The First Slice

- `get_simulation_run(simulation_run_id)`
- `get_simulation_summary_metrics(simulation_run_id)`
- `get_simulation_decision_rows(simulation_run_id, fold_id=None, split_name=None)`
- `get_simulation_fill_rows(simulation_run_id, fold_id=None, split_name=None)`
- `get_simulation_position_rows(simulation_run_id, limit=None)`
- `list_simulation_runs_for_prediction_artifact(prediction_artifact_id, limit=None)`
- `list_simulation_runs_for_simulation_spec(simulation_spec_id, limit=None)`

## Registry Surface Required In The First Slice

The first slice must register:

- one `simulation_spec`
- one `simulation_run`

Required direct parent edges:

- `simulation_run -> prediction_artifact_id`
- `simulation_run -> simulation_spec_id`

The run manifest must also persist:

- resolved `canonical_bar_set_id`

as denormalized lineage metadata, even though it is not a direct typed parent in V1.

## Required Test Surface

The first slice must include targeted tests for:

- input selector correctness
- decision rule correctness
- next-bar-open fill correctness
- end-of-run close behavior
- ending-equity and total-return correctness
- lineage correctness to prediction artifact and resolved canonical bars
- verifier behavior on corrupted payload or lineage

## Acceptance Boundary

This task is complete only when:

- one deterministic `simulation_spec` is real in code
- one truthful `simulation_run` is real in code
- durable simulation payloads and summary metrics are real in code
- retrieval works on known fixtures
- lineage to the source prediction artifact and resolved replay market data is explicit
- tests prove the bounded slice without widening into live execution
