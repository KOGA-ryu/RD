- status: active
- canonical_for: system_overview
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# System Overview

## Purpose

This file gives the architecture-level summary of `rudedude`.

It explains what the system is, how the major subsystems relate, which boundaries are intentional, and how semantic artifact identity stays separate from runtime execution and storage materialization details.

It does not replace the contract docs. It is the short architectural map that should stay consistent with:

- `endgame.md`
- `docs/10_architecture/artifact_lineage.md`
- `docs/10_architecture/data_flow.md`
- `docs/10_architecture/module_responsibilities.md`
- `docs/20_contracts/*`

## System Statement

`rudedude` is an ML-first market-data platform.

Its job is to take raw historical market data and transform it through a controlled artifact graph into:

- canonical market-data artifacts
- point-in-time-safe feature artifacts
- point-in-time-safe label artifacts
- supervised-learning dataset builds
- lineage-complete training runs and model artifacts
- durable prediction artifacts
- deterministic simulation runs driven by predictions rather than by live access to model code

The platform is not centered on “generic backtesting.” It is centered on reproducible model development and evaluation under explicit lineage, timing, and artifact contracts.

## Architectural Center Of Gravity

The center of the system is the artifact graph, not a notebook, not a monolithic trainer, and not a portfolio simulator.

That means:

- major stages emit typed artifacts or typed execution records
- direct semantic parents are explicit
- runtime provenance is tracked without being confused for semantic identity
- point-in-time semantics are part of the architecture, not an implementation detail
- training, prediction, and simulation are separate stages
- storage backend choices do not define system meaning

## Core Architectural Distinction

The system distinguishes three different things that must not collapse into one another:

### 1. Semantic definitions and configs

These define what something means.

Examples include:

- `canonical_bar_spec`
- `feature_spec`
- `label_spec`
- `dataset_spec`
- `split_config`
- `training_spec`
- `prediction_spec`
- `simulation_spec`

### 2. Deterministic data artifacts

These are reusable typed outputs whose identity is determined by their semantic inputs and emitted payload.

Examples include:

- `raw_market_data_batch`
- `canonical_bar_set`
- `feature_set`
- `label_set`
- `dataset_build`

### 3. Execution records and execution-derived artifacts

These capture a concrete attempt or a concrete emitted runtime product.

Examples include:

- `import_run`
- `rejected_raw_row_log`
- `training_run`
- `model_artifact`
- `prediction_run`
- `prediction_artifact`
- `simulation_run`

This distinction is architectural. It is what keeps deterministic artifact identity from being polluted by runtime timestamps, materialization paths, or attempt-specific metadata.

## High-Level Flow

The system has one normal semantic path and one normal execution path.

### Semantic preparation path

```text
raw_market_data_batch
+ canonical_bar_spec
-> canonical_bar_set

canonical_bar_set
+ feature_spec
-> feature_set

canonical_bar_set
+ label_spec
-> label_set

feature_set
+ label_set
+ dataset_spec
+ split_config
-> dataset_build
```

### Execution and evaluation path

```text
dataset_build
+ training_spec
-> training_run
-> model_artifact

model_artifact
+ dataset_build
+ prediction_spec
-> prediction_run
-> prediction_artifact

prediction_artifact
+ simulation_spec
-> simulation_run
```

This supports fan-out and comparison:

- one canonical bar set may feed many feature and label specs
- one feature set and one label set may participate in many dataset builds
- one dataset build may feed many training runs
- one model artifact may score many datasets
- one prediction artifact may be evaluated by many simulation specs

## Point-In-Time Timing Spine

The platform depends on a staged timing spine.

### Market-data timing

Canonical bars are finalized and point-in-time available at `ts`.

### Feature timing

Feature rows are valid at `as_of_ts` and may only use information known at or before `as_of_ts`.

### Label timing

Label rows anchor at `as_of_ts`, may use anchor terms known at `as_of_ts` when the label contract allows them, and use future outcome information after the anchor according to the declared label semantics.

### Dataset timing

Datasets join features and labels on the candidate observation key `(symbol, timeframe, as_of_ts)`.

### Prediction timing

Prediction artifacts preserve the scored observation identity and record when predictions become available for downstream use through `prediction_available_ts`.

### Simulation timing

Simulation consumes prediction artifacts and derives the earliest legal execution boundary through `first_actionable_ts` according to the simulation spec.

No prediction-originated action may use market data earlier than `first_actionable_ts`.

## Major Subsystems

## 1. Market Data Foundation

The market-data foundation owns:

- raw market-data batch definition
- import execution records
- rejection audit artifacts
- canonicalization rules
- canonical bar materialization
- duplicate handling
- exact-key retrieval
- ordered range retrieval

This subsystem is the only approved upstream source for feature and label generation.

It exists to give the rest of the system one consistent market-data base rather than many ad hoc inputs.

## 2. Feature Store

The feature store owns reusable point-in-time-safe feature generation from canonical bars.

Its outputs are materialized `feature_set` artifacts governed by `feature_spec`.

It is responsible for:

- deterministic row grain
- explicit `as_of_ts` semantics
- reusable computed columns
- warmup and null behavior
- feature-window audit fields
- keeping future data out of feature computation

It is not responsible for train-only transforms such as scalers or imputers fitted on training splits.

## 3. Label Store

The label store owns reusable point-in-time-safe label generation from canonical bars.

Its outputs are materialized `label_set` artifacts governed by `label_spec`.

It is responsible for:

- deterministic label definitions
- forward-window semantics
- explicit `label_window_start_ts`
- explicit `label_window_end_ts`
- incomplete-horizon handling
- reusable supervised targets

It is separate from the feature store so labels remain versioned first-class artifacts instead of hidden downstream calculations.

## 4. Dataset Builder

The dataset builder turns compatible feature and label artifacts into supervised-learning datasets.

Its outputs are `dataset_build` artifacts governed by `dataset_spec` and `split_config`.

It is responsible for:

- strict point-in-time joins on the observation key
- deterministic row selection
- deterministic multi-fold split assignment
- purge and embargo behavior where required
- flat model-ready feature and label columns
- stable row-level `observation_id` values
- durable separation between primary row payload and fold-membership payload

This subsystem is where ML row semantics become concrete.

### Dataset shape is intentionally split

A `dataset_build` contains:

- primary row data, where each retained observation appears once
- fold-membership data, where the same retained observation may participate in multiple folds without duplicating the full row payload

This split is architectural. It prevents multi-fold evaluation from forcing semantic row duplication.

## 5. Training Layer

The training layer executes declared training workflows against a single dataset build.

Its main outputs are:

- `training_run`
- `model_artifact`

It is responsible for:

- consuming dataset primary rows with fold-membership context
- fold-aware training execution
- train-only transform fitting boundaries
- hyperparameter search or model selection behavior
- metric capture
- model artifact emission
- reproducibility metadata

It must not recompute split membership or mutate the meaning of the dataset build.

## 6. Prediction Layer

The prediction layer scores declared inputs using emitted model artifacts.

Its main outputs are:

- `prediction_run`
- `prediction_artifact`

It is responsible for:

- schema-compatible inference
- using fitted model packages without refit
- preserving input observation lineage
- preserving fold and split context where relevant
- materializing durable row-level prediction outputs
- recording `prediction_available_ts`

It is intentionally separate from both training and simulation.

## 7. Simulation Layer

The simulation layer evaluates what would have happened if declared prediction artifacts had been acted on under explicit replay rules.

Its main output is:

- `simulation_run`

It is responsible for:

- actionability timing rules
- `first_actionable_ts` derivation
- decision generation
- order generation
- fill logic
- fee and slippage logic
- position and cash accounting
- portfolio timeseries
- summary metrics

Simulation consumes prediction artifacts, not model code.

That boundary is central to the system.

## 8. Lineage And Registry Layer

The lineage and registry layer holds the system together.

It owns:

- typed IDs
- semantic-entry registration
- materialization provenance recording
- direct parent validation
- artifact and run lookup
- lineage traversal
- storage-independent identity rules

This subsystem is what makes the platform queryable, reproducible, and portable across storage backends.

## Architectural Rules

The following rules are architectural, not optional style preferences.

### Market data is the only approved upstream source for features and labels

Features and labels must be derived from canonical bars, not from side inputs hidden inside downstream scripts.

### Features, labels, datasets, models, predictions, and simulations are all first-class

None of these should be implicit, transient, or notebook-only if they matter to evaluation.

### Semantic lineage and materialization provenance are distinct

The system must track both, but it must not confuse attempt-specific runtime metadata with semantic parentage or deterministic identity.

### Splits are time-aware only

Random reshuffling is not an acceptable default for this architecture.

### Dataset rows and fold memberships are not the same thing

Primary row payload and fold-membership payload are separate durable surfaces.

### Prediction and simulation are separate stages

Scoring produces prediction artifacts. Simulation consumes those artifacts.

### Prediction availability and execution actionability are not the same thing

`prediction_available_ts` belongs to the scoring side. `first_actionable_ts` belongs to the simulation side.

### Direct parent links are explicit

The system does not infer lineage from filenames, folder layout, or human memory.

### Point-in-time semantics are part of the architecture

`ts`, `as_of_ts`, label windows, split timing, `prediction_available_ts`, and `first_actionable_ts` are architectural boundaries, not implementation details.

### Backend changes must not change meaning

A move from SQLite to Parquet or another store may change storage strategy, but it must not change contract meaning, typed IDs, or lineage semantics.

## Data Access Model

The platform is built around ordered historical time series.

That means:

- retrieval is range-scan oriented
- partitioned reads are preferred
- per-symbol and per-timeframe ordered access is a core access pattern
- bounded-memory processing is assumed
- “load the full universe into RAM” is not the architectural default

Helper indexes and lookup tables are allowed, but they are not the conceptual center of the data model.

## Execution Model

The execution model is stage-based and artifact-driven.

A typical stage:

1. reads declared semantic parents and required definition/config objects
2. validates compatibility
3. executes deterministic or explicitly scoped runtime logic
4. writes a durable artifact or execution record
5. writes semantic-manifest and provenance metadata without collapsing them together

This keeps work composable and auditable.

## Hot Paths Versus Orchestration

The system intentionally separates heavy data-processing paths from control-plane logic.

### Likely hot paths

- canonical bar normalization
- ordered historical retrieval
- rolling feature computation
- label computation over forward windows
- primary-row dataset joins
- fold-membership assignment at scale
- training loops
- scoring loops
- simulation event processing

### Orchestration paths

- phase/task/review docs
- registry coordination
- manifest writing
- semantic-entry registration
- provenance recording
- config/spec handling
- run scheduling
- reporting and navigation docs

This separation matters because only the repeated numerical and data-movement paths should be candidates for lower-level optimization.

## What The System Is Not

This system is not:

- a generic notebook sandbox
- a loose collection of one-off scripts
- a backtester that might later gain ML support
- a broker integration stack
- a live execution engine
- a storage engine with some models stapled on

It is specifically an ML-first artifact platform for historical market-data-based modeling and evaluation.

## Current Implementation Posture

The architecture is designed to allow a simple starting backend and a stronger later backend.

That means the project may begin with:

- local files
- SQLite
- simple manifests
- simple registry storage

while preserving the ability to move core artifact storage toward:

- partitioned Parquet
- stronger registry storage
- more scalable range-read backends

without rewriting the semantic model.

## Success Condition For This Architecture

The architecture is succeeding when new work can be added by:

- defining or reusing specs and configs
- materializing artifacts through explicit parents
- keeping semantic identity separate from runtime provenance
- preserving typed lineage
- evaluating through training, prediction, and simulation boundaries

rather than by inventing new ad hoc pipelines.

## Related Docs

- [../../endgame.md](../../endgame.md)
- [artifact_lineage.md](artifact_lineage.md)
- [module_responsibilities.md](module_responsibilities.md)
- [data_flow.md](data_flow.md)
- [storage_strategy.md](storage_strategy.md)
- [hot_paths_vs_orchestration.md](hot_paths_vs_orchestration.md)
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
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
