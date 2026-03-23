- status: active
- canonical_for: phase_05_training_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 05 Implementation Packet

## Objective

Implement the first bounded training slice so one compatible `dataset_build` can be turned into one truthful `training_run` and one durable `model_artifact`.

## Why This Task Exists

Phase 04 proved that reusable datasets can be built cleanly from features and labels.

This slice exists now because the next missing ML-first substrate is a reproducible training layer:

- prediction work needs explicit model artifacts, not ad hoc fitted state
- train-only logic must live in training, not leak backward into feature or dataset phases
- run metadata and model-artifact metadata must be separated before later scoring and evaluation work builds on them

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_05_training.md](../../30_build_phases/phase_05_training.md)
- accepted review: [../../60_reviews/accepted/review_phase_05_training.md](../../60_reviews/accepted/review_phase_05_training.md)
- related question packet, if any: none

## Task Class

- code-bearing

Allowed secondary work:

- narrow control-surface sync only where required to keep training implementation aligned with canonical contracts

## Scope

### In Scope

- one deterministic `training_spec`
- one bounded `training_run`
- one durable `model_artifact`
- deterministic feature and target resolution from one `dataset_build`
- metric persistence for the bounded slice
- exact retrieval by `training_run_id` and `model_artifact_id`
- manifest, typed-ID, lineage, and verification support required for the slice
- targeted fixtures and tests for the above

### Out Of Scope

- prediction generation
- simulation
- portfolio evaluation
- hyperparameter search frameworks beyond the bounded slice
- calibration
- broad experiment-management work

## Canonical Inputs

- [../../../current_phase.md](../../../current_phase.md)
- [../../30_build_phases/phase_05_training.md](../../30_build_phases/phase_05_training.md)
- [../../20_contracts/training_spec.md](../../20_contracts/training_spec.md)
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md)
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Contracts Touched

- [../../20_contracts/training_spec.md](../../20_contracts/training_spec.md): rely only
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md): rely only
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md): rely only
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md): rely only
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md): rely only

## Files Expected To Change

- `app/training/`
- `app/db/schema.sql`
- `app/market_data/lineage_registry.py`
- `tests/training/`

## Files Not Expected To Change

- `app/feature_store/`
- `app/label_store/`
- `app/dataset_builder/`
- `app/predictions/`
- `app/simulation/`

## Constraints

- retrieval must be typed-ID keyed only
- no overloaded `content_hash_or_id` helpers
- the first slice must keep model fitting dependency-conscious and self-contained
- train-only transform handling must remain explicit; the first slice may choose `none`
- runtime provenance must stay out of deterministic `training_spec` identity
- `training_run` and `model_artifact` must not collapse into one object

## Locked First-Slice Decisions

The first bounded training slice is locked as follows.

### First dataset parent

Use exactly one phase-04 `dataset_build` from the bounded dataset-builder lane.

The first training slice must consume:

- one `dataset_build`
- one fold only: `fold_000`
- fit split names: `train`
- report split names: `train`, `test`
- no validation split in the first slice
- no final refit

### First model family

Use:

- supervised objective family: `regression`
- model family: `ordinary_least_squares_linear_regression`
- implementation library: `rudedude_internal`
- estimator class: `ols_closed_form_v1`

Reason:

- it keeps the first slice dependency-conscious
- it proves training-run truth and artifact persistence without adding external ML-library coupling yet
- it is sufficient for deterministic metric and artifact wiring

### First training_spec shape

The first real `training_spec` must contain at minimum:

- `training_spec_version`
- `objective_family = regression`
- `model_family = ordinary_least_squares_linear_regression`
- `implementation_library = rudedude_internal`
- `estimator_class = ols_closed_form_v1`
- `core_estimator_parameters = {fit_intercept: true}`
- `target_column_selection_rule = explicit_single_column(y__forward_return_5)`
- `feature_column_selection_rule = explicit_ordered_list`
- `sample_weight_column = none`
- `group_id_column = none`
- `row_filter_rule = none`
- `null_handling_strategy = fail_on_nulls_in_required_columns`
- `fold_execution_mode = single_fold_holdout`
- `fit_split_names = [train]`
- `selection_split_names = []`
- `report_split_names = [train, test]`
- `test_metrics_produced = true`
- `train_transform_chain = none`
- `candidate_generation_policy = single_candidate_only`
- `hyperparameter_search_policy = none`
- `early_stopping_policy = none`
- `metric_list = [mae, mse]`
- `primary_selection_metric = none`
- `metric_direction = none_required_single_candidate`
- `tie_break_rule = none_required_single_candidate`
- `final_refit_policy = none`
- `random_seed_policy = none_required_deterministic_solver`
- `determinism_mode = strict`
- `required_model_artifact_format = json`

Exact feature selection allowlist:

- `f__close_lag_1`
- `f__close_lag_5`
- `f__return_1`
- `f__return_5`
- `f__rolling_mean_5`
- `f__rolling_std_5`

Exact target selection:

- `y__forward_return_5`

### First training_run and model_artifact boundary

Semantic parent set for `training_run`:

- `dataset_build_id`
- `training_spec_id`

Semantic parent set for `model_artifact`:

- `training_run_id`

The first slice must keep:

- `training_run` as the execution record
- `model_artifact` as the execution-derived emitted artifact

The following must not become part of deterministic `training_spec` identity:

- wall-clock timestamps
- filesystem paths
- local temp directories
- hardware profile
- code version
- environment reference

### First metric set

Persist exactly:

- `mae`
- `mse`

For exactly:

- `fold_000 / train`
- `fold_000 / test`

The first slice does not need:

- validation metrics
- ranking metrics
- probability metrics
- calibration metrics

### First artifact format

The first `model_artifact` must be durable and JSON-based.

It must include at minimum:

- `model_artifact_id`
- `training_run_id`
- `dataset_build_id`
- `training_spec_id`
- `fold_id = fold_000`
- `model_role = fold_model`
- `artifact_format = json`
- fitted intercept
- ordered coefficient list aligned to the resolved feature list
- `artifact_hash`
- `feature_column_list`
- `target_column_list`
- `fit_split_names`
- `created_at`

## Retrieval Surface Required In The First Slice

- `get_training_run(training_run_id)`
- `get_training_run_metrics(training_run_id, fold_id=None, split_name=None)`
- `get_model_artifact(model_artifact_id)`
- `list_model_artifacts_for_training_run(training_run_id)`
- `list_training_runs_for_dataset_build(dataset_build_id, limit=None)`
- `list_training_runs_for_training_spec(training_spec_id, limit=None)`

All retrieval must be typed-ID keyed only.

## Registry Surface Required In The First Slice

Registry entry classes:

- `training_spec`
- `training_run`
- `model_artifact`

Direct parent edges:

- `training_run --dataset_build_id--> dataset_build`
- `training_run --training_spec_id--> training_spec`
- `model_artifact --training_run_id--> training_run`

Materialization provenance:

- one materialization record for `model_artifact`

## Test Targets

At minimum, phase 05 must prove:

- deterministic `training_spec_id`
- one successful `training_run` from one known `dataset_build`
- truthful resolved feature and target columns
- train-only split usage is respected
- `test` rows are reported only, not fit on, selected on, tuned on, or refit on
- persisted `mae` and `mse` for `train` and `test`
- deterministic `model_artifact` structure and `artifact_hash`
- exact retrieval by `training_run_id` and `model_artifact_id`
- lineage parent-edge correctness
- verifier catches payload or lineage drift

## Exit Target For This Slice

This packet is complete only when the repo can show:

- one real deterministic `training_spec`
- one real `training_run`
- one durable `model_artifact`
- persisted metrics for the bounded fold/splits
- explicit lineage to one `dataset_build`
- targeted tests proving the above without widening into prediction or simulation
