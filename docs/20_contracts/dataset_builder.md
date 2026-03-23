- status: active
- canonical_for: dataset_builder_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Contract: Dataset Builder

## Purpose

The dataset builder materializes leakage-safe supervised-learning datasets by joining one compatible feature set and one compatible label set on a point-in-time observation key, applying deterministic dataset-selection rules, assigning deterministic time-aware fold memberships, and writing a reproducible `dataset_build` artifact.

## Non-Goals

The dataset builder does not:
- compute features
- compute labels
- fit scalers, imputers, encoders, or other train-only transforms
- perform randomized split assignment
- run training, inference, or simulation logic
- reinterpret feature, label, or split semantics outside the declared specs/config

Train-time transforms that depend on train-only statistics belong to the training layer, not the dataset builder.

## Artifact Name

`dataset_build`

## Artifact Identity And Runtime Boundary

`dataset_build` is a deterministic data artifact, not an execution-scoped run record.

Equivalent rebuilds with the same:
- parent artifact IDs
- deterministic definition/config IDs
- row payload
- fold-membership payload

must reproduce the same `dataset_build_id`.

If runtime audit material is needed later, it should be added through a separate execution record rather than by making runtime timestamps part of artifact identity.

## Parent Artifacts And Definition Objects

A dataset build is derived from exactly:
- one `feature_set`
- one `label_set`
- one `dataset_spec`
- one `split_config`

The referenced `feature_set` and `label_set` must:
- use the same `timeframe`
- use compatible ticker identifiers
- use compatible `as_of_ts` semantics
- share the same `canonical_bar_set_id`, unless `dataset_spec` declares an explicit compatibility rule and the registry can prove it

If parent lineage is incompatible, the build must fail.

## Dataset Spec Responsibilities

`dataset_spec` must declare:
- selected feature columns
- selected label columns
- any deterministic output aliases
- universe and row-filter rules
- null handling policy
- row eligibility policy
- optional `sample_weight` policy
- optional `group_id` policy
- deterministic row ordering rule
- any explicit parent-compatibility exceptions allowed by design

The dataset builder executes the spec. It does not reinterpret it.

## Split Config Responsibilities

`split_config` must declare:
- strategy family
- fold definitions
- split windows within each fold
- permitted split names
- purge policy, if any
- embargo policy, if any
- fold-ordering rule
- deterministic membership assignment behavior

The dataset builder executes the split config. It does not invent fallback split behavior.

## Observation Key And Row Grain

The candidate observation key is:

`(ticker, timeframe, as_of_ts)`

Within a single `dataset_build`, at most one primary row may exist for each candidate observation key.

`observation_id` is the deterministic row-level ID for that primary row, as defined by the typed-ID contract.

`as_of_ts` is the timestamp at which the full feature vector is considered known and a prediction could have been made.

All feature values in the row must be point-in-time valid at or before `as_of_ts`.

Label rows may use anchor terms known at `as_of_ts` if the label contract explicitly allows them. Any outcome-determining information beyond the anchor must come from after `as_of_ts`, according to the label contract.

## Join And Candidate-Row Contract

V1 join mode is strict inner join on:

`(ticker, timeframe, as_of_ts)`

A candidate row exists only when:
- a feature row exists for the observation key
- a label row exists for the observation key
- the selected feature columns exist
- the selected label columns exist
- the row satisfies the configured null and eligibility policy

Rows missing either parent are excluded and counted explicitly in build metadata.

Duplicate parent rows for the same observation key are a build failure, not an exclusion.

## Materialization Model

A `dataset_build` must materialize two durable payload components:

1. primary row data  
2. fold-membership data  

### Primary row data

Primary row data contains each retained observation exactly once.

It holds:
- row identity
- selected feature columns
- selected label columns
- row-level audit fields

### Fold-membership data

Fold-membership data maps retained observations to one or more fold/split memberships.

This is required because multi-fold builds are first-class and the same retained observation may legitimately participate in multiple folds.

The builder must not duplicate full feature/label rows per fold simply to encode split membership.

## Required Primary Row Columns

### Control Columns

- `dataset_build_id`
- `observation_id`
- `ticker`
- `timeframe`
- `as_of_ts`
- `label_window_start_ts`
- `label_window_end_ts`

### Feature Columns

Selected feature columns must be materialized as flat columns prefixed:

`f__`

### Label Columns

Selected label columns must be materialized as flat columns prefixed:

`y__`

### Optional Columns

Optional approved columns may include:
- `sample_weight`
- `group_id`
- `meta__*` fields declared by `dataset_spec`

The primary row store must not use opaque nested `feature_values` or `label_values` blobs.

If output aliases or prefixes would create duplicate column names, the build must fail.

## Required Fold-Membership Columns

Fold-membership data must include:

- `dataset_build_id`
- `observation_id`
- `fold_id`
- `split_name`
- `ticker`
- `timeframe`
- `as_of_ts`

This denormalized identity surface is required so fold-range retrieval does not need to reconstruct row identity by scanning the full row store first.

## Split And Membership Contract

Split assignment is deterministic and time-aware only.

Permitted strategy families are defined by `split_config`. Supported families may include:
- single holdout
- anchored walk-forward
- rolling walk-forward

For single-holdout builds, there is one fold, typically `fold_000`.

Within one fold:
- an observation may belong to at most one `split_name`
- `split_name` must be one of `{train, validation, test}` unless the split contract is extended explicitly elsewhere

Across multiple folds:
- the same `observation_id` may appear in multiple fold memberships
- this is not a duplicate row
- this is valid multi-fold participation

If the label contract introduces forward windows that can overlap split boundaries, `split_config` must support purge and/or embargo rules.

Purge and embargo are applied at the fold-membership layer, not by duplicating or mutating primary rows.

If a retained primary row receives zero surviving fold memberships after split rules, purge, and embargo are applied, it must be excluded from the final artifact and counted explicitly.

## Eligibility Rules

A primary row is eligible only if:
- parent feature and label rows exist for the observation key
- no duplicate parent rows exist for the observation key
- all required feature columns satisfy the null policy
- all required label columns satisfy the null policy
- the label horizon is fully observed
- the row passes universe and row-filter rules

A fold membership is eligible only if:
- the primary row exists
- the observation falls inside a valid fold/split window
- the observation survives any purge or embargo policy for that fold
- the split assignment is unambiguous

## Ordering And Materialization

Primary row data must be sorted deterministically by:
1. `as_of_ts`
2. `ticker`

Fold-membership data must be sorted deterministically by:
1. `fold_id`
2. `split_name`
3. `as_of_ts`
4. `ticker`
5. `observation_id`

The builder must materialize:
- primary row data
- fold-membership data
- a semantic manifest describing parents, dataset spec, split config, counts, hashes, and exclusions
- split-level summary statistics required for audit and reproducibility

## Required Semantic Manifest Fields

The deterministic semantic manifest for `dataset_build` must include:

- `dataset_build_id`
- `dataset_spec_id`
- `dataset_spec_version`
- `split_config_id`
- `split_config_version`
- `feature_set_id`
- `label_set_id`
- `canonical_bar_set_id`
- `timeframe`
- `feature_column_list`
- `label_column_list`
- `null_policy`
- `row_eligibility_policy`
- `fold_count`
- `row_count_total`
- `membership_count_total`
- `membership_count_by_fold_and_split`
- `excluded_row_count_total`
- `excluded_row_count_by_reason`
- `excluded_membership_count_total`
- `excluded_membership_count_by_reason`
- `content_hash`

`content_hash` must be computed from a deterministic canonical serialization of:
- primary row data
- fold-membership data
- deterministic semantic manifest inputs

Runtime audit metadata must not influence `content_hash` or `dataset_build_id`.

## Optional Runtime Audit Metadata

If stored, the following are runtime audit fields and are non-canonical:

- `code_version`
- `build_started_at`
- `build_completed_at`
- materialization paths or storage references

These fields support traceability but must not change deterministic artifact identity.

## Invariants

- primary row data contains at most one row for each candidate observation key
- `observation_id` is unique within the primary row store
- no emitted primary row uses feature data after `as_of_ts`
- label timing obeys the anchor-plus-future rules of the label contract
- within a fold, no observation belongs to more than one split
- across folds, the same observation may participate multiple times through fold memberships without duplicating primary row payload
- purge and embargo exclusions are applied when required by `split_config`
- the build is reproducible from the same parents, `dataset_spec`, `split_config`, and emitted payloads
- runtime timestamps and materialization locations do not affect deterministic artifact identity

## Failure Conditions

The build must fail, not silently coerce, when:
- feature and label parents have incompatible lineage
- parent timeframes differ
- parent `as_of_ts` semantics differ incompatibly
- duplicate parent rows exist for the same observation key
- required columns are missing
- output column aliases or prefixes collide
- split windows overlap ambiguously within a fold
- fold membership cannot be assigned deterministically
- the semantic manifest cannot be generated deterministically

## Retrieval Expectations

- retrieval is keyed by `dataset_build_id`
- primary row data is retrievable by `observation_id`
- fold memberships are retrievable without recomputing split logic
- selected folds and splits can be read independently through fold-membership data
- primary row data is suitable for direct model-input assembly without unpacking nested feature or label blobs
- downstream training can combine primary row data and fold memberships without recomputing joins or split assignment

## Test Targets

- strict point-in-time join correctness
- anchor-safe label alignment at `as_of_ts`
- deterministic split and fold-membership assignment
- multi-fold participation without primary-row duplication
- purge and embargo behavior around split boundaries
- duplicate-key rejection
- column-name collision failure
- missing-feature and missing-label exclusion accounting
- deterministic content hash on fixed fixtures
- stable ordering of both primary row data and fold-membership data
- no runtime timestamp influence on deterministic artifact identity

## Open Dependencies

This contract depends on final definitions from:
- `docs/20_contracts/feature_store.md`
- `docs/20_contracts/label_store.md`
- `docs/20_contracts/dataset_spec.md`
- `docs/20_contracts/split_config.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
