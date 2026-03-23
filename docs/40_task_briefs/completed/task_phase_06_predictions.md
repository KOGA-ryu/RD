- status: active
- canonical_for: phase_06_predictions_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 06 Implementation Packet

## Objective

Implement the first bounded prediction slice so one compatible `model_artifact` and one compatible `dataset_build` can be turned into one truthful `prediction_run` and one durable `prediction_artifact`.

## Why This Task Exists

Phase 05 proved that reusable training artifacts can be built cleanly from one deterministic dataset.

This slice exists now because the next missing ML-first substrate is a reproducible prediction layer:

- simulation work needs durable prediction artifacts, not ad hoc scorer calls
- scoring must remain separate from training, datasets, and simulation
- prediction rows and manifests must preserve explicit lineage to both the input model artifact and the scored dataset

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_06_predictions.md](../../30_build_phases/phase_06_predictions.md)
- accepted review: [../../60_reviews/accepted/review_phase_06_predictions.md](../../60_reviews/accepted/review_phase_06_predictions.md)
- related question packet, if any: none

## Task Class

- code-bearing

Allowed secondary work:

- narrow control-surface sync only where required to keep prediction implementation aligned with canonical contracts

## Scope

### In Scope

- one deterministic `prediction_spec`
- one bounded `prediction_run`
- one durable `prediction_artifact`
- deterministic row selection from one `dataset_build`
- deterministic scoring from one `model_artifact`
- exact retrieval by `prediction_run_id` and `prediction_artifact_id`
- manifest, typed-ID, lineage, and verification support required for the slice
- targeted fixtures and tests for the above

### Out Of Scope

- simulation
- portfolio logic
- trade or action generation
- live serving
- broad postprocessing or calibration frameworks

## Canonical Inputs

- [../../../current_phase.md](../../../current_phase.md)
- [../../30_build_phases/phase_06_predictions.md](../../30_build_phases/phase_06_predictions.md)
- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md)
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Contracts Touched

- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md): rely only
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md): rely only
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md): rely only
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md): rely only
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md): rely only
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md): rely only

## Files Expected To Change

- `app/predictions/`
- `app/db/schema.sql`
- `app/market_data/lineage_registry.py`
- `tests/predictions/`

## Files Not Expected To Change

- `app/feature_store/`
- `app/label_store/`
- `app/dataset_builder/`
- `app/training/`
- `app/simulation/`

## Constraints

- retrieval must be typed-ID keyed only
- no overloaded `content_hash_or_id` helpers
- no simulation or trade semantics in this slice
- runtime provenance must stay out of deterministic `prediction_spec` identity
- prediction generation must use only model-resolved feature columns
- label columns must never be used as inference inputs

## Locked First-Slice Decisions

The first bounded prediction slice is locked as follows.

### First parents

Use exactly:

- one phase-05 `model_artifact`
- one compatible phase-04 `dataset_build`

The first slice must score:

- one fold only: `fold_000`
- one split only: `test`

### First prediction family

Use:

- objective family: regression score output only
- output family list: `[regression_score]`
- one emitted prediction column: `pred__forward_return_5`

The first slice does not include:

- ranks
- thresholds
- classes
- probabilities
- uncertainty outputs

### First prediction_spec shape

The first real `prediction_spec` must contain at minimum:

- `prediction_spec_version`
- `input_artifact_type = dataset_build`
- `input_row_selector = {fold_ids: [fold_000], split_names: [test]}`
- `required_control_columns = [observation_id, fold_id, split_name, ticker, timeframe, as_of_ts]`
- `feature_resolution_policy = strict_model_feature_list`
- `feature_order_policy = exact_model_feature_order`
- `output_family_list = [regression_score]`
- `output_column_list = [pred__forward_return_5]`
- `output_definitions = explicit_single_score_from_model_output`
- `class_ordering_policy = none`
- `postprocessing_policy = none`
- `missing_input_policy = fail`
- `deployability_policy = bar_close_available_at_as_of_ts`
- `determinism_mode = strict`
- `column_naming_policy = explicit_flat_prediction_columns`

### First prediction_run and prediction_artifact boundary

Semantic parent set for `prediction_run`:

- `model_artifact_id`
- `dataset_build_id`
- `prediction_spec_id`

Semantic parent set for `prediction_artifact`:

- `prediction_run_id`

### First output and timing behavior

Each emitted row must preserve:

- `observation_id`
- `fold_id`
- `split_name`
- `ticker`
- `timeframe`
- `as_of_ts`

And must add:

- `prediction_artifact_id`
- `prediction_run_id`
- `model_artifact_id`
- `training_run_id`
- `dataset_build_id`
- `pred__forward_return_5`

For this first slice:

- `prediction_available_ts = as_of_ts`

### First artifact format

The first `prediction_artifact` must be durable and file-backed.

It must include at minimum:

- `prediction_artifact_id`
- `prediction_run_id`
- `model_artifact_id`
- `training_run_id`
- `dataset_build_id`
- `prediction_spec_id`
- `prediction_spec_version`
- `model_role`
- `input_membership_selector`
- `feature_column_list`
- `output_column_list`
- `class_ordering = none`
- `missing_input_policy = fail`
- `deployability_policy = bar_close_available_at_as_of_ts`
- `determinism_mode = strict`
- `row_count_total`
- `row_count_by_fold_and_split`
- `excluded_membership_count_total`
- `excluded_membership_count_by_reason`
- `content_hash`

## Retrieval Surface Required In The First Slice

- `get_prediction_run(prediction_run_id)`
- `get_prediction_artifact(prediction_artifact_id)`
- `get_prediction_row(prediction_artifact_id, observation_id, fold_id, split_name)`
- `get_prediction_rows(prediction_artifact_id, fold_id, split_name, start_ts=None, end_ts=None, limit=None)`
- `list_prediction_runs_for_model_artifact(model_artifact_id, limit=None)`
- `list_prediction_runs_for_prediction_spec(prediction_spec_id, limit=None)`

## Registry Surface Required In The First Slice

The first slice must register:

- one `prediction_spec`
- one `prediction_run`
- one `prediction_artifact`

Required direct parent edges:

- `prediction_run -> model_artifact_id`
- `prediction_run -> dataset_build_id`
- `prediction_run -> prediction_spec_id`
- `prediction_artifact -> prediction_run_id`

## Required Test Surface

The first slice must include targeted tests for:

- prediction row value correctness on fixed parents
- strict fold and split selection
- strict feature resolution against the parent model feature list
- failure if required feature columns are missing
- failure if label columns would be used as inference inputs
- deterministic artifact content hash on fixed parents
- exact retrieval by `prediction_run_id` and `prediction_artifact_id`
- exact row retrieval by `(observation_id, fold_id, split_name)`
- ordered range retrieval by `(fold_id, split_name, as_of_ts)`
- registry parent-edge correctness
- verifier behavior on corrupted artifact payload or lineage

## Acceptance Boundary

This task is complete only when:

- one deterministic `prediction_spec` is real in code
- one truthful `prediction_run` is real in code
- one durable `prediction_artifact` is real in code
- retrieval works on known fixtures
- lineage to the source model artifact and source dataset is explicit
- tests prove the bounded slice without widening into simulation or trade semantics
