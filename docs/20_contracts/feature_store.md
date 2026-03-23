- status: active
- canonical_for: feature_store_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Contract: Feature Store

## Purpose

The feature store materializes versioned, point-in-time-safe feature artifacts from canonical bars so downstream dataset builds, prediction inputs, and audits can consume reusable feature rows without recomputing rolling or transformation logic.

## Non-Goals

The feature store does not:
- generate labels
- assign dataset splits
- fit train-only transforms such as scalers, imputers, or encoders
- run training, inference, or simulation logic
- reinterpret missing-input or warmup policy beyond what is declared by `feature_spec`

Train-time transforms that depend on train-only statistics belong to the training layer, not the feature store.

## Artifact Name

`feature_set`

## Parent Artifacts

A `feature_set` is derived from exactly:
- one `canonical_bar_set`
- one `feature_spec`

The parent `canonical_bar_set` must be compatible with the declared `feature_spec`.

If compatibility cannot be established deterministically, the build must fail.

## Governing Definition Object

`feature_spec` is the deterministic definition object that governs feature generation.

The feature store executes that spec. It does not reinterpret it.

## Feature Spec Responsibilities

`feature_spec` must declare:
- the meaning of `as_of_ts`
- the anchor convention used for feature availability
- required canonical bar fields
- feature window definitions, including whether each window is bar-count-based, time-range-based, or event-based
- output feature columns and types
- any deterministic resampling or aggregation rules
- any deterministic cross-sectional computation rules
- warmup behavior
- missing-input behavior
- deterministic rounding and tie-breaking rules

If the feature spec uses cross-sectional operations, all contributing inputs must be point-in-time valid at or before `as_of_ts`.

## Observation Key And Row Grain

The observation key is:

`(ticker, timeframe, as_of_ts)`

Within a single `feature_set`, at most one emitted row may exist for each observation key.

`as_of_ts` is the timestamp at which the full emitted feature vector is considered known and a prediction could have been made.

Feature values may use parent information known at `as_of_ts` and earlier. They must never use parent data from after `as_of_ts`.

## Required Output Columns

### Control Columns

- `feature_set_id`
- `ticker`
- `timeframe`
- `as_of_ts`
- `feature_window_start_ts`
- `feature_window_end_ts`
- `feature_spec_id`
- `feature_spec_version`

### Feature Columns

Feature columns must be materialized as flat columns declared by `feature_spec`.

The primary row store must not use an opaque nested `feature_values` blob.

### Optional Columns

Optional approved columns may include:
- `meta__*` fields declared by `feature_spec`
- audit columns required for deterministic reconstruction

## Window And Availability Contract

`feature_window_start_ts` is the earliest parent timestamp required by any emitted feature column on the row.

`feature_window_end_ts` is the latest parent timestamp used to compute the row and must satisfy:

`feature_window_end_ts <= as_of_ts`

If different feature columns use different lookbacks, `feature_window_start_ts` must cover the earliest dependency among them.

For current-bar-only features, `feature_window_start_ts` and `feature_window_end_ts` may both equal `as_of_ts`.

If the spec uses resampled or aggregated inputs, the resulting row is still anchored by the timestamp at which the full feature vector becomes known.

## Boundary, Warmup, And Missing-Input Rules

Partition boundaries must not silently shorten lookbacks or alter feature values.

The implementation must fetch enough prior history at partition edges to compute each declared feature exactly as if the full parent series were scanned contiguously.

Warmup and missing-input behavior must be deterministic and declared by `feature_spec`.

Permitted behaviors may include:
- emitting rows with `null` in feature columns whose prerequisites are unavailable
- excluding rows whose prerequisites are unavailable
- explicitly failing when declared prerequisites cannot be satisfied

The feature store must execute the declared policy exactly and record its effects in metadata.

The store must not forward-fill, backfill, or interpolate unless `feature_spec` explicitly defines that behavior as part of the feature computation itself.

## Ordering And Materialization

Within each `(ticker, timeframe)` partition, rows must be ordered deterministically by `as_of_ts`.

The feature store must materialize:
- row data
- a semantic manifest describing direct parents, governing spec, emitted columns, counts, exclusions, and semantic hashes
- runtime audit metadata sufficient to identify the materialization that produced the artifact

## Semantic Manifest Metadata

The semantic manifest for a `feature_set` must include:

- `feature_set_id`
- `feature_spec_id`
- `feature_spec_version`
- `canonical_bar_set_id`
- `timeframe`
- `feature_column_list`
- `anchor_convention`
- `window_descriptor`
- `warmup_policy`
- `missing_input_policy`
- `source_observation_count`
- `emitted_row_count`
- `excluded_row_count_total`
- `excluded_row_count_by_reason`
- `null_count_by_feature`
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

- no observation key appears more than once within a `feature_set`
- no emitted feature value depends on parent data after `as_of_ts`
- `feature_window_end_ts` is always less than or equal to `as_of_ts`
- partition boundaries do not change feature results
- row ordering is deterministic
- warmup and missing-input outcomes are deterministic under the declared `feature_spec`
- identical semantic parents, spec, and emitted rows reproduce the same semantic artifact identity
- `content_hash` is computed from a deterministic canonical serialization of emitted rows plus semantic manifest inputs only

## Failure Conditions

The build must fail, not silently coerce, when:
- duplicate parent rows make the observation key ambiguous
- required canonical bar fields are missing
- the parent timeframe is incompatible with `feature_spec`
- the spec requires future data
- the spec requires train-only global fitting behavior
- the feature spec cannot be executed deterministically
- the semantic manifest cannot be generated deterministically

## Retrieval Expectations

- retrieval is keyed by `feature_set_id`
- rows are range-readable by `(ticker, timeframe, as_of_ts)`
- selected feature columns are retrievable without deserializing a nested blob
- `as_of_ts`, `feature_window_start_ts`, and `feature_window_end_ts` are retrievable for audit without recomputing features
- row data is directly joinable to dataset builds on `(ticker, timeframe, as_of_ts)`

## Test Targets

- rolling-window correctness on fixed fixtures
- leakage safety around current-row and future-row boundaries
- warmup behavior under the declared `feature_spec`
- missing-input policy behavior under the declared `feature_spec`
- partition-boundary correctness for long lookbacks
- deterministic rebuild and content-hash stability
- duplicate-key rejection
- retrieval correctness by `feature_set_id` and time range
- point-in-time safety for cross-sectional features, if supported by the spec

## Open Dependencies

This contract depends on final definitions from:
- `docs/20_contracts/canonical_bars.md`
- `docs/20_contracts/feature_spec.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/typed_ids.md`
- `docs/20_contracts/lineage_registry.md`
- `docs/10_architecture/artifact_lineage.md`
