- status: active
- canonical_for: canonical_bars_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Contract: Canonical Bars

## Purpose

The canonical bars layer materializes versioned, normalized, range-readable OHLCV bar artifacts from raw market-data inputs so all downstream stages consume one consistent market-data base.

Canonical bars are the point-in-time foundation for:
- feature generation
- label generation
- dataset builds
- training, prediction, and simulation lineage

## Non-Goals

The canonical bars layer does not:
- generate features
- generate labels
- assign dataset splits
- fit train-time transforms
- synthesize missing bars through forward-fill, backfill, or interpolation
- produce simulation-specific views

## Artifact Name

`canonical_bar_set`

## Parent Artifacts

A canonical bar set is derived from exactly:
- one `raw_market_data_batch`
- one `canonical_bar_spec`

If the raw batch is incompatible with the canonicalization spec, the build must fail.

V1 parent cardinality is intentionally strict. If a future version allows one canonical bar artifact to be assembled from multiple raw batches, that must be introduced as an explicit contract revision rather than widened silently.

## Associated Execution And Audit Records

`canonical_bar_set` is the deterministic market-data artifact.

It is related to, but not the same as, the execution and audit records produced by ingest/canonicalization work:
- `import_run`
- `rejected_raw_row_log`

An `import_run` is an execution-scoped record for one canonicalization attempt. It may emit:
- one `canonical_bar_set` when successful
- zero or one `rejected_raw_row_log`, according to the import-run and rejection-log contracts

These records support auditability and operational traceability. They do not define the semantic identity of `canonical_bar_set`.

## Canonical Bar Spec Responsibilities

`canonical_bar_spec` must declare:
- source field mappings
- symbol normalization rules
- symbol namespace
- timeframe normalization rules
- timestamp convention of the source data
- source timezone and canonical timestamp timezone
- canonical price basis
- numeric parsing and deterministic rounding rules
- invalid-row rejection rules
- duplicate handling policy
- optional source precedence policy, if multiple source feeds are merged

The canonical bars layer executes the spec. It does not reinterpret it.

## Observation Key And Row Grain

The row identity is:

`(symbol, timeframe, ts)`

Within a single `canonical_bar_set`, at most one emitted row may exist for each observation key.

`ts` is the canonical bar end timestamp.

All emitted bar values are considered known at `ts`.

This contract covers finalized bars only. Partial or still-open bars must not be emitted unless a future extension explicitly introduces a compatible status model.

## Required Output Columns

### Control Columns

- `canonical_bar_set_id`
- `symbol`
- `timeframe`
- `ts`

### Bar Columns

- `open`
- `high`
- `low`
- `close`
- `volume`

### Optional Approved Columns

Optional approved columns may include:
- `vwap`
- `trade_count`
- `open_interest`
- `source_id`
- `meta__*` fields declared by `canonical_bar_spec`

The primary row store must not use an opaque nested bar blob.

## Timestamp And Availability Contract

Canonical timestamps must satisfy all of the following:

- `ts` is stored in the canonical timestamp timezone declared by the spec
- V1 canonical timezone is `UTC`
- `ts` denotes the end of the bar interval
- if the raw source uses start timestamps or another convention, conversion to canonical end timestamps must be deterministic
- downstream layers may treat each canonical bar row as point-in-time available at `ts`

Missing bars caused by market closures, halts, sparse trading, or source absence must remain absent. The canonical bars layer must not invent gap-fill rows.

## Price Basis And Field Semantics

Each `canonical_bar_set` must declare a single uniform `price_basis`.

Permitted examples may include:
- `raw`
- `split_adjusted`
- other explicitly defined basis values

Mixed price bases inside one `canonical_bar_set` are not allowed.

At minimum, emitted bar rows must satisfy:
- price fields are finite
- `high >= max(open, close, low)`
- `low <= min(open, close, high)`
- `volume >= 0`

If the spec permits asset-class-specific exceptions, those exceptions must be explicit and deterministic.

## Normalization And Rejection Rules

Normalization must be deterministic for:
- symbols
- timeframes
- timestamps
- numeric field parsing

Rows must be rejected and counted when they violate declared rules, including but not limited to:
- missing required fields
- unparseable timestamps
- ambiguous timezone interpretation
- unparseable numeric values
- invalid price relationships
- invalid volume
- unresolved symbol normalization

Rejected rows must never become canonical bars.

## Duplicate And Conflict Contract

Duplicate handling must be deterministic.

If multiple raw rows normalize to the same observation key:

- if their canonical bar values are identical, emit exactly one row and count the others as identical duplicates
- if their canonical bar values conflict and no explicit source precedence rule exists, the build must fail
- if an explicit source precedence rule exists in the spec, the winning row must be chosen deterministically and all discarded conflicts must be counted in metadata

Duplicate bars must never silently overwrite previously emitted canonical rows.

## Ordering And Materialization

Within each `(symbol, timeframe)` partition, rows must be ordered deterministically by `ts`.

The canonical-bars stage must materialize:
- canonical row data
- a semantic artifact manifest for `canonical_bar_set`

The associated execution and audit records are materialized under their own contracts:
- `import_run`
- `rejected_raw_row_log`

Partition boundaries must not change emitted canonical values or duplicate-resolution outcomes.

## Semantic Manifest And Runtime Audit Metadata

The `canonical_bar_set` contract distinguishes between:
- semantic artifact metadata
- runtime audit metadata

Only semantic artifact metadata may participate in deterministic artifact identity or the semantic meaning of `content_hash`.

Runtime audit metadata may be stored adjacent to the artifact for operational traceability, but it must not change the artifact's semantic identity.

## Required Semantic Artifact Metadata

- `canonical_bar_set_id`
- `raw_market_data_batch_id`
- `canonical_bar_spec_id`
- `canonical_bar_spec_version`
- `symbol_namespace`
- `timeframe_list`
- `ts_timezone`
- `ts_convention`
- `price_basis`
- `source_reference_list`
- `source_precedence_policy`
- `source_observation_count`
- `emitted_row_count`
- `rejected_row_count_total`
- `rejected_row_count_by_reason`
- `duplicate_identical_count`
- `duplicate_conflict_count`
- `content_hash`

## Optional Runtime Audit Metadata

The following fields may be denormalized onto an artifact record or exposed through registry/materialization metadata for traceability:
- `import_run_id`
- `code_version`
- `build_started_at`
- `build_completed_at`

If stored with the artifact record, these fields are non-canonical audit metadata only.

They must not participate in:
- `content_hash`
- deterministic typed-ID derivation
- semantic equality of `canonical_bar_set`

Equivalent successful import attempts may differ in runtime audit metadata while still producing the same canonical bar artifact.

## Invariants

- no observation key appears more than once within a `canonical_bar_set`
- `ts` semantics are uniform across the artifact
- all emitted rows are finalized bars known at `ts`
- invalid rows do not become canonical bars
- duplicate bars do not overwrite prior bars
- missing bars are represented by absence, not synthetic filler rows
- `price_basis` is uniform across the artifact
- row ordering is deterministic
- the same `raw_market_data_batch`, `canonical_bar_spec`, and semantic normalization result reproduce the same canonical rows and semantic manifest
- equivalent import attempts may differ in `import_run_id` or runtime timestamps without changing canonical artifact identity
- `content_hash` is computed from a deterministic canonical serialization of canonical rows plus semantic artifact manifest inputs only

## Failure Conditions

The build must fail, not silently coerce, when:
- the canonical bar spec is incomplete or ambiguous
- source timestamp semantics cannot be resolved deterministically
- conflicting duplicates exist without an explicit deterministic precedence rule
- the raw batch is incompatible with the declared timeframe or price-basis policy
- the semantic artifact manifest cannot be generated deterministically

Individual malformed rows may be rejected without failing the full build, provided rejection behavior is declared by the spec and counted in metadata.

## Retrieval Expectations

- retrieval is keyed by `canonical_bar_set_id`
- exact bar retrieval is supported by `(symbol, timeframe, ts)`
- ordered range reads are supported by `(symbol, timeframe, ts_start, ts_end)`
- range reads must not require scanning unrelated partitions
- canonical rows are retrievable independently from import-run and rejection-log audit artifacts
- downstream feature and label builders can read contiguous ranges by symbol and timeframe without recomputing normalization logic

## Test Targets

- timestamp normalization correctness
- end-of-bar timestamp semantics
- symbol and timeframe normalization determinism
- invalid-row rejection correctness
- identical-duplicate collapse
- conflicting-duplicate failure or precedence handling
- exact-key retrieval
- ordered time-range retrieval
- deterministic rebuild and content-hash stability
- partition-boundary correctness
- stability of canonical artifact identity across equivalent reruns with different runtime audit metadata

## Open Dependencies

This contract depends on final definitions from:
- `docs/20_contracts/raw_market_data_batch.md`
- `docs/20_contracts/import_run.md`
- `docs/20_contracts/rejected_raw_row_log.md`
- `docs/20_contracts/canonical_bar_spec.md`
- `docs/20_contracts/typed_ids.md`
- `docs/20_contracts/lineage_registry.md`
- `docs/10_architecture/artifact_lineage.md`
- `docs/10_architecture/storage_strategy.md`
