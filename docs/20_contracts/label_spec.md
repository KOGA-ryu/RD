- status: active
- canonical_for: label_spec_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Contract: Label Spec

## Purpose

The `label_spec` is the deterministic definition object that governs how a `label_set` is computed from a `canonical_bar_set`.

It defines the semantic rules for turning canonical market-data rows into reusable, point-in-time-safe supervised target columns.

This spec exists so label-generation behavior is explicit, versioned, repeatable, and separable from:

- the input market-data artifact
- execution attempts
- storage backend choices
- feature generation
- dataset building
- train-time transforms
- model training, prediction, or simulation logic

## Non-Goals

The `label_spec` does not:

- store computed label rows
- record a label-build execution attempt
- define dataset split behavior
- define train-time thresholds, portfolio rules, or decision rules
- define feature semantics
- depend on wall-clock runtime metadata
- depend on local filesystem paths or temporary storage locations

Materialized label rows belong to `label_set`.
Execution state belongs to the label-build process described by the `label_set` contract and lineage layer.

## Object Name

`label_spec`

## Identity Class

`label_spec` is a deterministic definition object.

If two label specs have identical canonical semantic payloads, they must have the same `label_spec_id`.

If any semantic label-definition rule changes, a new `label_spec_id` must be produced.

Operational metadata such as local paths, run timestamps, owner fields, or storage backend details must not affect identity.

## Consumed By

A label spec is consumed by:

- `label_set`

A `label_set` is derived from exactly:

- one `canonical_bar_set`
- one `label_spec`

A label spec may be reused across many compatible canonical bar artifacts.

## Responsibilities

The label spec must define all semantic rules required to answer these questions deterministically:

1. what one label row means
2. what `as_of_ts` means for emitted labels
3. which canonical-bar fields may be used as anchor inputs
4. which future observations may be used to resolve the label
5. which label columns are emitted and what their types are
6. which horizon family, resolution rule, or barrier rule applies
7. when `label_window_start_ts` begins and how `label_window_end_ts` is determined
8. how incomplete future windows are handled
9. how thresholds, class mappings, ties, rounding, and clipping are resolved deterministically

If any of those questions cannot be answered deterministically from the spec plus the parent `canonical_bar_set`, the label build must fail.

## Required Definition Fields

At minimum, the spec must define:

- `label_spec_id`
- `label_spec_version`
- `as_of_semantics`
- `anchor_convention`
- `anchor_baseline_rule`
- `required_canonical_fields`
- `compatible_timeframes` or an equivalent compatibility rule
- `label_column_list`
- `label_definitions`
- `horizon_family`
- `horizon_parameters` or `none`
- `resolution_policy`
- `threshold_or_barrier_policy` or `none`
- `class_mapping_policy` or `none`
- `incomplete_horizon_policy`
- `rounding_policy`
- `tie_break_policy` or `none`
- `column_naming_policy`

Additional fields are allowed only if they change label-generation semantics or are required to validate compatibility.

## Observation And Anchor Contract

The spec must define what one output row means.

V1 expected row grain is:

`(ticker, timeframe, as_of_ts)`

The spec must define the semantic meaning of `as_of_ts` clearly enough that downstream consumers know exactly when the prediction anchor occurs.

At minimum, the spec must define:

- whether rows are anchored directly to canonical bar `ts`
- whether current-bar values at `as_of_ts` may be used as the anchor baseline
- which fields define the anchor baseline
- whether label resolution begins strictly after `as_of_ts`
- how the latest required future timestamp is determined

A valid label spec may use values known at `as_of_ts` as the anchor baseline.

Any outcome-determining information beyond that anchor must come only from timestamps strictly after `as_of_ts`, according to the declared label semantics.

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

If multiple label definitions require different input fields, the combined required field set must still be explicit in the spec manifest.

## Label Definition Contract

Each emitted label column must have one explicit definition record.

At minimum, each label definition must declare:

- `column_name`
- `output_type`
- `definition_family`
- `anchor_dependencies`
- `future_dependencies`
- `parameter_payload`
- `resolution_rule`
- `incomplete_horizon_behavior`
- `rounding_or_class_mapping_rule` or `none`

Examples of `definition_family` may include:

- fixed-horizon forward return
- fixed-horizon class label
- thresholded forward outcome
- barrier or triple-barrier outcome
- event-resolution outcome
- future aggregate statistic
- other deterministic future-outcome family

Label definitions may depend on canonical inputs at the anchor plus future observations allowed by the declared resolution rule.

The dependency graph for label definitions must be explicit and acyclic if intermediate label dependencies are ever allowed.

## Horizon And Resolution Contract

The spec must define the future-resolution family explicitly.

Supported horizon styles may include:

- fixed bar-count horizon
- fixed elapsed-time horizon
- barrier or event-based horizon with maximum cutoff
- other deterministic forward-resolution rule

For each label definition, the spec must define:

- the horizon family
- the horizon size, barrier payload, or event condition
- whether the first eligible future observation begins immediately after `as_of_ts`
- the maximum horizon cutoff, if any
- what condition finalizes the label
- how `label_window_end_ts` is determined

The spec must not rely on implicit library defaults for window stepping, event evaluation, or barrier resolution when those defaults could vary across environments.

## Label Window Contract

The spec must define how downstream consumers can reason about forward windows.

At minimum:

- `label_window_start_ts` must correspond to the first timestamp after the anchor at which future outcome evaluation begins
- `label_window_end_ts` must correspond to the latest timestamp required to finalize the label
- for fixed-horizon labels, `label_window_end_ts` is the fixed horizon end
- for event- or barrier-based labels, `label_window_end_ts` is the actual deterministic resolution timestamp, or the declared cutoff if no earlier resolution occurs

These rules must be explicit so dataset splitting, purge behavior, and embargo behavior can be enforced without recomputing label semantics ad hoc.

## Threshold, Barrier, And Class Mapping Contract

If the spec uses thresholds, barriers, or class labels, it must define:

- threshold values or barrier construction rules
- comparison operators
- ordering of barrier checks when more than one event could resolve the label
- tie-break behavior when multiple resolution conditions occur on the same effective step
- mapping from numeric outcome to class label, if applicable

The spec must not leave threshold direction, class binning, or barrier precedence implicit.

## Incomplete Horizon Contract

The spec must define what happens when the future horizon cannot be fully observed.

At minimum, it must state whether:

- incomplete rows are excluded
- incomplete rows emit null labels
- incomplete rows are handled by another explicit deterministic rule

V1 expectation is conservative:

- incomplete future windows should normally be excluded rather than silently truncated

The spec must not allow partial future information to masquerade as a complete label.

## Rounding, Clipping, And Determinism Contract

The spec must define any deterministic post-computation rules required to make outputs stable.

This includes, where applicable:

- decimal rounding mode
- precision limits
- clipping bounds
- tie-break rules for thresholded or barrier-based outcomes
- ordering rules for event evaluation
- explicit handling of zero denominators or invalid baseline values

The spec must not rely on unstable floating-point display defaults or environment-dependent ordering.

## Column Naming Contract

The spec must define stable logical label names.

At minimum:

- each `column_name` must be unique within the spec
- column names must be stable across reruns of the same semantic spec
- names must not depend on storage paths, run timestamps, or execution IDs
- names should be safe for downstream materialization and dataset assembly

If the project applies downstream namespaces such as `y__` during dataset materialization, that does not replace the logical column names defined here.

## Compatibility Contract

The spec must declare compatibility requirements for parent `canonical_bar_set` artifacts.

At minimum, compatibility must cover:

- timeframe expectations
- required canonical fields
- required point-in-time semantics for canonical timestamps
- any required price-basis assumptions
- any required optional canonical columns

If a `canonical_bar_set` does not satisfy the declared compatibility rules, the label build must fail.

## Manifest And Serialization Contract

The spec must be serializable into one canonical semantic manifest for:

- `label_spec_id` derivation
- compatibility checks
- audit and review

That canonical manifest must include:

- all required definition fields
- every emitted label definition
- every declared horizon, barrier, threshold, and incomplete-horizon rule
- any deterministic ordering needed to make semantic equality unambiguous

The manifest must exclude non-semantic runtime noise such as:

- local file paths
- temporary storage locations
- wall-clock execution timestamps
- mutable status fields
- storage backend details

## Invariants

- one `label_spec` defines one deterministic semantic label recipe
- the spec fully defines `as_of_ts` meaning for emitted rows
- anchor-baseline inputs at `as_of_ts` are explicit
- any outcome-determining future information comes only from after `as_of_ts`
- required upstream fields are explicit
- emitted column names are unique and stable
- horizon, barrier, threshold, and incomplete-window behavior are explicit
- deterministic ordering rules are defined wherever multiple future outcomes could resolve the label
- semantically identical spec manifests reproduce the same `label_spec_id`

## Failure Conditions

The spec is invalid, and label generation must fail, when:

- `as_of_ts` meaning is ambiguous
- anchor-baseline rules are ambiguous
- a label definition requires undeclared future behavior
- required upstream fields are not declared
- two label definitions emit the same column name
- horizon or resolution rules are ambiguous
- threshold, barrier, or class-mapping behavior is left implicit where it affects output semantics
- incomplete-horizon behavior is left implicit
- the semantic manifest cannot be canonically serialized

## Retrieval Expectations

The system must support:

- direct lookup by `label_spec_id`
- retrieval of the full semantic manifest without loading label rows
- compatibility checking against a candidate `canonical_bar_set`
- enumeration of emitted label columns and required upstream fields

## Test Targets

At minimum, tests should assert:

- deterministic `label_spec_id` stability on identical semantic payloads
- ID change when label semantics change
- failure when a definition leaves future resolution ambiguous
- failure on duplicate output column names
- stable canonical serialization ordering
- stable enumeration of required upstream fields
- stable horizon and incomplete-horizon manifest contents
- deterministic threshold, barrier, and class-mapping metadata when such logic is enabled

## Open Dependencies

This contract should remain aligned with:

- `docs/20_contracts/canonical_bars.md`
- `docs/20_contracts/label_store.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
