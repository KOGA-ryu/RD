- status: active
- canonical_for: module_responsibilities
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-01
- owner: shared

# Module Responsibilities

## Purpose

This file maps architecture responsibilities to repo modules.

It is the bridge between:
- `endgame.md`
- `docs/10_architecture/system_overview.md`
- `docs/10_architecture/artifact_lineage.md`
- `docs/10_architecture/data_flow.md`
- `docs/20_contracts/*`
- the eventual code layout under `app/`

If a boundary dispute appears during implementation, this file decides which module owns the job.

## Ownership Rule

Each stage module owns one stage-sized responsibility that can be stated clearly.

A module may depend on shared infrastructure, but it must not silently take over another stage’s semantics.

The module that produces or governs a first-class semantic object owns that object’s implementation semantics unless this file explicitly says otherwise.

That includes:
- deterministic definition/config objects
- deterministic data artifacts
- execution-scoped run records
- execution-derived artifacts emitted by that stage
- durable payload components owned by those artifacts or runs

`app/db` and `app/lineage` support the stage modules, but they do not become the hidden owners of business meaning.

## Dependency Direction

### Semantic stage flow

The intended semantic flow is:

```text
market_data
-> feature_store
-> dataset_builder
-> training
-> predictions
-> simulation
```

With one parallel semantic branch:

```text
market_data
-> label_store
-> dataset_builder
```

### Execution-materialization side lanes

Some stages also emit execution records and execution-derived artifacts:

```text
market_data:   import_run => canonical_bar_set, rejected_raw_row_log
training:      training_run => model_artifact
predictions:   prediction_run => prediction_artifact
simulation:    simulation_run => durable simulation payload components
```

### Cross-cutting support modules

All stage modules may depend on:
- `app/db`
- `app/lineage`
- `app/artifact_paths`

Downstream modules may consume upstream artifacts.

Upstream modules must not import downstream business logic.

## Cross-Cutting Support Modules

### `app/db`

Owns:
- physical persistence helpers
- schema definitions and migrations
- low-level read/write helpers
- table, file, and partition access helpers
- range-read support primitives
- storage-path and object-reference helpers

Does not own:
- typed ID semantics
- semantic manifest meaning
- semantic parent-link meaning
- feature, label, dataset, training, prediction, or simulation rules

`app/db` owns storage mechanics, not project meaning.

### `app/lineage`

Owns:
- typed ID creation and validation
- semantic manifest schemas and helpers
- execution/materialization provenance manifest helpers
- direct parent-link validation
- redundant-link consistency checks where contracts require them
- lineage registry operations
- artifact and run lookup by typed ID
- graph traversal and reverse-link queries where supported

Does not own:
- payload storage mechanics beyond manifest references
- market-data normalization logic
- feature or label math
- dataset selection or split semantics
- training, inference, or simulation behavior

`app/lineage` owns identity, manifest registration, and parent-link truth.

### `app/artifact_paths`

Owns:
- shared artifact-root and artifact-glob path construction from a configured db path
- storage-root naming conventions used by stage artifact modules

Does not own:
- semantic manifest meaning
- artifact payload schemas
- stage-specific subdirectory semantics

`app/artifact_paths` exists to keep storage-root construction consistent across stage modules.

### `app/cli`

Owns:
- argument parsing
- command dispatch
- top-level operator-facing entry points

Does not own:
- business semantics for ingest, backtesting, training, prediction, or simulation
- artifact payload construction
- lineage registration

`app/cli` is orchestration glue. It should remain thin and delegate to canonical stage or support modules.

## Stage Modules

### `app/market_data`

Owns:
- `raw_market_data_batch` intake and raw-batch provenance capture
- `canonical_bar_spec` execution
- source parsing adapters
- normalization into canonical candidate bars
- validation and rejection classification
- duplicate and conflict handling
- `import_run` execution records
- `rejected_raw_row_log` emission
- `canonical_bar_set` materialization
- canonical-bar retrieval APIs

Does not own:
- feature generation
- label generation
- dataset row assembly
- training-time transforms
- model fitting or inference
- simulation logic

This module is the only approved upstream producer of canonical market-data artifacts.

It owns both the semantic market-data object boundary and the ingest execution lane, but it must keep those two concepts distinct:
- `canonical_bar_set` is the reusable semantic data artifact
- `import_run` is the concrete attempt that may materialize it and emit rejection audit output

`app/market_data/tick_staging.py` belongs here as input adaptation logic for tick-flatfile staging. It is application code, not script-owned code.

Operational staging rule:
- staged outputs must be lane-scoped and immutable by semantics and date
- semantic corrections must use a fresh DB lane or an explicit replace workflow, never a naive additive re-import into the old lane
- staged date directories must carry a manifest contract and completion marker so queue runners can distinguish complete outputs from partial debris
- session-filter scope for `market_hours_only` is defined in `docs/20_contracts/market_session_filter.md`; downstream code must treat that file as the authoritative statement of what the current staging filter does and does not cover

### `app/feature_store`

Owns:
- `feature_spec`
- feature computation from canonical bars
- rolling/windowed feature logic
- warmup and null behavior
- feature-window audit fields
- `feature_set` materialization
- `feature_set` retrieval

Does not own:
- label generation
- dataset split assignment
- train-only fitted transforms such as scalers or imputers
- model training
- prediction generation
- simulation logic

This module produces reusable point-in-time-safe feature artifacts.

### `app/label_store`

Owns:
- `label_spec`
- forward-window label computation from canonical bars
- anchor-plus-future resolution rules declared by label specs
- barrier, threshold, or event-resolution logic declared by label specs
- incomplete-horizon exclusion handling
- label-window audit fields
- `label_set` materialization
- `label_set` retrieval

Does not own:
- feature generation
- dataset split assignment
- train-only sample-weight logic unless explicitly defined as a label-artifact extension
- model training
- prediction generation
- simulation logic

This module produces reusable point-in-time-safe label artifacts.

### `app/dataset_builder`

Owns:
- `dataset_spec`
- `split_config`
- compatibility checks between feature and label artifacts
- observation-key alignment
- row eligibility filtering
- null-policy enforcement at dataset-build time
- primary-row materialization
- fold-membership materialization
- deterministic fold and split assignment
- walk-forward, holdout, purge, and embargo application
- `observation_id` assignment
- dataset manifests and exclusion accounting

Does not own:
- feature computation
- label computation
- train-only transform fitting
- model selection
- scoring logic
- simulation logic

This module is where supervised-learning dataset semantics become explicit first-class artifacts.

It owns the separation between:
- primary dataset rows, which are retained once per observation
- fold memberships, which may reference the same observation across multiple folds without duplicating the full row payload

### `app/training`

Owns:
- `training_spec`
- selection of eligible dataset memberships for training execution
- fold execution loops over dataset primary rows plus fold memberships
- train-only transform fitting and application boundaries
- hyperparameter search or selection workflows
- train/validation/test metric computation
- `training_run` execution records
- `model_artifact` emission

Does not own:
- dataset split recomputation
- feature or label recomputation
- durable prediction artifact generation
- simulation logic

This module owns model fitting and selection, not downstream scoring or replay.

It must consume the dataset-builder output as given:
- primary row data
- fold-membership data

It must not collapse those surfaces back into an ad hoc split system.

### `app/predictions`

Owns:
- `prediction_spec`
- `model_artifact` loading
- schema-compatible scoring against declared dataset inputs
- membership-aware scoring selection using dataset memberships or equivalent prediction-run input selection
- deterministic inference-time postprocessing using only already fitted components
- `prediction_available_ts` calculation when deployability policy requires it
- `prediction_run` execution records
- `prediction_artifact` materialization and retrieval

Does not own:
- transform or model refitting
- dataset split recomputation
- label usage as inference input
- simulation logic
- portfolio decision rules
- `first_actionable_ts` semantics

This module turns fitted model artifacts into durable scored prediction rows.

It owns prediction-row materialization keyed by the scored membership surface rather than by raw dataset rows alone.

### `app/simulation`

Owns:
- `simulation_spec`
- prediction-row selection for replay
- fold-handling mode
- action-timing enforcement from `prediction_available_ts` to `first_actionable_ts`
- decision generation from scored predictions
- order generation and rejection logging
- fill logic and replay-price use
- fees, slippage, borrow, and carry handling
- trade, position, cash, and equity accounting
- durable simulation payload components
- `simulation_run` execution records
- summary metrics derived from durable simulation outputs

Does not own:
- model fitting
- prediction generation
- label logic
- direct model-code execution to decide outcomes
- upstream market-data normalization

This module consumes prediction artifacts and lineage-resolved market data to produce evaluation outputs.

## Boundary Rules

The following boundaries are mandatory.

### Semantic-parent versus execution-materialization boundaries

- `raw_market_data_batch` plus `canonical_bar_spec` semantically define `canonical_bar_set`
- `import_run` is the concrete attempt that may materialize `canonical_bar_set` and emit `rejected_raw_row_log`
- `dataset_build` is a deterministic data artifact; if runtime build provenance is later added, it must not replace semantic parentage
- `training_run` emits `model_artifact`
- `prediction_run` emits `prediction_artifact`
- `simulation_run` owns durable simulation payload components
- `app/lineage` records both semantic parent edges and execution/materialization provenance edges, but it does not decide the business rules that produce them

### Raw data boundaries

- parsing extracts source fields only
- normalization maps source fields into canonical candidate form
- validation decides whether a candidate is admissible
- canonical persistence writes only validated canonical rows
- duplicate/conflict policy is handled before a canonical bar is finalized
- rejected raw rows are audit outputs, not semantic parent artifacts

### Artifact generation boundaries

- features depend on canonical bars only
- labels depend on canonical bars only
- dataset builds depend on feature and label artifacts, not on raw bars or hidden side computations
- training depends on dataset builds, not on feature or label recomputation
- predictions depend on model artifacts plus declared scoring inputs, not on training code paths
- simulation depends on prediction artifacts plus lineage-resolved replay data, not on model code

### Dataset-shape boundaries

- `app/dataset_builder` owns primary-row materialization and fold-membership materialization
- downstream modules must not duplicate full primary rows merely to invent fold context
- `app/training` consumes fold memberships for fit/eval selection but does not own split semantics
- `app/predictions` produces scored prediction rows tied to membership-aware row identity
- `app/simulation` consumes scored prediction rows, not raw dataset memberships

### Timing boundaries

- `app/market_data` owns bar-end timestamp semantics
- `app/feature_store` owns `as_of_ts` and feature-window semantics
- `app/label_store` owns label-window semantics
- `app/dataset_builder` preserves `as_of_ts` and label-window timing through dataset materialization
- `app/predictions` owns `prediction_available_ts` when deployability policy is declared
- `app/simulation` owns `first_actionable_ts` and all downstream execution timing

### Identity and storage boundaries

- typed IDs, semantic manifests, and provenance manifests are owned by `app/lineage`
- physical tables, files, partitions, and low-level read/write operations are owned by `app/db`
- storage layout must not determine artifact meaning
- stage modules must not infer lineage from filenames, paths, or folder structure

### Train-time versus precomputed boundaries

- reusable market-derived features belong in `app/feature_store`
- reusable market-derived labels belong in `app/label_store`
- dataset joins and fold memberships belong in `app/dataset_builder`
- train-only fitted transforms belong in `app/training`
- inference-time use of already-fitted components belongs in `app/predictions`
- simulation-time sizing, execution, and accounting adjustments belong in `app/simulation`

## Ownership Conflict Rules

If two modules appear able to claim the same responsibility, resolve the conflict using these rules.

1. Semantic artifact and definition semantics live with the stage module that produces or governs that semantic object.
2. Execution record semantics live with the stage module that performs the run.
3. Execution-derived artifact semantics live with the stage module that emits the artifact.
4. Durable payload components live with the top-level artifact or run that owns them.
5. Physical storage mechanics live with `app/db`.
6. Typed IDs, manifests, and parent-link truth live with `app/lineage`.
7. Train-only fitted transformations live with `app/training`, even if they look feature-like.
8. `prediction_available_ts` lives with `app/predictions`; `first_actionable_ts` lives with `app/simulation`.
9. No downstream module may silently patch upstream semantic mistakes; fix the producing module or the contract.

## What This File Prevents

This file exists to prevent:
- feature logic leaking into training helpers
- label logic being rebuilt inside dataset or training code
- split assignment being reinvented downstream
- primary dataset rows being duplicated per fold as a hidden convenience layer
- predictions being regenerated inside simulation
- `prediction_available_ts` and `first_actionable_ts` being conflated
- storage helpers becoming the hidden owner of artifact meaning
- semantic parentage being confused with execution provenance
- lineage being inferred from filenames or folder names

## Related Docs

- [../../endgame.md](../../endgame.md)
- [system_overview.md](system_overview.md)
- [artifact_lineage.md](artifact_lineage.md)
- [data_flow.md](data_flow.md)
- [../20_contracts/raw_market_data_batch.md](../20_contracts/raw_market_data_batch.md)
- [../20_contracts/import_run.md](../20_contracts/import_run.md)
- [../20_contracts/rejected_raw_row_log.md](../20_contracts/rejected_raw_row_log.md)
- [../20_contracts/canonical_bar_spec.md](../20_contracts/canonical_bar_spec.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/feature_spec.md](../20_contracts/feature_spec.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/label_spec.md](../20_contracts/label_spec.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/dataset_spec.md](../20_contracts/dataset_spec.md)
- [../20_contracts/split_config.md](../20_contracts/split_config.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/training_spec.md](../20_contracts/training_spec.md)
- [../20_contracts/training_runs.md](../20_contracts/training_runs.md)
- [../20_contracts/prediction_spec.md](../20_contracts/prediction_spec.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/simulation_spec.md](../20_contracts/simulation_spec.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
