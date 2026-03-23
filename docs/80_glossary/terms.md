- status: active
- canonical_for: glossary_terms
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Terms

## Purpose

This glossary stabilizes the shared vocabulary for `rudedude`.

When another doc uses one of these terms, the meaning here controls unless a more specific contract explicitly narrows it.

## Identity And Lineage Terms

### Typed ID

A stable, type-prefixed identifier whose field name and prefix declare what kind of object it identifies.

### Direct parent

A lineage dependency stored explicitly on an artifact, definition object, or run record. Ancestors are reconstructed by traversing direct parents rather than copied wholesale into every downstream object.

### Deterministic definition object

A semantic definition whose ID is derived from a canonicalized definition payload. Examples include `canonical_bar_spec`, `feature_spec`, `label_spec`, `dataset_spec`, `split_config`, `training_spec`, `prediction_spec`, and `simulation_spec`.

### Deterministic data artifact

An immutable data product whose identity is determined by its semantic parents, governing definition/config objects, and emitted content. Examples include `canonical_bar_set`, `feature_set`, `label_set`, and `dataset_build`.

### Execution-scoped run record

A record for a concrete execution attempt. Equivalent reruns may be semantically comparable but still receive different run IDs. Examples include `import_run`, `training_run`, `prediction_run`, and `simulation_run`.

### Execution-derived artifact

An immutable artifact emitted by a specific execution-scoped parent. Examples include `rejected_raw_row_log`, `model_artifact`, and `prediction_artifact`.

### Semantic entry

The lineage record that captures what an object semantically is: its typed ID, direct parents, governing definition/config objects, and deterministic content identity where applicable.

### Materialization provenance

The runtime-side metadata that captures where, when, and how a semantic entry was materialized or emitted. This may include runtime timestamps, storage references, code version, environment, and hardware profile. Materialization provenance supports auditability but does not redefine semantic identity.

### Content hash

A deterministic fingerprint of canonical emitted content and any other semantic manifest inputs explicitly allowed by contract.

### Artifact hash

A fingerprint for a concrete serialized payload, usually used for binary or file-like artifacts such as model packages.

### Lineage registry

The registry service or storage layer that validates parent links, stores semantic entries and materialization provenance, and exposes lineage lookup and traversal.

## Market-Data Terms

### Raw market data batch

A durable parent artifact representing a bounded, versioned set of raw market-data inputs before canonicalization.

### Canonical bar spec

The deterministic definition object that governs normalization from raw market-data inputs into canonical bars.

### Import run

The execution-scoped ingest record that applies a `canonical_bar_spec` to a `raw_market_data_batch` and may emit a `canonical_bar_set` plus rejection audit outputs.

### Rejected raw row log

An execution-derived audit artifact that records raw rows rejected during an `import_run` along with deterministic rejection reasons.

### Canonical bar set

The deterministic market-data artifact produced from a `raw_market_data_batch` under a `canonical_bar_spec`. It is the approved upstream base for feature and label generation.

### Canonical bar

One normalized, validated OHLCV row within a `canonical_bar_set`, keyed by `(symbol, timeframe, ts)`.

### Observation key

The minimal deterministic row-grain key for a given contract. In the market-data lane this is typically `(symbol, timeframe, ts)`; in feature, label, and dataset lanes it is typically `(symbol, timeframe, as_of_ts)`.

### `ts`

The canonical end timestamp of a finalized bar. Downstream stages treat the bar as known at `ts`.

## Feature And Label Terms

### Feature spec

The deterministic definition object that governs how a `feature_set` is computed from a `canonical_bar_set`.

### Feature set

The deterministic artifact containing point-in-time-safe feature rows derived from canonical bars.

### Label spec

The deterministic definition object that governs how a `label_set` is computed from a `canonical_bar_set`.

### Label set

The deterministic artifact containing supervised target rows derived from canonical bars.

### `as_of_ts`

The timestamp at which the full feature row is considered known and a prediction could have been made.

### `feature_window_start_ts`

The earliest parent timestamp needed to compute the emitted feature row.

### `feature_window_end_ts`

The latest parent timestamp used to compute the emitted feature row. It must be less than or equal to `as_of_ts`.

### `label_window_start_ts`

The first timestamp after the declared label anchor at which future outcome evaluation begins.

### `label_window_end_ts`

The latest timestamp whose data are required to finalize the emitted label row.

## Dataset Terms

### Dataset spec

The deterministic definition object that governs which feature and label columns are selected, how row eligibility is decided, and how output rows are shaped in a `dataset_build`.

### Split config

The deterministic definition object that governs time-aware fold construction, split windows, and purge/embargo behavior for a `dataset_build`.

### Dataset build

The deterministic supervised-learning artifact produced by joining one compatible `feature_set` and one compatible `label_set` under a `dataset_spec` and `split_config`.

### Primary row data

The payload component of a `dataset_build` that stores each retained observation exactly once along with selected feature and label columns.

### Fold-membership data

The payload component of a `dataset_build` that maps retained observations to one or more `(fold_id, split_name)` memberships without duplicating the full primary row payload.

### `observation_id`

The deterministic row-level ID for a retained dataset observation inside one `dataset_build`.

### `fold_id`

The identifier for one time-aware evaluation fold within a dataset build, training run, prediction artifact, or simulation run.

### `split_name`

The named membership of a row within a fold, typically `train`, `validation`, or `test`.

### Purge

The removal of otherwise eligible fold memberships whose label windows would leak across split boundaries.

### Embargo

The exclusion window around split boundaries used to reduce temporal leakage from nearby observations.

### `sample_weight`

An optional numeric per-row field declared by `dataset_spec` for weighting training or evaluation.

### `group_id`

An optional per-row grouping field declared by `dataset_spec`, typically used for grouped training or grouped evaluation behavior.

## Training, Prediction, And Simulation Terms

### Training spec

The deterministic definition object that governs model-family choice, target selection, train-only transforms, metric set, and selection behavior for a `training_run`.

### Training run

The execution-scoped record for fitting and evaluating models against one `dataset_build` under one `training_spec`.

### Model artifact

The execution-derived fitted model package emitted by a `training_run`, including any inseparable fitted transform chain needed for downstream inference.

### Prediction spec

The deterministic definition object that governs how a `model_artifact` scores a declared input dataset and which outputs are materialized.

### Prediction run

The execution-scoped record for scoring a declared dataset with a declared model artifact under a `prediction_spec`.

### Prediction artifact

The execution-derived row-level scoring artifact emitted by a `prediction_run`.

### `prediction_available_ts`

The earliest timestamp at which a particular emitted prediction row is considered available for downstream use.

### Simulation spec

The deterministic definition object that governs decision timing, sizing, fill logic, fees, slippage, valuation, and summary metrics for a `simulation_run`.

### Simulation run

The execution-scoped replay record that consumes a `prediction_artifact` plus a `simulation_spec` and materializes durable decisions, orders, fills, trades, positions, portfolio timeseries, and summary metrics.

### `first_actionable_ts`

The earliest replay timestamp at which simulation is permitted to act on a prediction. It must be greater than or equal to `prediction_available_ts` under the declared simulation timing policy.

## Control-Layer Terms

### Current phase

The single active build slice authorized for work now.

### Build phase

A named implementation slice in the roadmap that defines bounded goals, scope, and exit criteria.

### Task brief

The active execution packet that tells Codex what to do in a bounded slice.

### Question packet

A bounded reasoning packet prepared when a design or contract issue needs focused external resolution.

### Review doc

The control-surface record that captures what changed, what remains risky, and what is still deferred.

### ADR

An architecture decision record that locks a durable choice so the repo does not keep re-litigating the same architectural center or boundary.
