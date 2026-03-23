- status: active
- canonical_for: import_run_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Contract: Import Run

## Purpose

The import run is the execution-scoped ingest record for applying one `raw_market_data_batch` under one `canonical_bar_spec` and recording the concrete outcome of:

- compatibility checks
- source-object iteration
- row parsing
- normalization
- row rejection
- duplicate resolution
- canonical bar materialization
- run-level counters and status

A successful import run may resolve to one deterministic `canonical_bar_set_id` and may emit one `rejected_raw_row_log_id` for row-level rejections.

Equivalent reruns may resolve to the same `canonical_bar_set_id`, but they must still receive different `import_run_id` values.

The `import_run` exists to separate:

- the immutable raw input boundary
- the deterministic canonical-bar artifact identity
- the concrete execution attempt that performed ingest work

## Non-Goals

The import run does not:

- define raw-source preservation rules
- redefine canonical bar semantics
- define rejected-row-log row schema beyond its required linkage and audit behavior
- define feature, label, dataset, training, prediction, or simulation semantics
- act as the typed parent that determines `canonical_bar_set` identity
- hide failed ingest attempts merely because no canonical artifact was emitted

The `import_run` is an execution record, not the semantic identity of the canonical bar artifact.

## Record Name

`import_run`

## Direct Parent Artifacts

An import run is derived from exactly:

- one `raw_market_data_batch`
- one `canonical_bar_spec`

Required direct parent fields:

- `raw_market_data_batch_id`
- `canonical_bar_spec_id`

If the raw batch is incompatible with the canonical spec, the run must fail before row parsing begins.

## Emitted Outputs And References

An import run may produce or reference:

- one `rejected_raw_row_log`
- one emitted `canonical_bar_set_id` on successful completion

The `rejected_raw_row_log` is an execution-derived child of `import_run`.

The `canonical_bar_set` is **not** a typed child of `import_run`. Its deterministic identity is derived directly from the semantic inputs declared by the canonical-bars contract, namely:

- `raw_market_data_batch_id`
- `canonical_bar_spec_id`
- emitted canonical content

The import run records the emitted `canonical_bar_set_id` only as execution provenance after successful durable materialization.

## Execution Responsibilities

The import run owns the concrete execution of:

- batch/spec compatibility validation
- source-object iteration
- raw row parsing
- source-to-canonical field mapping
- timestamp interpretation and normalization
- symbol and timeframe normalization
- numeric coercion and validation
- row-level rejection logging
- duplicate classification and deterministic duplicate handling
- canonical bar materialization
- run-status and counter materialization

The import run executes the declared `canonical_bar_spec`. It does not reinterpret it.

## Lifecycle States

Permitted run states in V1 are:

- `running`
- `completed`
- `failed`

`running` is non-terminal.

`completed` and `failed` are terminal.

A terminal run must have:

- `started_at`
- `completed_at`

A failed run must also record explicit failure information sufficient for audit.

## Row Fate Model

For each parsed raw row that reaches row-level classification, exactly one terminal ingest fate must apply:

1. inserted into the emitted `canonical_bar_set`
2. rejected into the emitted `rejected_raw_row_log`
3. skipped as a duplicate because another row deterministically won the same canonical observation key

Duplicates are not rejected rows merely because they were not inserted.

Rejected rows are malformed, incompatible, or otherwise invalid under the declared canonicalization rules.

## Counter Contract

The import run must persist truthful counters.

Required counters:

- `source_object_count_total`
- `source_object_count_processed`
- `rows_parsed`
- `rows_valid`
- `rows_invalid`
- `rows_inserted`
- `rows_duplicates_skipped`
- `rejected_row_count_total`
- `rejected_row_count_by_reason`
- `duplicate_identical_count`
- `duplicate_precedence_discard_count`
- `duplicate_conflict_count`

For completed runs, all of the following must hold:

- `rows_parsed == rows_valid + rows_invalid`
- `rows_valid == rows_inserted + rows_duplicates_skipped`
- `rows_invalid == rejected_row_count_total`
- `rows_parsed == rows_inserted + rows_duplicates_skipped + rejected_row_count_total`
- `rows_duplicates_skipped == duplicate_identical_count + duplicate_precedence_discard_count`
- `duplicate_conflict_count == 0`

For failed runs, persisted counters may be partial, but they must reflect only work durably completed up to the last commit boundary.

The run record must never imply that rows were parsed, classified, inserted, rejected, or skipped if those actions were not durably completed.

## Duplicate Handling Contract

Duplicate handling follows the declared `canonical_bar_spec` and must be deterministic.

If multiple parsed rows normalize to the same canonical observation key:

- identical duplicates may collapse to one inserted canonical row and increment duplicate counters
- conflicting duplicates may be resolved only by an explicit deterministic precedence rule
- if conflicting duplicates exist and no deterministic precedence rule applies, the run must fail

Rows skipped because another row won deterministic duplicate resolution must contribute to duplicate counters, not rejected-row counters.

## Rejected Row Log Contract

The import run must emit a `rejected_raw_row_log` when row-level rejections occur.

Each rejected-row entry must preserve at minimum:

- `import_run_id`
- source-object locator
- source-local record locator, if available
- original raw row payload or a lossless reference to it
- rejection reason list
- any deterministic parse or normalization context required for audit

Duplicate skips must not be written to the rejected log merely because they were not inserted.

If the run fails after durable rejected-row entries have already been written, the resulting rejected log must remain clearly associated with the failed run and must not masquerade as evidence of successful canonicalization.

## Canonical Bar Set Emission Contract

On successful completion, the import run must record exactly one emitted `canonical_bar_set_id`.

That emitted canonical artifact must satisfy the `canonical_bars.md` contract.

The import run must not assign canonical artifact identity itself. It records the output reference after successful durable materialization and registry visibility.

Equivalent successful reruns may point to the same deterministic `canonical_bar_set_id` while still having different `import_run_id` values.

V1 rule:

- failed runs must record `canonical_bar_set_id = none`

Temporary or partially materialized canonical rows must not be exposed as a successful emitted canonical artifact until the artifact and run outcome are durably committed.

## Durability And Commit Contract

A run must not be marked `completed` until all of the following are durable:

- terminal run status
- final counters
- emitted `canonical_bar_set_id`, if any
- emitted `rejected_raw_row_log_id`, if any
- required manifests or registry entries

A failed run may preserve:

- partial counters
- a failed terminal status
- a durable `rejected_raw_row_log_id`, if row-level rejections were already written

A failed run must not claim successful canonical artifact emission.

## Required Metadata

- `import_run_id`
- `raw_market_data_batch_id`
- `canonical_bar_spec_id`
- `canonical_bar_spec_version`
- `status`
- `failure_class` or `none`
- `failure_message` or `none`
- `canonical_bar_set_id` or `none`
- `rejected_raw_row_log_id` or `none`
- `source_object_count_total`
- `source_object_count_processed`
- `rows_parsed`
- `rows_valid`
- `rows_invalid`
- `rows_inserted`
- `rows_duplicates_skipped`
- `rejected_row_count_total`
- `rejected_row_count_by_reason`
- `duplicate_identical_count`
- `duplicate_precedence_discard_count`
- `duplicate_conflict_count`
- `content_hash`
- `code_version`
- `environment_reference`
- `started_at`
- `completed_at`

`content_hash` for the run record must be computed from a deterministic canonical serialization of the semantic run outcome and manifest fields.

It must exclude execution-unique noise such as:

- `import_run_id`
- wall-clock timestamps
- local temp paths
- other non-semantic runtime identifiers

The typed `import_run_id` remains execution-scoped and must never collapse equivalent reruns into the same run identity.

## Invariants

- one `import_run` points to exactly one `raw_market_data_batch`
- one `import_run` points to exactly one `canonical_bar_spec`
- an `import_run` never changes direct parents after creation
- duplicates are not silently inserted as multiple canonical rows
- duplicates are not logged as rejected rows merely because they were skipped
- completed-run counters satisfy the declared equations
- failed-run counters are truthful partial progress only
- successful canonicalization records exactly one `canonical_bar_set_id`
- failed runs record `canonical_bar_set_id = none`
- the emitted `canonical_bar_set_id`, when present, must be compatible with the run's direct parents
- the emitted `rejected_raw_row_log_id`, when present, must point to a log produced by this run only

## Failure Conditions

The run must fail, not silently coerce, when:

- the raw batch and canonical spec are incompatible
- source payloads cannot be consumed deterministically under the recorded descriptors
- canonical timestamp semantics cannot be resolved deterministically
- required source fields are missing in a way the spec does not permit as row-level rejection
- conflicting duplicates exist without an explicit deterministic precedence rule
- canonical artifact materialization cannot be completed durably
- required registry or manifest materialization cannot be completed durably
- the run manifest cannot be generated deterministically

Row-level malformed data is not automatically a run failure if the spec defines row rejection behavior and the rejected rows are logged correctly.

## Retrieval Expectations

- retrieval is keyed by `import_run_id`
- run status and counters are retrievable without loading canonical rows
- emitted `canonical_bar_set_id` is retrievable directly from the run record when present
- emitted `rejected_raw_row_log_id` is retrievable directly from the run record when present
- failed runs remain queryable as failed attempts even when no canonical artifact was emitted
- audit queries can distinguish:
  - rejected rows
  - duplicate skips
  - inserted canonical rows

## Test Targets

- compatibility failure before parsing on incompatible batch/spec pairs
- completed-run counter equations
- truthful partial counters on controlled failure fixtures
- duplicate-identical collapse accounting
- duplicate-precedence discard accounting
- failure on unresolved conflicting duplicates
- rejected-row log content and locator preservation
- successful-run linkage to emitted `canonical_bar_set_id`
- absence of `canonical_bar_set_id` on failed-run fixtures
- distinct `import_run_id` values across equivalent reruns
- stable `content_hash` across semantically identical run outcomes when execution-unique noise differs

## Open Dependencies

This contract depends on final definitions from:

- `docs/20_contracts/raw_market_data_batch.md`
- `docs/20_contracts/canonical_bar_spec.md`
- `docs/20_contracts/rejected_raw_row_log.md`
- `docs/20_contracts/canonical_bars.md`
- `docs/20_contracts/typed_ids.md`
- `docs/20_contracts/lineage_registry.md`
- `docs/10_architecture/artifact_lineage.md`
- `docs/20_contracts/market_data_invariants.md`
