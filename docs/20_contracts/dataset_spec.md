- status: active
- canonical_for: dataset_spec_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Contract: Dataset Spec

## Purpose

`dataset_spec` is the deterministic definition object that governs how compatible `feature_set` and `label_set` artifacts are selected, filtered, aligned, and materialized into a supervised-learning `dataset_build`.

It defines the semantic shape of the dataset row before any training-time transforms or model-fitting logic occur.

## Non-Goals

`dataset_spec` does not:
- generate features
- generate labels
- assign concrete split membership windows by itself
- fit imputers, scalers, encoders, or other train-only transforms
- execute training, inference, or simulation logic
- define portfolio rules or evaluation metrics

Concrete split assignment is performed by the separate `split_config` parent applied by the dataset builder.

## Definition Name

`dataset_spec`

## Definition Role

A `dataset_spec` is a reusable semantic definition.

Its job is to answer all of the following:
- which feature columns are included
- which label columns are included
- which control columns must be preserved
- which rows are eligible for emission
- how nulls are handled
- how output columns are named
- which optional dataset-level columns are allowed
- what ordering rule governs emitted rows
- what classes of split configurations are compatible with this dataset shape

## Required Semantic Inputs

A valid `dataset_spec` must declare:
- dataset purpose or task family
- feature column selection rule
- label column selection rule
- required control-column set
- optional passthrough-column policy
- row universe selector
- row filter rules
- null-handling policy
- row-eligibility policy
- duplicate-key policy
- output column naming policy
- deterministic ordering rule
- split compatibility requirements
- optional `sample_weight` source rule or `none`
- optional `group_id` source rule or `none`

If any of these are ambiguous, the spec is invalid.

## Dataset Purpose And Task Family

The spec must declare the intended supervised-learning task family, such as:
- regression
- binary classification
- multiclass classification
- ranking
- multi-target supervised prediction

The task family does not constrain model choice directly, but it constrains label selection and compatibility expectations for downstream training specs.

## Feature Selection Contract

The spec must declare exactly how feature columns are selected from the parent `feature_set`.

Supported selection styles may include:
- explicit allowlist
- deterministic namespace/prefix rule
- deterministic pattern rule with explicit include/exclude precedence

Selection must be deterministic and reproducible.

The spec must not rely on vague instructions such as “all useful features” or “latest feature set columns.”

Selected feature columns are materialized into the dataset row as flat output columns under the dataset-builder naming policy.

## Label Selection Contract

The spec must declare exactly how label columns are selected from the parent `label_set`.

Selection must be deterministic and must identify:
- the supervised target columns
- any auxiliary label-derived audit columns that are allowed through
- whether multi-target output is permitted

The spec must not allow hidden label columns to leak into the emitted dataset row without explicit declaration.

## Required Control Columns

Every emitted dataset row must preserve the control columns needed for lineage and downstream joins.

At minimum, the spec must require preservation of:
- `ticker`
- `timeframe`
- `as_of_ts`

The dataset builder contract defines the full emitted control set for `dataset_build`.

The spec may require additional control or audit columns, but those must be explicitly named.

## Optional Passthrough Columns

The spec may allow additional columns beyond core controls, features, and labels, such as:
- approved `meta__*` fields
- upstream audit fields needed for grouping or weighting
- explicit auxiliary columns required for downstream evaluation

Passthrough behavior must be explicit.

No upstream column may pass through merely because it exists.

## Universe And Row Filter Contract

The spec must declare which observation rows are in scope before split assignment.

This includes:
- ticker-universe rules
- timeframe compatibility requirements
- optional date-range restrictions
- optional session or calendar restrictions
- optional asset-class restrictions
- any deterministic row filters based on available control or audit columns

Universe and filter rules must be point-in-time-safe and must not depend on future label outcomes.

## Null-Handling Policy

The spec must declare how null-bearing rows are handled.

At minimum, it must specify:
- whether required feature columns may contain nulls
- whether required label columns may contain nulls
- whether optional passthrough columns may contain nulls
- whether rows with nulls are excluded, partially retained, or permitted unchanged

Null handling must be deterministic and auditable.

If different column classes use different null rules, the spec must say so explicitly.

## Row-Eligibility Policy

The spec must declare all conditions that make a joined observation eligible for emission.

Typical eligibility conditions may include:
- required feature columns present under the null policy
- required label columns present under the null policy
- no duplicate joined observation key
- observation falls inside the declared universe/filter policy
- any approved auxiliary rules required by the task family

Eligibility must be evaluated without reference to downstream training outcomes.

## Duplicate-Key Policy

The spec must declare the expected duplicate behavior at dataset-row grain.

V1 expected policy is:
- duplicate joined observation keys are not allowed
- ambiguity at row grain causes build failure rather than silent collapse

If a future dataset family needs alternate duplicate behavior, that behavior must be explicitly added to the contract.

## Output Column Naming Policy

The spec must declare how selected upstream columns map into emitted dataset columns.

V1 expectations are:
- selected feature columns materialize as flat `f__*` columns
- selected label columns materialize as flat `y__*` columns
- control columns keep their declared control names
- optional metadata columns use approved explicit namespaces

The spec must define collision behavior.

Column collisions must fail deterministically unless an explicit deterministic renaming rule exists.

## Ordering Rule

The spec must declare the deterministic row ordering rule expected from the dataset build.

V1 expected ordering is compatible with the dataset-builder contract:
1. `as_of_ts`
2. `ticker`

If additional ordering keys are required, they must be declared explicitly and remain deterministic.

## Split Compatibility Contract

A `dataset_spec` does not itself assign split windows. That responsibility belongs to the separate `split_config` parent.

However, the spec must declare the class of split configurations it is compatible with.

At minimum, it must state:
- that only time-aware split configurations are valid
- whether purge/embargo-capable split configs are required for the selected labels
- whether multi-fold evaluation is allowed or required
- whether single-holdout configurations are allowed

A spec may optionally point to a recommended default `split_config_id`, but the actual build must still record a separate applied `split_config_id`.

## Weighting And Grouping Fields

If the spec supports weighting or grouped evaluation, it must declare:
- the source of `sample_weight`, or `none`
- the source of `group_id`, or `none`

These fields must come from explicit upstream columns or deterministic derived row metadata.

They must not be invented later without being part of the spec.

## Compatibility Requirements For Parent Artifacts

A `dataset_spec` is valid only for feature and label parents that satisfy all declared compatibility rules.

At minimum, compatible parents must:
- share the same observation key semantics
- share compatible `ticker` identifiers
- share the same `timeframe`
- expose the columns referenced by the spec
- satisfy any declared lineage or price-basis compatibility requirements

The spec may impose additional compatibility rules, but those rules must be deterministic and inspectable from parent manifests.

## Required Metadata

A `dataset_spec` definition must expose at minimum:
- `dataset_spec_id`
- `dataset_spec_version`
- `task_family`
- `feature_selection_rule`
- `label_selection_rule`
- `required_control_columns`
- `passthrough_column_policy`
- `row_universe_rule`
- `row_filter_rule_set`
- `null_policy`
- `row_eligibility_policy`
- `duplicate_key_policy`
- `output_column_naming_policy`
- `ordering_rule`
- `split_compatibility_policy`
- `sample_weight_rule` or `none`
- `group_id_rule` or `none`
- `content_hash`

`content_hash` must be computed from the canonical semantic payload of the spec.

Runtime editing metadata such as local paths, authorship notes, or wall-clock file timestamps must not influence deterministic identity.

## Invariants

- the spec is deterministic for the same semantic payload
- feature selection is explicit and reproducible
- label selection is explicit and reproducible
- no emitted dataset row shape depends on hidden upstream columns
- universe and filter rules are point-in-time-safe
- null handling is explicit
- duplicate-row behavior is explicit
- split compatibility requirements are explicit
- output column naming is deterministic
- the same semantic payload reproduces the same `dataset_spec_id`

## Failure Conditions

A `dataset_spec` is invalid and must fail validation when:
- feature selection is ambiguous
- label selection is ambiguous
- required control columns are not declared
- null policy is incomplete or contradictory
- split compatibility policy is missing
- output naming policy can produce unresolved collisions
- duplicate-key policy is undefined
- row filter rules depend on future-outcome information
- deterministic canonical serialization cannot be produced

## Retrieval Expectations

The system must support retrieval of a `dataset_spec` by `dataset_spec_id` without requiring dataset payload access.

Consumers must be able to inspect from the spec alone:
- selected feature semantics
- selected label semantics
- row filter and null policy
- split compatibility requirements
- emitted column naming rules

## Test Targets

At minimum, tests should assert:
- deterministic ID stability for identical semantic payloads
- failure on ambiguous feature selection
- failure on ambiguous label selection
- failure on unresolved output column collisions
- failure on missing split compatibility policy
- stability of null-policy serialization
- stability of ordering-rule serialization
- stability of weight/group rule serialization

## Open Dependencies

This contract depends on final definitions from:
- `docs/20_contracts/feature_spec.md`
- `docs/20_contracts/label_spec.md`
- `docs/20_contracts/feature_store.md`
- `docs/20_contracts/label_store.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/split_config.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
