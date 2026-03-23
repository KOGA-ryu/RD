- status: active
- canonical_for: training_spec_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Contract: Training Spec

## Purpose

The training spec is the deterministic definition object that governs how a `training_run` consumes a `dataset_build`, fits train-only transforms and models, evaluates candidates across declared folds and splits, selects outputs, and emits `model_artifact` records.

It is the reusable semantic description of a training workflow, not a record of one execution attempt.

## Non-Goals

The training spec does not:
- assign dataset splits
- define feature or label generation
- mutate dataset row semantics
- capture wall-clock runtime details
- choose hardware at runtime
- store local filesystem paths
- generate prediction artifacts
- define simulation or portfolio logic

Runtime-specific facts belong to `training_run`, not `training_spec`.

## Artifact Name

`training_spec`

## Role In The Artifact Graph

The governing lineage pattern is:

```text
(dataset_build + training_spec) -> training_run -> model_artifact
```

A single `training_spec` may be reused across many compatible dataset builds.

## Parent Artifacts

V1 requires no typed parent artifacts for `training_spec`.

Its semantic payload is self-contained.

If future versions introduce first-class reusable transform or calibration definitions, those objects must become explicit typed parents rather than hidden embedded references.

## Required Semantic Payload

A `training_spec` must declare all of the following semantically, not by implication.

### Model block

- supervised objective family, such as:
  - regression
  - classification
  - ranking
  - other explicitly defined supervised objective
- model family
- implementation library name
- estimator or trainer class name
- core estimator parameters

### Input-selection block

- target column selection rule
- feature column selection rule
- optional `sample_weight` column rule
- optional `group_id` column rule
- optional deterministic row-filter rule
- null-handling strategy

### Fold-and-split usage block

- fold execution mode
- fit split names
- selection split names
- report split names
- whether test metrics are produced

### Train-time transform block

- ordered transform chain
- parameters for each transform
- fit/apply boundary expectations
- whether learned feature selection is used
- whether calibration is fit during training

### Search-and-selection block

- candidate-generation policy
- hyperparameter search policy, if any
- early-stopping policy, if any
- metric set
- primary selection metric
- tie-break rule
- whether higher or lower metric values are better

### Refit block

- whether final refit is performed
- which split names are eligible for final refit
- whether the final refit uses selected hyperparameters only

### Reproducibility block

- random-seed policy
- determinism mode

### Output block

- required model artifact format
- required emitted model roles implied by the fold/refit policy
- any mandatory artifact-side metadata expectations not already covered by the run contract

## Dataset Consumption Contract

The training spec governs consumption of one `dataset_build` exactly as materialized.

It must not:
- redefine split windows
- reshuffle time arbitrarily
- reinterpret `observation_id`
- infer hidden control columns
- use label columns not declared by the target selection rule

All feature, target, weight, group, and optional row-filter rules must resolve deterministically against the parent dataset schema before fitting begins.

If deterministic resolution cannot be achieved, the run must fail.

## Feature Selection Contract

The feature selection rule must resolve deterministically to an ordered explicit feature column list before model fitting begins.

Permitted rule families in V1 are:
- explicit ordered list
- deterministic prefix match, such as all `f__*`
- deterministic prefix match with explicit ordered exclusions

The resolved feature list must be stable for the same dataset schema and training spec.

The training spec must not rely on ambiguous notions such as “all useful columns” or “all numeric fields except metadata” unless those rules are formalized deterministically.

## Target Selection Contract

The target selection rule must resolve deterministically to an explicit ordered target list before fitting begins.

V1 target selection should normally be:
- one explicit target column, or
- an explicit ordered multi-target list

If the target rule resolves to zero or multiple unintended columns, the run must fail.

## Weight And Group Contract

If the training spec declares:
- `sample_weight`, or
- `group_id`

those columns must be resolved explicitly from the dataset schema before fitting begins.

Their use must be compatible with the selected model family and evaluation logic.

If the declared columns are unavailable or incompatible, the run must fail.

## Row-Filter Contract

The training spec may declare an optional deterministic row-filter rule.

That rule may only use information already present in the dataset build and must not:
- change split membership
- use future information not already encoded in the row
- depend on runtime-only state

If a row-filter rule is used, dropped-row counts by fold, split, and reason must be surfaced in `training_run` metadata.

## Null-Handling Contract

The training spec must declare how nulls are handled at train time.

Permitted V1 families may include:
- fail on nulls in required columns
- drop rows with nulls in required columns
- fit and apply declared train-time imputation
- allow nulls only for model families that natively support them

Null handling must be explicit.

The training layer must not silently choose a null strategy that is absent from the spec.

## Fold And Split Usage Contract

The training spec must declare how dataset folds and split names are used.

### Fold execution mode

Permitted V1 modes are:
- `per_fold_only`
- `per_fold_plus_final_refit`
- `single_fold_holdout`

### Fit split names

The spec must declare which split names are allowed for model fitting.

Typical examples:
- `train`
- `train + validation` for final refit only

### Selection split names

The spec must declare which split names are used for model selection or early stopping.

### Report split names

The spec must declare which split names receive reported metrics.

### Test-row restriction

`test` rows must never be used to:
- fit train-time transforms
- fit model parameters
- choose hyperparameters
- choose early-stopping points
- perform final refit

The training spec must not authorize any configuration that violates this boundary.

## Train-Time Transform Contract

The training spec may declare an ordered transform chain to be fit inside the training layer.

These transforms may include, for example:
- imputers
- scalers
- encoders
- learned feature selectors
- calibrators fit as part of the supervised workflow

Every transform in the chain must declare:
- its position in order
- parameters
- whether it is learned/fitted or purely deterministic
- which data partitions it may be fit on

Any transform that requires fitted state must be fit only on the fitting rows of the active fold.

The transform chain must be captured in or inseparably referenced by the emitted `model_artifact`.

## Hyperparameter Search Contract

If the training spec declares search behavior, it must define:
- candidate-generation method
- search-space representation
- maximum candidate count or stopping condition
- evaluation metric(s)
- fold/split data used for candidate comparison
- tie-break behavior

Search policy must be deterministic under the declared determinism mode, given fixed parents and seed policy.

If search is not used, the spec must make that explicit.

## Early-Stopping Contract

If early stopping is used, the spec must define:
- monitored metric
- monitored split name
- patience or equivalent stopping rule
- whether the best checkpoint or final checkpoint is retained

Early stopping must never monitor `test` rows.

## Model-Selection Contract

The training spec must define how winning candidates are selected.

At minimum, the selection policy must include:
- primary metric
- split name used for the metric
- whether higher or lower is better
- deterministic tie-break rule

If multiple outputs are emitted, such as fold models plus a final refit model, the spec must make that output policy explicit.

## Refit Contract

If the training spec declares final refit behavior, it must define:
- whether final refit occurs
- which split names are eligible for final fitting
- whether selected hyperparameters are reused without further search
- which final model role is emitted

`test` rows must never be eligible for final refit.

## Random-Seed Policy

The training spec must declare a deterministic seed policy.

Permitted V1 families may include:
- one fixed seed for all folds
- one base seed plus deterministic fold derivation
- no fixed seed, allowed only when `determinism_mode = best_effort`

The policy must be explicit enough that `training_run` can record the resolved seed behavior unambiguously.

## Determinism Mode

The training spec must declare one of:
- `strict`
- `best_effort`

### Strict mode

Used when the workflow is intended to reproduce the same selected artifacts and metric outputs under the same:
- dataset build
- training spec
- code version
- runtime environment
- seed policy

### Best-effort mode

Used when exact artifact equality is not guaranteed, but full lineage, configuration, and metric recording remain mandatory.

The determinism mode must match the behavior of the chosen model family, search strategy, and runtime stack.

## Output And Serialization Contract

The training spec must declare:
- artifact serialization family
- whether fold models are emitted
- whether a final refit model is emitted
- any required post-fit metadata that must accompany the model artifact

The spec must not rely on local absolute paths or machine-specific storage locations as part of the semantic payload.

## Invariants

- `training_spec` is a deterministic definition object
- the same semantic payload yields the same `training_spec_id`
- split usage is read from the dataset build, not recomputed by the spec
- `test` rows are never authorized for fitting, hyperparameter selection, or final refit
- all feature and target selection rules resolve deterministically before fitting begins
- all learned transform behavior is explicit
- random-seed policy and determinism mode are explicit
- output expectations are explicit enough to govern `training_run` and `model_artifact` emission

## Failure Conditions

A `training_spec` must be rejected as invalid, or a run using it must fail, when:
- target selection is ambiguous
- feature selection is ambiguous
- required weight or group columns cannot be resolved deterministically
- split usage authorizes test leakage
- transform behavior is underspecified
- search behavior is underspecified while enabled
- selection metric or tie-break policy is missing
- refit policy is ambiguous
- random-seed policy is incompatible with the declared determinism mode
- the semantic payload cannot be serialized deterministically for ID derivation

## Retrieval Expectations

- retrieval is keyed by `training_spec_id`
- the full semantic payload is inspectable without loading model binaries
- feature, target, transform, search, selection, refit, and determinism blocks are queryable independently
- a consumer can determine whether a dataset build is structurally compatible with the spec before launching a `training_run`

## Test Targets

- deterministic `training_spec_id` stability on unchanged semantic payloads
- ID change when semantic model, transform, selection, or refit rules change
- rejection of specs that authorize test leakage
- rejection of ambiguous feature or target rules
- validation of deterministic seed-policy forms
- validation of fold-execution-mode constraints
- validation of incompatible null-handling and model-family combinations where enforced
- portability under storage-path changes

## Open Dependencies

This contract depends on final definitions from:
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/training_runs.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
