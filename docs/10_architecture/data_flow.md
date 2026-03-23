- status: active
- canonical_for: stage_data_flow
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Data Flow

## Purpose

This file describes the stage-by-stage movement of data through `rudedude`.

It explains:

- what each stage reads
- what each stage validates
- what each stage writes
- which identifiers and timing semantics must survive handoff
- where semantic lineage stops and execution/materialization provenance begins
- which shortcuts are explicitly disallowed

This is the architecture-level handoff map. Detailed schemas, invariants, and identity rules remain in the contract docs.

## Core Flow Rule

Every major stage follows the same pattern:

1. read declared parents or declared runtime inputs
2. validate compatibility, required fields, and stage-owned timing rules
3. execute only the logic owned by that stage
4. write a durable first-class object or durable payload component owned by that object
5. register semantic manifest metadata and, where relevant, materialization provenance

No stage is allowed to:
- smuggle in undeclared upstream state
- silently reinterpret parent semantics
- mutate the meaning of an already-materialized first-class object
- collapse semantic parentage and execution provenance into one ambiguous edge

## End-To-End Flow

```text
external raw inputs
-> raw_market_data_batch
-> canonical_bar_set
-> feature_set
-> label_set
-> dataset_build
-> training_run
-> model_artifact
-> prediction_run
-> prediction_artifact
-> simulation_run
```

There are two important fan-out points:

- one `canonical_bar_set` may feed many feature and label builds
- one `dataset_build`, `model_artifact`, or `prediction_artifact` may feed many downstream runs

There is one intentional convergence point:

- reusable features and reusable labels remain separate until the dataset-builder stage

There is one important execution/provenance side lane around ingest:

- `import_run` may materialize `canonical_bar_set` and emit `rejected_raw_row_log`, but `import_run` is not the semantic parent of `canonical_bar_set`

## Stage 0: Source Intake

### Reads

- external raw files, feeds, or source batches

### Writes

- `raw_market_data_batch`

### Purpose

Capture raw market-data provenance as a durable parent artifact before canonical normalization.

### Handoff Meaning

At this point the system has source material, not usable modeling data.

The next stage may parse and normalize it, but downstream stages must not consume raw source input directly.

### Must Not Happen Here

- feature generation
- label generation
- dataset assembly
- hidden normalization assumptions outside the canonicalization lane

## Stage 1: Ingest Execution And Canonicalization

### Reads

- `raw_market_data_batch`
- `canonical_bar_spec`

### Validates

- source field mappings
- symbol normalization
- timeframe normalization
- timestamp normalization
- price-basis consistency
- duplicate policy
- row rejection rules
- determinism of canonicalization behavior

### Writes

- `import_run`
- `rejected_raw_row_log`, if rows are rejected and the run reaches durable audit output
- `canonical_bar_set`, if canonicalization succeeds and a deterministic semantic artifact is materialized

### Handoff Meaning

This stage performs one concrete ingest attempt.

Its execution record is `import_run`.

Its semantic market-data output is `canonical_bar_set`, which becomes the single approved market-data base for downstream modeling work.

Its row-level audit output is `rejected_raw_row_log`.

### Key Semantics Preserved

Each canonical bar row is keyed by:

`(symbol, timeframe, ts)`

and is treated as finalized and known at `ts`.

The semantic identity of `canonical_bar_set` comes from:
- `raw_market_data_batch`
- `canonical_bar_spec`
- emitted canonical payload

not from `import_run_id`.

### Must Not Happen Here

- synthetic feature columns
- synthetic labels
- dataset split assignment
- train-time normalization
- simulation-specific views of prices
- promoting `import_run` to the semantic parent of `canonical_bar_set`

## Stage 2: Feature Materialization

### Reads

- `canonical_bar_set`
- `feature_spec`

### Validates

- required parent fields
- compatibility of timeframe and anchor semantics
- point-in-time-safe window definitions
- warmup/null policy
- deterministic feature-column definitions

### Writes

- `feature_set`

### Handoff Meaning

This stage turns canonical bars into reusable predictor-side inputs.

It produces rows keyed by:

`(symbol, timeframe, as_of_ts)`

with feature values that are valid at or before `as_of_ts`.

### Key Semantics Preserved

- feature rows are point-in-time safe
- audit window fields describe how far back the row depended
- no train-only transforms are fit here
- feature artifact identity is determined by `canonical_bar_set`, `feature_spec`, and emitted semantic payload

### Must Not Happen Here

- future-data leakage
- label computation
- dataset split assignment
- fitting of scalers, imputers, encoders, or other train-only transforms

## Stage 3: Label Materialization

### Reads

- `canonical_bar_set`
- `label_spec`

### Validates

- anchor definition
- horizon semantics
- barrier or threshold rules
- incomplete-horizon policy
- deterministic output column definitions

### Writes

- `label_set`

### Handoff Meaning

This stage turns canonical bars into reusable supervised-learning targets.

It produces rows keyed by:

`(symbol, timeframe, as_of_ts)`

with explicit forward-window semantics.

### Key Semantics Preserved

- labels are anchored at `as_of_ts`
- label resolution depends on post-anchor data only, subject to the declared spec
- `label_window_start_ts` and `label_window_end_ts` summarize the forward window actually used
- label artifact identity is determined by `canonical_bar_set`, `label_spec`, and emitted semantic payload

### Must Not Happen Here

- feature computation
- split assignment
- training-only filtering
- hidden truncation of incomplete horizons

## Stage 4: Dataset Build

### Reads

- `feature_set`
- `label_set`
- `dataset_spec`
- `split_config`

### Validates

- compatibility of feature and label lineage
- matching symbol/timeframe/anchor semantics
- join-key uniqueness
- dataset selection rules
- split configuration validity
- null and eligibility policy
- purge and embargo behavior where required

### Writes

- `dataset_build`, with two durable payload components:
  - primary row data
  - fold-membership data

### Handoff Meaning

This is the first stage where reusable features and reusable labels become supervised-learning dataset state.

It materializes:
- one primary dataset row per retained observation
- zero or more fold memberships per retained observation, according to `split_config`

### Key Semantics Preserved

Primary row data introduces:
- `observation_id`
- flat feature columns
- flat label columns
- row-level audit fields

Fold-membership data introduces:
- `fold_id`
- `split_name`
- the mapping from retained observations to fold/split context

Important consequence:
- fold membership is durable and downstream-visible
- fold membership is not encoded by duplicating full primary row payload unnecessarily
- the same `observation_id` may participate in multiple folds without implying duplicate primary rows

### Must Not Happen Here

- recomputing features
- recomputing labels
- random reshuffling
- hidden split reassignment inside downstream training or scoring code
- opaque nested feature or label blobs

## Stage 5: Training

### Reads

- `dataset_build` primary row data
- `dataset_build` fold-membership data
- `training_spec`

### Validates

- required feature columns in primary row data
- target-column availability in primary row data
- fold-membership integrity
- train-only transform boundaries
- metric and model-selection configuration
- reproducibility mode

### Writes

- `training_run`
- one or more `model_artifact` outputs

### Handoff Meaning

This stage fits models against a declared dataset build under explicit fold usage and train-only transform rules.

The training input grain is derived by joining fold memberships to primary rows on `observation_id`.

The emitted `model_artifact` is the durable inference package used downstream.

### Key Semantics Preserved

- split membership comes from dataset fold-membership data and is not recomputed
- train-only transforms are fit only on fit memberships for the active fold
- `test` memberships are not used for fitting or model selection
- model lineage remains attached to the exact dataset build and training spec
- one training run may emit multiple model artifacts, such as per-fold models and an allowed final refit

### Must Not Happen Here

- rebuilding datasets on the fly
- changing fold membership
- hidden feature engineering outside the declared transform chain
- direct simulation logic

## Stage 6: Prediction

### Reads

- `model_artifact`
- scoring `dataset_build` primary row data
- scoring `dataset_build` fold-membership data
- `prediction_spec`

### Validates

- feature-schema compatibility
- model artifact loadability
- fitted transform compatibility
- selected fold-membership compatibility
- output schema definition
- input membership selector rules
- deployability policy, if declared

### Writes

- `prediction_run`
- `prediction_artifact`

### Handoff Meaning

This stage turns a model artifact plus a declared scoring dataset into durable row-level predictions.

The scoring input grain is one selected fold membership joined to one primary dataset row.

The prediction artifact preserves:
- `observation_id`
- `fold_id`
- `split_name`
- `symbol`
- `timeframe`
- `as_of_ts`
- `prediction_available_ts`, when deployability is defined

### Key Semantics Preserved

- no refit occurs here
- label columns are not inference inputs
- prediction outputs are flat and directly joinable back to both primary rows and fold memberships
- scoring lineage is explicit and queryable
- prediction availability is explicit rather than being guessed downstream

### Must Not Happen Here

- model retraining
- transform refitting
- simulation or portfolio assumptions
- direct order-generation logic
- collapsing fold-membership context away when it is part of scored row identity

## Stage 7: Simulation

### Reads

- `prediction_artifact`
- `simulation_spec`
- replay prices resolved through upstream lineage to one `canonical_bar_set`

### Validates

- required prediction columns
- prediction availability or deployability requirements
- action-timing policy
- market replay availability
- order/fill/fee/slippage policies
- accounting rules
- first-actionable-time constraints for same-bar or latency-sensitive action policies

### Writes

- `simulation_run`
- durable simulation payload components, including:
  - `decision_log`
  - `order_log`
  - `fill_log`
  - `trade_ledger`
  - `position_timeseries`
  - `portfolio_timeseries`
  - `summary_metrics`

These payload components are durable and queryable, but they are not separate top-level typed artifacts in V2.

### Handoff Meaning

This stage evaluates what would have happened if the emitted predictions had been acted on under declared replay rules.

It is downstream of prediction generation and must not execute raw model code.

### Key Semantics Preserved

- prediction-originated actions remain traceable to `(observation_id, fold_id, split_name)`
- action timing is explicit and begins no earlier than the allowed first actionable time
- replay prices come from lineage-resolved market data
- portfolio outcomes are reproducible from durable logs and timeseries

### Must Not Happen Here

- prediction regeneration
- direct use of raw model code as the decision engine
- hidden replay-price substitution from arbitrary sources
- silent fill, fee, or slippage assumptions

## Stage 8: Lineage And Registry Sidecar

### Reads

- semantic manifests emitted by every first-class object-producing stage
- direct semantic parent links
- execution/materialization provenance where a stage emits a concrete run-scoped output or payload copy

### Writes

- registered lineage state
- typed-ID validation state
- semantic parent edges
- materialization-provenance records
- reverse lookup or queryable registry views, where implemented

### Purpose

This is the cross-cutting architectural sidecar that makes every stage queryable and rebuildable.

It is not a single transformation stage in the same sense as feature or label generation, but every stage must write data that allows this layer to work.

### Key Semantics Preserved

- direct semantic parent links
- typed-ID correctness
- object class: deterministic definition/config, deterministic artifact, execution-scoped run, execution-derived artifact, or durable payload component
- storage-independent identity
- distinction between semantic lineage and materialization provenance

### Must Not Happen Here

- inferring lineage from filenames or paths
- mutating object meaning after registration
- replacing explicit direct-parent links with opaque metadata blobs
- treating provenance-only producer links as semantic parents

## Cross-Stage Identifier Flow

### Bar Identity

Canonical market-data rows use:

`(symbol, timeframe, ts)`

### Observation-Key Identity

Feature and label rows use:

`(symbol, timeframe, as_of_ts)`

### Dataset Primary-Row Identity

Dataset primary rows introduce:

- `observation_id`

### Dataset Membership Identity

Dataset fold-membership rows introduce the scored membership key:

`(observation_id, fold_id, split_name)`

### Downstream Preservation

Prediction artifacts and simulation outputs must preserve enough of this identity so downstream audit can answer:

- which primary dataset row was scored
- which fold and split context it belonged to when scored
- when the prediction became available for action
- which prediction row produced which decision, order, or fill

## Cross-Stage Timing Semantics

The system depends on five distinct timing boundaries.

### 1. Bar availability time

Canonical bars are known at `ts`.

### 2. Feature availability time

Feature rows are valid at `as_of_ts` and may only use information known at or before `as_of_ts`.

### 3. Label resolution window

Labels are anchored at `as_of_ts` and may depend on future data only within the declared label window, summarized by `label_window_start_ts` and `label_window_end_ts`.

### 4. Prediction availability time

Predictions may become actionable only when they are available under the declared deployability policy, summarized by `prediction_available_ts` when that policy is defined.

### 5. Actionability time

Simulation decisions are anchored to prediction rows, but executable behavior may begin only at the allowed first actionable time under the simulation spec.

These timing boundaries must remain explicit across stage handoff. They must not be guessed downstream.

## What Does Not Flow Directly

The following shortcuts are intentionally forbidden:

- raw source data -> feature store
- raw source data -> label store
- canonical bars -> training
- feature set -> training without dataset build
- label set -> training without dataset build
- dataset primary rows -> training without fold-membership data
- model artifact -> simulation without prediction artifact
- training run -> simulation without prediction artifact
- import run -> downstream semantic parentage for canonical bars
- storage path -> lineage meaning

These forbidden shortcuts matter because they are the most common ways ML systems drift into hidden assumptions and unreproducible side channels.

## Failure And Commit Semantics

Each stage must keep failure local and truthful.

Examples:

- malformed raw rows may be rejected without invalidating an entire canonicalization attempt, if the canonicalization spec allows it
- an `import_run` may fail without producing a durable `canonical_bar_set`
- a failed training run may exist without a model artifact
- a failed prediction run may exist without a prediction artifact
- a failed simulation run may exist without a complete durable payload

A first-class child object must not be treated as complete until:
- its required payload durability is achieved
- its semantic manifest is durable
- its required semantic parents are validated
- typed IDs and required fingerprints are recorded

Additional materialization-provenance records may be added later without changing deterministic semantic identity, provided the underlying semantic object has not changed.

## Success Condition For The Flow

The data flow is healthy when a new experiment can be executed by:

1. selecting or defining specs/configs
2. materializing or reusing upstream semantic artifacts
3. running the next declared execution stage where needed
4. querying semantic lineage and execution provenance across the result

rather than by inventing one-off joins, notebook-local state, or hidden side scripts.

## Related Docs

- [../../endgame.md](../../endgame.md)
- [system_overview.md](system_overview.md)
- [artifact_lineage.md](artifact_lineage.md)
- [module_responsibilities.md](module_responsibilities.md)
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
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
