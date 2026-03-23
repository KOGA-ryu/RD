- status: active
- canonical_for: label_store_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Contract: Label Store

## Purpose

The label store materializes versioned, point-in-time-safe label artifacts from canonical bars so downstream dataset builds, evaluation workflows, and audits can consume reusable supervised target rows without recomputing future-outcome logic.

## Non-Goals

The label store does not:
- generate features
- assign dataset splits
- compute sample weights or group identifiers
- run training, inference, or simulation logic
- reinterpret incomplete-horizon, threshold, barrier, or class-mapping policy beyond what is declared by `label_spec`
- decide train-time weighting, threshold tuning, or portfolio behavior

## Artifact Name

`label_set`

## Parent Artifacts

A `label_set` is derived from exactly:
- one `canonical_bar_set`
- one `label_spec`

The parent `canonical_bar_set` must be compatible with the declared `label_spec`.

If compatibility cannot be established deterministically, the build must fail.

## Governing Definition Object

`label_spec` is the deterministic definition object that governs label generation.

The label store executes that spec. It does not reinterpret it.

## Label Spec Responsibilities

`label_spec` must declare:
- the meaning of `as_of_ts`
- the anchor convention used for the label
- the anchor baseline rule
- required canonical bar fields
- label column definitions and types
- the horizon family and parameters
- the resolution policy
- any threshold, barrier, or class-mapping behavior
- incomplete-horizon behavior
- missing-input behavior, if label generation can encounter declared missing prerequisites
- deterministic rounding, clipping, and tie-breaking rules

## Observation Key And Row Grain

The observation key is:

`(ticker, timeframe, as_of_ts)`

Within a single `label_set`, at most one emitted row may exist for each observation key.

`as_of_ts` is the prediction anchor timestamp for the observation.

A valid `label_spec` may use values known at `as_of_ts` as the anchor baseline.

Any outcome-determining information beyond that anchor must come only from timestamps strictly after `as_of_ts`, according to the declared label semantics.

## Required Output Columns

### Control Columns

- `label_set_id`
- `ticker`
- `timeframe`
- `as_of_ts`
- `label_window_start_ts`
- `label_window_end_ts`
- `label_spec_id`
- `label_spec_version`

### Label Columns

Label columns must be materialized as flat columns declared by `label_spec`.

The primary row store must not use an opaque nested `label_values` blob.

### Optional Columns

Optional approved columns may include:
- `meta__*` fields declared by `label_spec`
- audit columns required for deterministic reconstruction

## Window And Resolution Contract

`label_window_start_ts` is the first timestamp after the anchor at which future outcome evaluation begins according to `label_spec`.

`label_window_end_ts` is the latest timestamp whose data were required to finalize the emitted label.

For fixed-horizon labels, `label_window_end_ts` is the fixed horizon end.

For event- or barrier-based labels, `label_window_end_ts` is the actual deterministic resolution timestamp, or the declared cutoff if no earlier resolution occurs.

This field is required so downstream dataset and split logic can enforce purge and embargo behavior without recomputing label windows.

## Boundary, Incomplete-Horizon, And Missing-Input Rules

Partition boundaries must not silently truncate future windows or alter label values.

The implementation must fetch enough lookahead data at partition edges to compute each declared label exactly as if the full parent series were scanned contiguously.

Incomplete-horizon and missing-input behavior must be deterministic and declared by `label_spec`.

Permitted behaviors may include:
- excluding rows whose future window cannot be resolved completely
- emitting rows with `null` in label columns when the spec explicitly allows that behavior
- explicitly failing when declared prerequisites cannot be satisfied

The label store must execute the declared policy exactly and record its effects in metadata.

Tail rows with insufficient future data must never receive silently truncated labels.

## Ordering And Materialization

Within each `(ticker, timeframe)` partition, rows must be ordered deterministically by `as_of_ts`.

The label store must materialize:
- row data
- a semantic manifest describing direct parents, governing spec, emitted columns, counts, exclusions, and semantic hashes
- runtime audit metadata sufficient to identify the materialization that produced the artifact

## Semantic Manifest Metadata

The semantic manifest for a `label_set` must include:

- `label_set_id`
- `label_spec_id`
- `label_spec_version`
- `canonical_bar_set_id`
- `timeframe`
- `label_column_list`
- `anchor_convention`
- `horizon_descriptor`
- `resolution_policy`
- `threshold_or_barrier_policy`
- `class_mapping_policy`
- `incomplete_horizon_policy`
- `missing_input_policy`
- `source_observation_count`
- `emitted_row_count`
- `excluded_row_count_total`
- `excluded_row_count_by_reason`
- `null_count_by_label`
- `content_hash`

These are semantic artifact fields.

They must be sufficient to reason about compatibility, lineage, and deterministic rebuild behavior.

## Runtime Audit Metadata

Runtime audit metadata may include:

- `code_version`
- `build_started_at`
- `build_completed_at`
- storage references
- environment or materialization references

Runtime audit metadata is useful for provenance, but it is not part of semantic artifact identity unless another contract explicitly says otherwise.

`content_hash` and deterministic typed-ID derivation must not depend on runtime-only fields.

## Invariants

- no observation key appears more than once within a `label_set`
- labels are deterministic for the same semantic parents, governing spec, and emitted rows
- outcome-determining information beyond the anchor comes only from timestamps strictly after `as_of_ts`
- `label_window_end_ts` is sufficient to identify the latest timestamp required to finalize the label
- partition boundaries do not change label results
- incomplete-horizon and missing-input outcomes are deterministic under the declared `label_spec`
- identical semantic parents, spec, and emitted rows reproduce the same semantic artifact identity
- `content_hash` is computed from a deterministic canonical serialization of emitted rows plus semantic manifest inputs only

## Failure Conditions

The build must fail, not silently coerce, when:
- duplicate parent rows make the observation key ambiguous
- required canonical bar fields are missing
- the parent timeframe is incompatible with `label_spec`
- label-window boundaries cannot be determined deterministically
- threshold, barrier, or resolution precedence required by `label_spec` is ambiguous
- the label spec cannot be executed deterministically
- the semantic manifest cannot be generated deterministically

## Retrieval Expectations

- retrieval is keyed by `label_set_id`
- rows are range-readable by `(ticker, timeframe, as_of_ts)`
- selected label columns are retrievable without deserializing a nested blob
- `label_window_start_ts` and `label_window_end_ts` are retrievable without recomputing label logic
- row data is directly joinable to dataset builds on `(ticker, timeframe, as_of_ts)`

## Test Targets

- fixed-horizon forward-return correctness
- threshold and classification correctness
- barrier or event-resolution correctness
- strict anchor and post-anchor window behavior
- label-window boundary correctness
- incomplete-horizon behavior under the declared `label_spec`
- missing-input policy behavior under the declared `label_spec`
- partition-boundary correctness
- deterministic rebuild and content-hash stability
- duplicate-key rejection

## Open Dependencies

This contract depends on final definitions from:
- `docs/20_contracts/canonical_bars.md`
- `docs/20_contracts/label_spec.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/typed_ids.md`
- `docs/20_contracts/lineage_registry.md`
- `docs/10_architecture/artifact_lineage.md`
