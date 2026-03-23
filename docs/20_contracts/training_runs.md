- status: active
- canonical_for: training_runs_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Contract: Training Runs

## Purpose

The training layer executes versioned model-training workflows against a single `dataset_build`, fits train-only transforms and models within deterministic fold boundaries, records metrics and selection outcomes, and emits lineage-safe `model_artifact` outputs for downstream prediction generation.

## Non-Goals

The training layer does not:
- build features
- build labels
- assign dataset splits
- mutate the parent dataset build
- generate reusable prediction artifacts for simulation or serving
- execute simulation logic
- reinterpret dataset, split, or point-in-time semantics outside the declared contracts

Row-level predictions intended for downstream use belong to the prediction layer.

## Artifact Names

- `training_run`
- `model_artifact`

## Artifact Identity And Runtime Boundary

`training_run` is an execution-scoped run record, not a deterministic data artifact.

Equivalent reruns with the same:
- `dataset_build_id`
- `training_spec_id`
- code version
- environment
- seed policy

may reproduce the same metrics and emitted artifact fingerprints under the declared determinism mode, but they must still receive distinct `training_run_id` values.

`model_artifact` is an execution-derived artifact emitted by a `training_run`.

## Parent Artifacts And Definition Objects

A training run is derived from exactly:
- one `dataset_build`
- one `training_spec`

Optional runtime dependencies may include:
- one named software environment or image reference
- one hardware profile reference

These runtime references affect reproducibility metadata but do not replace the required dataset and training-spec parents.

If the dataset build is incompatible with the training spec, the run must fail.

## Training Spec Responsibilities

`training_spec` must declare:
- model family and implementation library
- target label column(s)
- permitted feature column selection rule
- optional use of `sample_weight`
- optional use of `group_id`
- null-handling strategy at train time
- train-only transform chain, if any
- hyperparameter search policy, if any
- early-stopping and model-selection policy, if any
- fold execution mode
- refit policy
- random-seed policy
- determinism mode
- evaluation metric set
- artifact serialization format

The training layer executes the spec. It does not reinterpret dataset lineage, split membership, or point-in-time semantics.

## Dataset Consumption Contract

The training layer consumes the parent `dataset_build` as two coordinated payload components:

1. primary row data keyed by `observation_id`
2. fold-membership data keyed by:
   - `observation_id`
   - `fold_id`
   - `split_name`

The training layer must derive per-fold training, validation, and test views by joining fold memberships to primary row data on `observation_id`.

It must not:
- recompute train/validation/test membership
- reshuffle rows across time unless an explicitly declared and seeded training policy allows it
- fit train-only transforms on validation or test memberships
- use label columns not declared by `training_spec`

Any row filtering applied inside training must be deterministic, declared by the training spec or runtime policy, and recorded in run metadata.

## Fold Execution And Membership Contract

A training run may execute one or more folds from the parent dataset build.

Within each executed fold:
- split membership comes solely from fold-membership data
- an observation may belong to at most one split
- `split_name` semantics come from the parent split config and are not redefined by training

Across folds:
- the same `observation_id` may appear multiple times through different fold memberships
- this is valid multi-fold participation
- this must not be treated as duplicate-row corruption

Supported execution modes may include:
- fit per fold only
- fit per fold plus final refit
- single-fold holdout fit

If the training spec declares final refit behavior, it must state:
- which split names are eligible for final fitting after model selection
- how the source fold is chosen
- whether refit uses `train` only or `train + validation`

`test` memberships must never be used for final refit.

V1 final refit must source memberships from exactly one selected fold. Cross-fold aggregate refit is out of scope unless explicitly added later.

## Train-Time Transform Contract

Transforms that require fitted statistics or learned mappings, including but not limited to:
- imputers
- scalers
- encoders
- learned feature selectors

belong to the training layer.

These transforms must be fit only on the fit memberships for the active fold, then applied to validation and test memberships for that fold without refitting.

Any fitted transform chain must be captured inside the emitted `model_artifact` or referenced by it as an inseparable dependency.

## Required Outputs

### Training Run Record

A `training_run` must materialize:
- run metadata
- fold-level metric summaries
- selection outcomes
- references to emitted model artifacts

### Model Artifacts

A training run emits one or more `model_artifact` records.

Each emitted model artifact must declare:
- `training_run_id`
- `fold_id`
- `model_role`

Permitted `model_role` values in V1 are:
- `fold_model`
- `final_refit`

For `final_refit`, `fold_id` identifies the source fold whose memberships defined the final refit fit set.

Internal trial objects from hyperparameter search are not first-class artifacts in V1 unless explicitly promoted by the training spec.

## Required Training Run Metadata

- `training_run_id`
- `dataset_build_id`
- `training_spec_id`
- `training_spec_version`
- `executed_fold_list`
- `target_column_list`
- `feature_column_list`
- `sample_weight_column` or `none`
- `group_column` or `none`
- `algorithm_family`
- `implementation_library`
- `implementation_version`
- `fold_execution_mode`
- `refit_policy`
- `random_seed_policy`
- `determinism_mode`
- `train_transform_chain`
- `selection_metric`
- `metric_list`
- `row_count_by_fold_and_split`
- `dropped_row_count_by_fold_and_reason`
- `model_artifact_ids`
- `content_hash`
- `code_version`
- `environment_reference`
- `hardware_profile` or `none`
- `run_started_at`
- `run_completed_at`

`row_count_by_fold_and_split` refers to fold-scoped training views derived from primary rows plus fold memberships.

`content_hash` for the `training_run` record must be computed from a deterministic canonical serialization of the run manifest and persisted outputs. Raw model bytes are excluded from this hash and tracked separately through `artifact_hash`.

## Required Model Artifact Metadata

- `model_artifact_id`
- `training_run_id`
- `dataset_build_id`
- `training_spec_id`
- `fold_id`
- `model_role`
- `target_column_list`
- `feature_column_list`
- `artifact_format`
- `artifact_path` or equivalent store reference
- `artifact_hash`
- `fitted_transform_chain`
- `selected_hyperparameters`
- `fit_split_names`
- `selection_metric_value` if applicable
- `created_at`

## Metric Contract

Metrics must be recorded by:
- `fold_id`
- `split_name`
- metric name

At minimum, metric storage must distinguish:
- training metrics
- validation metrics
- test metrics

Test metrics may be recorded only for rows assigned to `split_name = test` in the parent fold-membership data.

Metric definitions must be traceable to the training spec or evaluation implementation version.

## Ordering And Selection Rules

Within a training run, fold processing order must be deterministic.

If multiple candidate models or settings are evaluated, the selection rule must be deterministic and recorded in metadata, including:
- primary metric
- tie-break rule
- whether higher or lower is better

If early stopping is used, the monitored metric and stopping rule must be recorded.

If row order or shuffle policy can affect training outcomes, that policy must be declared by the training spec and governed by the recorded seed policy.

## Reproducibility Contract

The training spec must declare `determinism_mode` as one of:
- `strict`
- `best_effort`

If `determinism_mode = strict`, reruns with the same dataset build, training spec, code version, environment, and seed policy must reproduce the same selected artifacts and metric outputs, subject to exact serialization stability.

If `determinism_mode = best_effort`, the run must still preserve full lineage, configuration, and metric metadata, but exact bitwise artifact equality is not required.

Distinct reruns remain distinct `training_run` records even when outputs match.

## Invariants

- one training run points to exactly one `dataset_build`
- one training run points to exactly one `training_spec`
- all emitted model artifacts point to exactly one `training_run`
- split membership comes from the parent dataset build and is not recomputed
- fold membership is consumed through `observation_id`, `fold_id`, and `split_name`
- train-only transforms are fit only on fit memberships for the active fold
- `test` memberships are never used to fit transforms, select hyperparameters, or refit models
- feature and target column selection is recorded explicitly
- valid multi-fold reuse of the same `observation_id` does not imply row corruption
- model artifacts are sufficient to reproduce downstream inference for the declared feature schema
- run metadata and artifact references are lineage-complete and queryable without loading model binaries

## Failure Conditions

The run must fail, not silently coerce, when:
- required feature or target columns are missing from primary row data
- requested `sample_weight` or `group_id` columns are missing
- fold-membership data is missing or invalid
- the same observation belongs to more than one split within an executed fold
- the training spec requires train-only transforms but fit/application boundaries cannot be enforced
- `test` memberships would be used for hyperparameter selection or refit
- required metrics cannot be computed deterministically according to the declared spec
- model artifacts cannot be serialized or hashed
- the run manifest cannot be generated deterministically

## Retrieval Expectations

- retrieval is keyed by `training_run_id`
- model artifacts are retrievable by `training_run_id`, `fold_id`, and `model_role`
- metrics are retrievable without loading serialized model binaries
- dataset and training-spec lineage is retrievable directly from metadata
- primary model artifacts for a run can be enumerated without scanning internal candidate trials

## Test Targets

- strict lineage from `training_run` to `dataset_build`
- strict lineage from `model_artifact` to `training_run`
- correct consumption of primary-row and fold-membership payloads
- train-only transform fitting boundaries
- no hyperparameter selection leakage from `test`
- deterministic fold execution and metric persistence
- correct handling of `sample_weight` and `group_id`
- correct emission of per-fold and final-refit artifacts
- deterministic content-hash stability on fixed fixtures
- failure on missing columns or invalid fold membership data

## Open Dependencies

This contract depends on final definitions from:
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/training_spec.md`
- `docs/20_contracts/prediction_artifacts.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
