- status: active
- canonical_for: rejected_raw_row_log_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Contract: Rejected Raw Row Log

## Purpose

The rejected raw row log is the execution-derived audit artifact that preserves row-level ingest rejections encountered during one `import_run`.

Its job is to make rejected source rows inspectable without:

- reparsing the full raw batch
- guessing why a row failed
- conflating malformed rows with duplicate skips
- hiding partial audit state behind a failed run record

It exists so ingest can remain both strict and auditable.

## Non-Goals

The rejected raw row log does not:

- define raw-batch preservation rules
- define canonical bar semantics
- classify duplicate skips as rejected rows
- preserve successfully inserted canonical rows
- act as the direct typed parent of `canonical_bar_set`
- replace the `import_run` record or its counters
- summarize non-row-scoped execution failures that have no specific source-row evidence

This artifact is an audit log for row-level rejection outcomes only.

## Artifact Name

`rejected_raw_row_log`

## Artifact Class

`rejected_raw_row_log` is an execution-derived audit artifact.

It is emitted by an `import_run` and may exist for:

- a completed parent run
- a failed parent run

Its existence does not imply that canonicalization completed successfully.

## Direct Parent

A rejected raw row log is derived from exactly:

- one `import_run`

Required direct parent field:

- `import_run_id`

The log may additionally store denormalized parent context for audit convenience, including:

- `raw_market_data_batch_id`
- `canonical_bar_spec_id`

Those fields do not replace the direct typed parent.

## Relationship To The Parent Run

The `import_run` owns ingest execution, run status, and counter truth.

The rejected raw row log preserves the row-level evidence behind the parent run's rejected-row counts.

The parent `import_run` may be:

- `completed`
- `failed`

A rejected raw row log attached to a failed run remains valid as a truthful audit artifact if it is clearly identified as complete or partial.

It must not be interpreted as evidence that:

- the emitted `canonical_bar_set` exists
- the import attempt finished successfully
- all raw input objects were processed

## Audit Completeness Status

Each rejected raw row log must declare:

- `audit_completeness_status`

Permitted values in V1 are:

- `complete`
- `partial`

`complete` means all rejected rows durably captured by the parent run are represented in the artifact.

`partial` means the artifact contains only a durably written subset because the parent run failed or the audit write path terminated before full rejected-row persistence was completed.

Rules:

- if the parent `import_run` is `completed`, `audit_completeness_status` must be `complete`
- if `audit_completeness_status = partial`, the parent `import_run` must not claim a complete rejected-row audit trail
- a failed parent run may still emit either `complete` or `partial`, depending on where failure occurred

## What Must Be Logged

A row must appear in the rejected raw row log only if it was classified as a rejected row under the parent import run.

Typical rejection causes may include:

- missing required fields
- unparseable timestamps
- ambiguous timezone interpretation
- unparseable numeric values
- invalid price relationships
- invalid volume
- unresolved symbol normalization
- other deterministic row-level incompatibilities declared by `canonical_bar_spec`

If a single source row has multiple deterministic rejection causes, the log must emit one entry with a reason list, not multiple entries for the same rejected row.

## What Must Not Be Logged

The rejected raw row log must not contain:

- rows successfully inserted into the emitted `canonical_bar_set`
- rows skipped as duplicates because another row won deterministic duplicate resolution
- summary-only run failures that do not correspond to a specific rejected source row
- rows implicated only in artifact-level or batch-level incompatibilities without a specific row-scoped rejection event

Duplicate skips are tracked by `import_run` counters and duplicate metadata, not by this log.

## Entry Grain And Identity

Each log entry represents one rejected source row encountered during one `import_run`.

Within one `rejected_raw_row_log`, at most one entry may exist for a given rejected source-row event.

A deterministic entry key within the log must be expressible from:

- `rejected_raw_row_log_id`
- `source_object_index`
- `source_record_index`

If one source row yields multiple rejection reasons, those reasons belong in the same entry.

## Required Entry Fields

### Control Fields

- `rejected_raw_row_log_id`
- `import_run_id`
- `source_object_index`
- `source_object_label` or equivalent stable source-object label
- `source_record_index`
- `source_record_locator`

`source_object_index` is the deterministic ordinal of the source object within the parent `raw_market_data_batch` traversal.

`source_record_index` is the deterministic ordinal of the source row within that source object.

`source_record_locator` may be a line number, row number, byte offset, composite locator, or equivalent deterministic source-local locator.

### Row Preservation Fields

Each entry must preserve either:

- the original raw row payload directly, or
- a lossless reference that can recover the original raw row unambiguously from the parent `raw_market_data_batch`

V1 strongly prefers direct preservation of the original raw row payload when the row is reasonably bounded in size.

### Rejection Fields

- `rejection_stage`
- `rejection_reason_list`
- `rejection_reason_primary`

`rejection_reason_list` must be non-empty.

`rejection_reason_primary` must be one member of that reason list.

### Optional Audit Fields

Optional approved fields may include:

- `raw_row_text`
- `raw_row_json`
- parsed-field snapshots
- attempted normalized symbol or timeframe candidates
- attempted timestamp-parse output
- `meta__*` fields required for deterministic audit

Optional audit fields must not replace the required control, preservation, and rejection fields.

## Rejection Stage Contract

`rejection_stage` must identify where the row became invalid under ingest processing.

Permitted broad stage families may include:

- `parse`
- `normalize`
- `validate`
- `spec_compatibility_row_level`

The exact stage vocabulary may evolve, but it must remain deterministic within one implementation version and be documented well enough that audit consumers can interpret it.

## Row Preservation Contract

The rejected raw row log must preserve enough information to answer all of the following without ambiguity:

- which source object contained the row
- where the row appeared within that source object
- what the original row content was, or how to recover it losslessly
- why the row was rejected
- during which import run that rejection occurred

If the system stores a reference instead of the raw row payload itself, that reference must remain valid as long as the parent raw batch is retained.

## Ordering And Materialization

Within one `rejected_raw_row_log`, entries must be ordered deterministically by:

1. `source_object_index`
2. `source_record_index`
3. `source_record_locator`
4. canonical serialized entry fingerprint, if an additional tie-break is needed for stable serialization

The rejected-row artifact must materialize:

- entry rows
- a manifest describing parent run, completeness status, counts, reason breakdowns, and hashes

## Required Metadata

- `rejected_raw_row_log_id`
- `import_run_id`
- `raw_market_data_batch_id`
- `canonical_bar_spec_id`
- `parent_import_run_status`
- `audit_completeness_status`
- `entry_count_total`
- `entry_count_by_rejection_stage`
- `entry_count_by_primary_reason`
- `reason_occurrence_count_by_reason`
- `source_object_count_with_rejections`
- `content_hash`
- `code_version`
- `created_at`

Definitions:

- `entry_count_total` is the number of durable log entries
- `entry_count_by_primary_reason` counts entries grouped by `rejection_reason_primary`
- `reason_occurrence_count_by_reason` counts total reason occurrences across all `rejection_reason_list` values

Rules:

- when the parent import run is completed, `audit_completeness_status` must be `complete`
- when the parent import run is completed, `entry_count_total` must equal that run's `rejected_row_count_total`
- when `audit_completeness_status = partial`, `entry_count_total` must reflect only durably written entries

`content_hash` must be computed from a deterministic canonical serialization of entry rows plus stable manifest fields.

`created_at` and other runtime audit metadata must not influence `content_hash`.

## Invariants

- one `rejected_raw_row_log` points to exactly one `import_run`
- every entry belongs to exactly one parent import run
- every entry corresponds to one rejected source row only
- duplicate skips do not appear in the rejected log
- `rejection_reason_list` is non-empty for every entry
- `rejection_reason_primary` is always a member of `rejection_reason_list`
- each entry preserves a deterministic source-object locator
- each entry preserves the original raw row or a lossless recovery reference
- ordering is deterministic
- the same durable entry set and stable manifest fields reproduce the same `content_hash`
- the artifact remains valid when attached to a failed parent run if its completeness status is truthful

## Failure Conditions

Rejected-row-log materialization or validation must fail, not silently coerce, when:

- `import_run_id` is missing
- an entry lacks a deterministic source locator
- an entry lacks both raw-row content and a lossless recovery reference
- `rejection_reason_list` is empty
- `rejection_reason_primary` is not a member of `rejection_reason_list`
- `audit_completeness_status` is missing or invalid
- the log manifest cannot be generated deterministically
- the artifact claims to represent duplicate skips as rejected rows

If rejected-row-log writing fails during ingest, the parent `import_run` must fail or remain non-complete rather than claim a complete rejected-row audit trail it does not actually have.

## Retrieval Expectations

- retrieval is keyed by `rejected_raw_row_log_id`
- entries can be retrieved without scanning canonical bars
- entries can be filtered by `source_object_index`
- entries can be filtered by rejection reason and rejection stage
- the parent `import_run_id` is retrievable directly from the log manifest
- audit consumers can trace an entry back to the parent raw batch via denormalized metadata or parent-run traversal
- retrieval does not require reparsing the full raw batch unless the implementation chose recovery references instead of direct row payload preservation

## Test Targets

- one-entry-per-rejected-row behavior
- exclusion of duplicate skips from the rejected log
- locator preservation for line- or row-based fixtures
- raw-row payload or recovery-reference preservation
- non-empty reason-list enforcement
- primary-reason membership enforcement
- stable stage and reason aggregation in manifest metadata
- completed-run equality between `entry_count_total` and parent `rejected_row_count_total`
- truthful partial-log behavior on controlled failed-run fixtures
- deterministic ordering and `content_hash` stability on fixed fixtures

## Open Dependencies

This contract depends on final definitions from:

- `docs/20_contracts/raw_market_data_batch.md`
- `docs/20_contracts/import_run.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
- `docs/20_contracts/market_data_invariants.md`
