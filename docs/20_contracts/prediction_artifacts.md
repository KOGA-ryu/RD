- status: active
- canonical_for: prediction_artifacts_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Contract: Prediction Artifacts

## Purpose

The prediction layer executes trained model artifacts against explicit scoring inputs, applies only the fitted inference stack captured by the model artifact, and materializes row-level prediction artifacts separate from any simulation, execution, or portfolio logic.

## Non-Goals

The prediction layer does not:
- build features
- build labels
- build datasets
- assign dataset splits
- refit transforms, calibrators, or models
- run simulation, fill logic, slippage logic, or portfolio accounting
- infer trade rules from prediction outputs
- reinterpret fold membership or dataset lineage outside the declared contracts

## Artifact Names

- `prediction_run`
- `prediction_artifact`

## Artifact Identity And Runtime Boundary

`prediction_run` is an execution-scoped run record.

`prediction_artifact` is an execution-derived artifact emitted by a `prediction_run`.

In V1, one `prediction_run` emits exactly one logical `prediction_artifact`.

Equivalent reruns with the same:
- `model_artifact`
- `dataset_build`
- `prediction_spec`
- selected scoring memberships
- emitted prediction rows

may reproduce the same row payload and `content_hash`, but are not required to reuse the same `prediction_artifact_id`, because the parent `prediction_run_id` may differ.

Runtime audit metadata must not influence `content_hash`.

## Parent Artifacts

A prediction run is derived from exactly:
- one `model_artifact`
- one `dataset_build`
- one `prediction_spec`

V1 scoring input is `dataset_build`.

A future extension may add unlabeled scoring inputs, but only through an explicit compatible contract. The prediction layer must not silently reinterpret other artifacts as scoring inputs.

If the parent model artifact and input dataset are incompatible, the run must fail.

## Prediction Spec Responsibilities

`prediction_spec` must declare:
- the input membership selector
- the required feature column selection rule
- output column names and types
- output family, such as:
  - regression score
  - class probability
  - class label
  - ranking score
  - other deterministic post-model output
- class ordering, if probability or class outputs are emitted
- missing-input policy
- optional postprocessing policy, using only components already fitted and stored with the model artifact
- any model-role or fold-scope constraints
- temporal deployability policy, if historical deployable scoring is required
- determinism mode
- artifact serialization or storage expectations

The prediction layer executes the spec. It does not reinterpret dataset lineage, fold membership, or simulation rules.

## Input Consumption Contract

The prediction layer consumes the parent `dataset_build` exactly as materialized.

It must read:
- primary row data from the dataset build
- fold-membership data from the dataset build

The input membership selector operates over fold-membership data.

Scoring inputs are constructed by joining selected fold memberships to primary row data on `observation_id`.

Input lineage inherited from the dataset build must include:
- `observation_id`
- `fold_id`
- `split_name`
- `ticker`
- `timeframe`
- `as_of_ts`

Prediction generation must use only the feature columns permitted by the parent `model_artifact` and `training_run` lineage.

Label columns may exist in the dataset primary row data, but they must never be used as inference inputs.

Train-time transforms, calibrators, encoders, or other fitted components may be applied only if they were already fit upstream and are captured by or inseparably referenced from the parent `model_artifact`.

Prediction generation must never refit any transform, calibrator, or model component.

## Compatibility Contract

Prediction generation requires all of the following to be true:
- the input dataset exposes the required feature columns in primary row data
- the input dataset exposes the required fold-membership fields
- selected fold memberships are valid under the declared input membership selector
- feature types and ordering satisfy the parent model expectations, or a deterministic adapter rule declared by `prediction_spec`
- the input dataset uses ticker, timeframe, and observation semantics compatible with the parent model lineage
- any fitted transform chain referenced by the model artifact is present and loadable
- any declared model-role or fold-scope constraint is satisfied
- the output schema can be generated deterministically

If compatibility cannot be proven deterministically, the run must fail.

## Row Grain And Emitted Row Identity

The scored input grain is one selected fold membership joined to one primary dataset row.

Within one `prediction_artifact`, at most one emitted prediction row may exist for each scored membership key:

`(observation_id, fold_id, split_name)`

One selected fold membership yields either:
- exactly one emitted prediction row, or
- no emitted prediction row, if excluded by the declared input membership selector or missing-input policy

Excluded scoring memberships must be counted in metadata with explicit reasons.

The prediction artifact must preserve both:
- primary observation lineage
- scoring membership lineage

This is required so downstream audit, evaluation, and simulation can distinguish:
- the underlying observation
- the fold/split context in which it was scored

## Required Output Columns

### Control Columns

- `prediction_artifact_id`
- `prediction_run_id`
- `model_artifact_id`
- `training_run_id`
- `dataset_build_id`
- `observation_id`
- `fold_id`
- `split_name`
- `ticker`
- `timeframe`
- `as_of_ts`
- `prediction_available_ts`

### Prediction Columns

Prediction columns must be materialized as flat columns declared by the prediction spec.

Recommended namespaces are:
- `pred__*`
- `proba__*`
- `class__*`
- `rank__*`
- `uncertainty__*`

The primary row store must not use an opaque nested `prediction_values` blob.

### Optional Columns

Optional approved columns may include:
- `meta__*` fields declared by the prediction spec
- audit columns required for deterministic reconstruction

## Temporal Deployability Contract

Historical deployability is not implied by default.

`prediction_available_ts` is the earliest timestamp at which the emitted prediction may be acted upon under the declared deployability policy.

If `prediction_spec` declares a deployability policy, that policy must be enforced deterministically and `prediction_available_ts` must be materialized as a non-null value.

If deployability policy is declared and cannot be enforced from parent metadata or explicit spec inputs, the run must fail.

If no deployability policy is declared, `prediction_available_ts` may be null and the artifact must not be interpreted as historically deployable by default.

For the first bounded prediction slice, the active deployability policy is:

- `bar_close_available_at_as_of_ts`

Under that policy:

- `prediction_available_ts` must be non-null
- `prediction_available_ts = as_of_ts`

This is a bounded historical-availability rule, not a trade or fill rule.

## Ordering And Materialization

Within each `(fold_id, split_name)` partition, rows must be ordered deterministically by:
1. `as_of_ts`
2. `ticker`
3. `observation_id`

The prediction layer must materialize:
- prediction row data
- a semantic manifest describing parents, selector, counts, exclusions, and hashes

## Required Semantic Manifest Fields

The execution-derived semantic manifest for `prediction_artifact` must include:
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
- `class_ordering` or `none`
- `missing_input_policy`
- `deployability_policy`
- `determinism_mode`
- `row_count_total`
- `row_count_by_fold_and_split`
- `excluded_membership_count_total`
- `excluded_membership_count_by_reason`
- `content_hash`

`content_hash` must be computed from a deterministic canonical serialization of emitted rows plus deterministic manifest inputs.

## Rule-Strategy Provenance Extension

For current `rule_strategy` prediction artifacts, the manifest must carry explicit research-backed semantics for newly written artifacts:

- `momentum_formula_family`
- `gate_formula_family`

Current frozen values are:

- `momentum_formula_family = 12_1_skip_1m`
- `gate_formula_family = none | spy_close_gt_sma10_month_sma`

Legacy readability rules are narrower than normal convenience defaults:

- known current variants may be normalized at read/report time only when the full prediction-side research field set is absent
- partial presence is unresolved
- unknown variants must not be guessed into validity

Read/report surfaces should expose:

- `provenance_resolution = explicit | normalized_legacy | unresolved`

Legacy normalization must not be treated as if those fields had originally been stored for content-hash purposes.

## Optional Runtime Audit Metadata

If stored, the following are runtime audit fields and are non-canonical:
- `code_version`
- `environment_reference`
- `run_started_at`
- `run_completed_at`
- materialization paths or storage references

These fields support traceability but must not change `content_hash`.

## Invariants

- each emitted prediction row points to exactly one `model_artifact`
- each emitted prediction row points to exactly one `dataset_build`
- within one `prediction_artifact`, no scored membership key appears more than once
- prediction generation does not refit transforms, calibrators, or models
- label columns are not used as inference inputs
- fold and split metadata are inherited from dataset fold memberships, not recomputed
- output rows remain directly joinable to dataset primary row data on `observation_id`
- output rows remain directly joinable to dataset fold-membership data on `(observation_id, fold_id, split_name)`
- prediction artifacts contain no fill, execution, slippage, or portfolio assumptions
- row ordering is deterministic
- if non-null, `prediction_available_ts >= as_of_ts`
- the same parents, selected memberships, spec, and code version reproduce the same rows and `content_hash` under the declared determinism mode, even though the execution-derived artifact ID may differ across reruns

## Failure Conditions

The run must fail, not silently coerce, when:
- required feature columns are missing
- required fold-membership fields are missing
- selected memberships violate declared model-role or fold-scope constraints
- input feature types or ordering are incompatible with the model artifact expectations
- required input control columns are missing
- the model artifact or its fitted transform chain cannot be loaded
- missing-input policy cannot be satisfied deterministically
- deployability policy is declared but cannot be enforced or materialized
- class ordering or output schema is ambiguous
- the semantic manifest cannot be generated deterministically

## Retrieval Expectations

- retrieval is keyed by `prediction_artifact_id`
- row retrieval is supported by `(observation_id, fold_id, split_name)`
- range retrieval is supported by `(fold_id, split_name, as_of_ts)`
- prediction rows are retrievable without loading model binaries
- prediction rows are directly joinable back to dataset primary row data on `observation_id`
- prediction rows are directly joinable back to dataset fold-membership data on `(observation_id, fold_id, split_name)`
- prediction rows are directly consumable by downstream evaluation or simulation without unpacking nested blobs

## Test Targets

- lineage to `model_artifact`, `training_run`, and `dataset_build`
- input membership selector correctness against dataset fold-membership data
- failure on missing or incompatible feature schema
- failure on missing fold-membership fields
- fold-scope compatibility enforcement for fold-scoped models
- fitted transform application without refit
- missing-input exclusion accounting
- deployability enforcement and `prediction_available_ts` materialization when configured
- deterministic ordering and content-hash stability
- absence of simulation assumptions in artifact schema
- direct join correctness back to dataset primary rows and fold memberships

## Open Dependencies

This contract depends on final definitions from:
- `docs/20_contracts/training_runs.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/prediction_spec.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
