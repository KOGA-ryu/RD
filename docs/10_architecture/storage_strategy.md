- status: active
- canonical_for: storage_strategy
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Storage Strategy

## Purpose

This file defines the practical storage strategy for `rudedude`.

It answers five questions:

- what must be stored durably in V1
- how semantic registry truth differs from materialization provenance
- which storage role each object class should use
- how retrieval requirements shape physical layout
- how the project can migrate to stronger backends later without changing contracts, typed IDs, or lineage meaning

This is not just a note about SQLite. It is the storage-policy layer for the artifact graph and its durable payloads.

## Strategy Statement

`rudedude` uses a split storage strategy with an explicit semantic/provenance boundary.

Different object classes have different physical needs, but they all share the same core rules:

- typed IDs and direct semantic parent links are the canonical identity layer
- registry entries are the canonical metadata surface for first-class objects
- materialization records capture where and how durable payload copies were written
- row-heavy payloads must support the retrieval patterns declared by their contracts
- binary payloads must be durable without turning paths into identity
- temporary work products must never become hidden sources of truth

V1 may start with SQLite plus local files.
The end-state architecture must still allow row-heavy payloads to move toward partitioned Parquet or another range-read-friendly backend without changing contracts, typed IDs, or lineage semantics.

## Storage Principles

### 1. Identity is storage-independent

Typed IDs, hashes, and direct semantic parent links define first-class object identity.

The following must never define identity:

- local absolute file paths
- temp filenames
- table names alone
- object-store bucket layout
- folder naming conventions
- registry timestamps
- materialization timestamps
- storage backend choice

A storage migration must not change object meaning.

### 2. Semantic registry truth and materialization provenance are different

The system must preserve two durable but different kinds of storage truth.

#### Semantic registry truth

The registry is canonical for:

- typed ID
- object class
- direct semantic parents
- governing spec/config IDs
- semantic fingerprints such as `content_hash` or `artifact_hash`
- lightweight summary metadata required by contracts

#### Materialization provenance

Materialization provenance is canonical for:

- where a durable payload copy lives
- when that payload copy was written
- which execution attempt produced it, if applicable
- which runtime environment produced it, if tracked

Materialization provenance must not be smuggled into semantic identity when the producing run is not a declared semantic parent.

Example:

- `canonical_bar_set` is semantically defined by `raw_market_data_batch`, `canonical_bar_spec`, and emitted canonical payload
- an `import_run` may materialize one durable copy of that payload
- `import_run` is materialization provenance for that copy, not the semantic parent of `canonical_bar_set`

### 3. Row-heavy payloads must optimize for retrieval shape

The architecture is built around ordered historical data, point-in-time joins, and stage-owned replay reads.

That means physical storage for row-heavy payloads must support:

- exact-key lookup where contracts require it
- ordered range reads
- partition-scoped scans
- bounded-memory processing
- deterministic ordering by time and symbol where required
- direct retrieval of payload components without hidden reconstruction logic

### 4. One first-class object may have multiple payload components

A first-class object does not have to map to one physical table or one physical file.

Examples:

- `dataset_build` has primary-row payload and fold-membership payload
- `simulation_run` may have summary metrics plus separate logs and timeseries payloads

These payload components remain part of one first-class object unless a contract explicitly promotes them to separate first-class objects.

Storage design must support component-level retrieval without inventing new semantic identities.

### 5. No hidden cache becomes truth

Caches, scratch files, notebook outputs, and temp exports are allowed only as disposable acceleration aids.

They must not become canonical sources for:

- market data
- features
- labels
- datasets
- predictions
- simulations
- registry entries
- materialization provenance

### 6. Storage class should match object class

Small relational metadata, wide row payloads, and binary model packages do not need the same backend.

The storage strategy should use the simplest correct backend per object class while preserving one semantic model.

## Storage Roles

The system uses four storage roles.

## 1. Registry Store

The registry store is the durable metadata layer.

It stores:

- first-class `registry_entry` records
- direct parent links or equivalent parent-edge structures
- summary metadata required by contracts
- storage references to external payloads
- `materialization_record` metadata for durable payload copies

V1 recommendation:

- SQLite is the first registry backend

Why:

- simple local durability
- transactional updates
- direct relational parent-link validation
- easy lookup by typed ID
- suitable for early-stage artifact, spec, config, and run metadata

The registry store is canonical for metadata, not for every large payload body.

## 2. Row-Payload Store

The row-payload store holds structured payloads such as:

- canonical bar rows
- feature rows
- label rows
- dataset primary rows
- dataset fold-membership rows
- prediction rows
- simulation logs and timeseries when stored in tabular form
- rejected raw-row audit payloads when stored in row form

V1 recommendation:

- SQLite may be used for first-pass row storage while the repo is small and correctness is the primary goal

Future recommendation:

- partitioned Parquet or another ordered range-read-friendly backend for row-heavy payloads

The system should be designed so this storage role can evolve independently of the contracts.

## 3. Blob Store

The blob store holds large opaque or semi-opaque payloads such as:

- model binaries
- packaged transform chains
- exported reports
- bulky simulation payload bundles when not stored as row tables
- raw source files where local retention is required

V1 recommendation:

- local repo-adjacent artifact directories or another local file store

Requirements:

- blob references must be stored in materialization records or manifests
- blob paths must be treated as operational references, not semantic identity
- blob integrity must be tracked through hashes

## 4. Scratch And Cache Store

This role includes:

- temp working files
- partial build shards
- cache directories
- local acceleration artifacts

These are explicitly non-canonical.

They may improve speed, but they must be safe to delete and rebuild.

## V1 Backend Decisions

The first-pass storage strategy is:

### SQLite for registry metadata

SQLite is the canonical V1 backend for:

- registry entries
- parent-link lookup
- materialization records
- typed-ID lookup
- lifecycle and status tracking
- small companion summary tables where needed

### SQLite allowed for early row payloads

SQLite is acceptable in V1 for:

- canonical bars
- feature sets
- label sets
- dataset primary rows
- dataset fold-membership rows
- prediction artifacts
- simulation payload tables
- rejected raw-row logs

provided the schema and indexes respect the retrieval contracts.

### Local files for blob payloads

Local files are acceptable in V1 for:

- raw input drops
- model binaries
- packaged fitted transform stacks
- exported review or report outputs
- bulky simulation bundles that are not efficient as row tables

These must be referenced from materialization records or manifests and protected by hashes.

### No machine-local identity leakage

If local file storage is used in V1:

- manifests and materialization records should store relative references, canonical artifact URIs, or storage keys
- durable metadata must not depend on one developer’s absolute path layout

## Recommended Physical Strategy By Object Class

## Raw Market Data Batch

Durable needs:

- source provenance
- file inventory metadata
- optional retained raw files

V1:

- batch metadata in the registry store
- raw files in blob storage when retained
- one or more materialization records may reference retained source copies without changing `raw_market_data_batch_id`

## Canonical Bar Set

Durable needs:

- exact-key retrieval by `(symbol, timeframe, ts)`
- ordered range retrieval by `(symbol, timeframe, ts_start, ts_end)`
- duplicate-safe storage
- deterministic row ordering
- semantic separation between `canonical_bar_set` and the `import_run` that materialized it

V1:

- semantic entry in the registry store
- row payload in SQLite table(s) is acceptable
- materialization record links the semantic entry to the payload copy written by a specific run
- enforce unique observation key
- index for exact-key and ordered range reads

Future:

- partitioned Parquet or equivalent by timeframe and symbol/time bucket if scale demands it

## Feature Set

Durable needs:

- retrieval by `(symbol, timeframe, as_of_ts)`
- selected-column access
- ordered scans for dataset construction
- point-in-time audit fields

V1:

- semantic entry in the registry store
- row payload in SQLite acceptable
- flat feature columns or a representation compatible with direct selection
- materialization record for each durable payload copy
- indexes for ordered point-in-time joins

Future:

- columnar partitioned storage is a strong candidate

## Label Set

Durable needs:

- retrieval by `(symbol, timeframe, as_of_ts)`
- access to `label_window_start_ts` and `label_window_end_ts`
- deterministic join support for dataset building

V1:

- semantic entry in the registry store
- row payload in SQLite acceptable
- materialization record for each durable payload copy
- indexes for join key and label-window audit retrieval

Future:

- columnar partitioned storage is a strong candidate

## Dataset Build

Durable needs:

- retrieval by `dataset_build_id`
- direct row lookup by `observation_id`
- independent retrieval of:
  - primary row payload
  - fold-membership payload
- ordered scans by fold, split, and time
- flat model-ready columns

V1:

- semantic entry in the registry store
- separate SQLite tables or equivalent payload components for:
  - primary rows
  - fold memberships
- materialization record(s) linking the semantic entry to both payload components
- explicit index support for `observation_id` lookup and fold/split/time access

Future:

- partitioned Parquet or another columnar store is a strong candidate
- fold/split-aware partitioning should remain subordinate to semantic contracts

## Training Run

Durable needs:

- run manifest metadata
- lifecycle state
- metrics
- references to emitted model artifacts

V1:

- run record in the registry store
- optional companion metrics tables in SQLite
- materialization records only if the run emits durable payload copies outside the registry itself

## Model Artifact

Durable needs:

- immutable binary payload
- artifact hash
- manifest metadata and parent links

V1:

- semantic/run-linked entry in the registry store as required by contract
- binary payload in blob storage
- materialization record capturing payload location and producer run provenance

Future:

- object storage or dedicated artifact storage is acceptable if references remain storage-independent

## Prediction Artifact

Durable needs:

- retrieval by `prediction_artifact_id`
- row lookup by `(observation_id, fold_id, split_name)` or equivalent scored-membership key
- split-aware ordered scans by `(fold_id, split_name, as_of_ts)`
- direct access to `prediction_available_ts`
- flat output columns

V1:

- execution-derived artifact entry in the registry store
- row payload in SQLite acceptable
- materialization record for the emitted payload copy
- indexes aligned to scored-membership retrieval and split-aware scans

Future:

- columnar partitioned storage is a strong candidate

## Simulation Run

Durable needs:

- run manifest metadata
- summary metrics
- durable logs and timeseries
- independent retrieval of decisions, orders, fills, trades, positions, and portfolio timeseries

V1:

- run record in the registry store
- SQLite acceptable for metadata and moderate tabular payloads
- separate row payload components are preferred over one opaque monolith when detailed retrieval matters
- bulky payload bundles may live in blob storage if referenced and hashed correctly

Future:

- split row-oriented logs from blob-style exported bundles when scale requires it

## Rejected Raw Row Log

Durable needs:

- exact association to one `import_run`
- durable row-level audit payload
- independent retrieval without loading canonical bars

V1:

- execution-derived artifact entry in the registry store
- row payload in SQLite acceptable, or line-oriented audit files if correctly referenced and hashed
- materialization record for each durable emitted copy

## Retrieval Requirements That Must Shape Physical Layout

The physical layout must support these read patterns directly.

### Registry layer

- direct lookup by typed ID
- reverse lookup by direct semantic parent
- inspection of materialization records without loading payload bodies
- validation that semantic entry state and payload materialization state agree truthfully

### Canonical bars

- exact lookup by `(symbol, timeframe, ts)`
- ordered range read by `(symbol, timeframe, ts_start, ts_end)`

### Feature and label sets

- ordered join reads by `(symbol, timeframe, as_of_ts)`
- audit access to feature-window and label-window fields

### Dataset builds

- primary-row lookup by `observation_id`
- independent fold-membership retrieval
- ordered scans by fold, split, and time
- efficient join of fold memberships to primary rows on `observation_id`

### Prediction artifacts

- lookup by `prediction_artifact_id`
- direct lookup by scored-membership key
- ordered split-aware scans for evaluation and simulation
- access to `prediction_available_ts` without recomputing deployability logic

### Simulation outputs

- lookup by `simulation_run_id`
- independent retrieval of summary metrics and detailed logs
- event-time ordered scans

If a chosen backend cannot support these patterns without awkward full scans or hidden secondary caches, it is the wrong backend for that payload class.

## Indexing Guidance For V1 SQLite

If SQLite is used for row-heavy payloads in V1, the design should favor explicit indexes aligned to logical contracts.

At minimum, expect indexes equivalent to:

- canonical bars: `(symbol, timeframe, ts)`
- features: `(symbol, timeframe, as_of_ts)`
- labels: `(symbol, timeframe, as_of_ts)`
- dataset primary rows: `(dataset_build_id, observation_id)` and `(dataset_build_id, as_of_ts, symbol)`
- dataset fold memberships: `(dataset_build_id, fold_id, split_name, as_of_ts, symbol, observation_id)`
- prediction artifacts: `(prediction_artifact_id, fold_id, split_name, as_of_ts, symbol, observation_id)`
- rejected raw row logs: `(rejected_raw_row_log_id, source_row_ordinal)` or equivalent stable audit ordering key
- simulation logs: `(simulation_run_id, event_ts)` or equivalent event-order keys

Physical schema details may vary, but retrieval obligations may not.

## Commit Semantics

A payload is not complete merely because bytes exist somewhere.

A durable first-class object or run is complete only when:

- required registry state is durable
- required payload storage is durable for at least one materialization where the contract expects payloads
- direct parent links are validated
- required hashes and counts are recorded
- any required materialization record is committed in a truthful final state

Failed runs may leave behind failed run records or allowed audit artifacts, but they must not masquerade as completed semantic objects.

## Migration Strategy

The project should assume storage evolution.

The intended migration path is:

1. start with SQLite registry and simple local payload stores
2. keep contracts, typed IDs, semantic manifests, and parent links stable
3. allow multiple materialization records for the same semantic object where needed
4. move row-heavy payload bodies to partitioned Parquet or another better scan backend when scale requires it
5. preserve registry lookups and lineage semantics across migration
6. avoid rewriting higher-level contracts just because physical storage changed

The key rule is:

storage can evolve; semantic identity cannot.

## Non-Goals

This storage strategy does not require V1 to be:

- a distributed storage system
- a cloud-native object-store architecture
- a perfect final partition scheme from day one
- an all-in-one database for every payload type
- a one-table-per-object simplification that collapses payload-component boundaries

It does require V1 to avoid storage decisions that would later corrupt identity, lineage, retrieval semantics, or the semantic-entry versus materialization-provenance split.

## Success Criteria

The storage strategy is succeeding when:

- manifests and typed IDs remain stable across backend changes
- semantic registry truth stays separate from materialization provenance
- row-heavy payloads can be read in the ways their contracts require
- deterministic objects can gain new materialization records without changing identity
- model binaries and other blobs are durable without path-based identity
- no hidden cache becomes a second source of truth
- migration to stronger row stores can happen without rewriting the artifact graph

## Related Docs

- [../../endgame.md](../../endgame.md)
- [system_overview.md](system_overview.md)
- [artifact_lineage.md](artifact_lineage.md)
- [data_flow.md](data_flow.md)
- [hot_paths_vs_orchestration.md](hot_paths_vs_orchestration.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/training_runs.md](../20_contracts/training_runs.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
