- status: active
- canonical_for: feature_spec_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Contract: Feature Spec

## Purpose

The `feature_spec` is the deterministic definition object that governs how a `feature_set` is computed from a `canonical_bar_set`.

It defines the semantic rules for turning canonical market-data rows into reusable, point-in-time-safe feature columns.

This spec exists so feature-generation behavior is explicit, versioned, repeatable, and separable from:

- the input market-data artifact
- execution attempts
- storage backend choices
- train-time transforms
- label generation
- dataset building
- model training, prediction, or simulation logic

## Non-Goals

The `feature_spec` does not:

- store computed feature rows
- record a feature-build execution attempt
- define dataset split behavior
- define training-time imputers, scalers, encoders, or learned transforms
- define label semantics
- depend on wall-clock runtime metadata
- depend on local filesystem paths or temporary storage locations

Materialized feature rows belong to `feature_set`.
Execution state belongs to the feature-build process described by the `feature_set` contract and lineage layer.

## Object Name

`feature_spec`

## Identity Class

`feature_spec` is a deterministic definition object.

If two feature specs have identical canonical semantic payloads, they must have the same `feature_spec_id`.

If any semantic feature-definition rule changes, a new `feature_spec_id` must be produced.

Operational metadata such as local paths, run timestamps, owner fields, or storage backend details must not affect identity.

## Consumed By

A feature spec is consumed by:

- `feature_set`

A `feature_set` is derived from exactly:

- one `canonical_bar_set`
- one `feature_spec`

A feature spec may be reused across many compatible canonical bar artifacts.

## Responsibilities

The feature spec must define all semantic rules required to answer these questions deterministically:

1. what one feature row means
2. what `as_of_ts` means for emitted features
3. which canonical-bar fields may be used as inputs
4. which feature columns are emitted and what their types are
5. which lookbacks, windows, prerequisites, or state rules apply
6. whether any resampling or aggregation is applied
7. how warmup and null behavior work
8. whether any cross-sectional logic is allowed and, if so, under what grouping rules
9. what rounding, clipping, tie-break, or ordering rules are required for deterministic output

If any of those questions cannot be answered deterministically from the spec plus the parent `canonical_bar_set`, the build must fail.

## Required Definition Fields

At minimum, the spec must define:

- `feature_spec_id`
- `feature_spec_version`
- `as_of_semantics`
- `anchor_convention`
- `required_canonical_fields`
- `compatible_timeframes` or an equivalent compatibility rule
- `feature_column_list`
- `feature_definitions`
- `window_definitions` or `none`
- `resampling_rules` or `none`
- `cross_sectional_policy`
- `warmup_policy`
- `null_policy`
- `rounding_policy`
- `tie_break_policy` or `none`
- `column_naming_policy`

Additional fields are allowed only if they change feature-generation semantics or are required to validate compatibility.

## Observation And Availability Contract

The spec must define what one output row means.

V1 expected row grain is:

`(ticker, timeframe, as_of_ts)`

The spec must define the semantic meaning of `as_of_ts` clearly enough that downstream consumers know exactly when the full feature vector is considered known.

At minimum, the spec must define:

- whether rows are anchored directly to canonical bar `ts`
- whether current-bar values are allowed as inputs
- whether any resampling changes the anchor timestamp
- how prerequisite history affects row availability

A valid feature spec must never require data from after `as_of_ts`.

If a declared feature definition would require future data, the spec is invalid.

## Input Field Contract

The spec must define which fields from `canonical_bar_set` are required.

This includes, where applicable:

- `open`
- `high`
- `low`
- `close`
- `volume`
- approved optional fields such as `vwap`, `trade_count`, or `open_interest`
- any required control fields such as `ticker`, `timeframe`, or `ts`

The spec must not rely on undeclared upstream fields.

If multiple feature definitions require different input fields, the combined required field set must still be explicit in the spec manifest.

## Feature Definition Contract

Each emitted feature column must have one explicit definition record.

At minimum, each feature definition must declare:

- `column_name`
- `output_type`
- `definition_family`
- `input_dependencies`
- `parameter_payload`
- `availability_rule`
- `null_behavior` or `inherit_global`
- `rounding_or_clipping_rule` or `none`

Examples of `definition_family` may include:

- direct transform
- rolling statistic
- ratio or spread
- stateful recursive feature
- resampled aggregate
- cross-sectional rank or normalization
- other deterministic transform family

Feature definitions may depend on canonical inputs and, if the project allows it, explicitly declared intermediate feature dependencies.

If intermediate feature dependencies are allowed, the dependency graph must be explicit and acyclic.

## Window Contract

If a feature uses historical context, the spec must define that context explicitly.

Supported window styles may include:

- bar-count windows
- elapsed-time windows
- cumulative-from-start or stateful-recursive windows

For each windowed feature, the spec must define:

- the window family
- the window size or horizon
- whether the current bar is included
- the minimum history required for a non-null value
- any boundary initialization rule

The spec must not rely on implicit library defaults for rolling or state initialization when those defaults could vary across environments.

## Resampling And Aggregation Contract

If the spec uses resampled or aggregated inputs, it must define:

- source timeframe expectations
- target aggregation rule
- timestamp anchoring rule for the aggregated output
- how partial or incomplete aggregation windows are handled

All contributing source observations used in an emitted row must be point-in-time valid at or before that row’s `as_of_ts`.

Resampling must never introduce future leakage.

## Cross-Sectional Contract

Cross-sectional logic is optional, not assumed.

If the spec permits cross-sectional features, it must define:

- the grouping key or universe rule
- which peer rows are considered eligible at a given `as_of_ts`
- how missing peers are handled
- deterministic ordering and tie-break rules
- how groups with insufficient peers are treated

Cross-sectional features must use only peer data that is point-in-time valid at or before the target row’s `as_of_ts`.

If the grouping or universe rule cannot be resolved deterministically, the feature build must fail.

## Warmup And Null Contract

The spec must define global warmup and null policy, with optional per-feature overrides.

At minimum, the spec must state whether:

- rows are emitted during warmup with null feature values
- rows are excluded when required history is missing
- nulls may appear because of missing upstream optional fields
- forward-fill, backfill, or interpolation is ever allowed

V1 expectation is conservative:

- missing prerequisite history should normally produce null feature values or deterministic row exclusion according to the declared policy
- forward-fill, backfill, or interpolation is not allowed unless explicitly part of the feature definition itself

The spec must not leave null behavior to downstream guesswork.

## Rounding, Clipping, And Determinism Contract

The spec must define any deterministic post-computation rules required to make outputs stable.

This includes, where applicable:

- decimal rounding mode
- precision limits
- clipping bounds
- tie-break rules for ranking-based features
- ordering rules for group operations
- explicit handling of zero denominators or invalid transforms

The spec must not rely on unstable floating-point display defaults or environment-dependent ordering.

## Column Naming Contract

The spec must define stable logical feature names.

At minimum:

- each `column_name` must be unique within the spec
- column names must be stable across reruns of the same semantic spec
- names must not depend on storage paths, run timestamps, or execution IDs
- names should be safe for downstream materialization and dataset assembly

If the project applies downstream namespaces such as `f__` during dataset materialization, that does not replace the logical column names defined here.

## Compatibility Contract

The spec must declare compatibility requirements for parent `canonical_bar_set` artifacts.

At minimum, compatibility must cover:

- timeframe expectations
- required canonical fields
- required point-in-time semantics for canonical timestamps
- any required price-basis assumptions
- any required optional canonical columns

If a `canonical_bar_set` does not satisfy the declared compatibility rules, the feature build must fail.

## Manifest And Serialization Contract

The spec must be serializable into one canonical semantic manifest for:

- `feature_spec_id` derivation
- compatibility checks
- audit and review

That canonical manifest must include:

- all required definition fields
- every emitted feature definition
- every declared dependency, window, resampling, and null-policy rule
- any deterministic ordering needed to make semantic equality unambiguous

The manifest must exclude non-semantic runtime noise such as:

- local file paths
- temporary storage locations
- wall-clock execution timestamps
- mutable status fields
- storage backend details

## Invariants

- one `feature_spec` defines one deterministic semantic feature recipe
- the spec fully defines `as_of_ts` meaning for emitted rows
- no declared feature may require data after `as_of_ts`
- required upstream fields are explicit
- emitted column names are unique and stable
- window, warmup, null, and cross-sectional behavior are explicit
- deterministic ordering rules are defined wherever peer-order or ranking could matter
- semantically identical spec manifests reproduce the same `feature_spec_id`

## Failure Conditions

The spec is invalid, and feature generation must fail, when:

- `as_of_ts` meaning is ambiguous
- a feature definition requires future data
- required upstream fields are not declared
- two feature definitions emit the same column name
- window or aggregation rules are ambiguous
- cross-sectional grouping is declared but cannot be resolved deterministically
- null or warmup behavior is left implicit where it affects output semantics
- the semantic manifest cannot be canonically serialized

## Retrieval Expectations

The system must support:

- direct lookup by `feature_spec_id`
- retrieval of the full semantic manifest without loading feature rows
- compatibility checking against a candidate `canonical_bar_set`
- enumeration of emitted feature columns and required upstream fields

## Test Targets

At minimum, tests should assert:

- deterministic `feature_spec_id` stability on identical semantic payloads
- ID change when feature semantics change
- failure when a definition would require future data
- failure on duplicate output column names
- stable canonical serialization ordering
- stable enumeration of required upstream fields
- stable window and null-policy manifest contents
- deterministic cross-sectional ordering metadata when such logic is enabled

## Open Dependencies

This contract should remain aligned with:

- `docs/20_contracts/canonical_bars.md`
- `docs/20_contracts/feature_store.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
