- status: active
- canonical_for: lineage_registry_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Contract: Lineage Registry

## Purpose

The lineage registry is the storage-independent control plane for manifests, parent links, materialization provenance, and lineage queries across `rudedude`.

Its job is to:

- register every first-class definition, config, artifact, and run record by typed ID
- validate direct semantic parent links before a child becomes durable
- preserve the distinction between semantic lineage and execution/materialization provenance
- validate redundant denormalized lineage fields where contracts require them
- expose forward and reverse lineage queries without loading payload blobs
- preserve lineage semantics across storage backend changes

The registry is not the same thing as the payload stores for bars, features, labels, datasets, models, predictions, or simulations. It stores and validates lineage metadata about those objects.

## Non-Goals

The lineage registry does not:

- replace artifact-specific semantic validation in other contracts
- store full payload rows for market data, features, labels, datasets, predictions, or simulations
- infer missing lineage from filenames, folder layout, or local paths
- decide feature math, label semantics, split policy, or model behavior
- collapse execution attempts into one “logical run” when run contracts require them to stay distinct
- make storage backend details part of semantic identity
- require per-row registry entries for payload-level IDs such as `observation_id` in V1

## Managed Object Classes

The registry must support all first-class typed-ID objects defined by the project, including:

- deterministic definition/config objects
- deterministic data artifacts
- execution-scoped run records
- execution-derived artifacts

Examples include:

- `raw_market_data_batch`
- `canonical_bar_spec`
- `canonical_bar_set`
- `feature_spec`
- `feature_set`
- `label_spec`
- `label_set`
- `dataset_spec`
- `split_config`
- `dataset_build`
- `training_spec`
- `training_run`
- `model_artifact`
- `prediction_spec`
- `prediction_run`
- `prediction_artifact`
- `simulation_spec`
- `simulation_run`
- `import_run`
- `rejected_raw_row_log`

The exact ID prefixes and identity rules are governed by `typed_ids.md`.

### Row-level IDs

Row-level deterministic IDs such as `observation_id` are part of payload-level contracts, not top-level registry entries in V1.

The registry may validate their format when referenced in manifests or audit summaries, but it is not required to register one `registry_entry` per row-level ID unless a later contract explicitly promotes that object class to first-class registry status.

## Core Registry Principle: Semantic Lineage Versus Materialization Provenance

The registry must preserve two different but related kinds of truth.

### 1. Semantic lineage

Semantic lineage answers:

- what this object *is*
- what its direct semantic parents are
- which definition/config objects govern it
- which fingerprints and manifests define its identity

For deterministic artifacts, semantic lineage is what determines stable typed identity.

### 2. Materialization provenance

Materialization provenance answers:

- which execution attempt durably wrote or emitted a payload copy
- where that payload lives
- which runtime environment produced that copy
- when that copy was written

Materialization provenance must not be smuggled into semantic parent links when the producing execution is not a declared direct semantic parent.

Example:
- `canonical_bar_set` has semantic parents `raw_market_data_batch` and `canonical_bar_spec`
- `import_run` may materialize or emit a durable copy of that `canonical_bar_set`
- `import_run` is provenance for that materialization, not a semantic parent of the deterministic artifact unless a contract explicitly says otherwise

## Registry Record Model

The registry contract is logical, not backend-specific.

A compliant backend may use SQLite tables, manifest files, Parquet metadata, object-store indexes, or another structure, but it must provide equivalent logical behavior.

### Logical record types

The registry must provide at least these logical record types:

#### 1. `registry_entry`

One `registry_entry` exists for each registered typed ID.

A `registry_entry` is the authoritative semantic manifest record for that object.

#### 2. `parent_edge`

A logical parent edge connects one child typed ID to one direct semantic parent typed ID under a named role.

A backend may store parent edges inline inside `registry_entry`, in a separate relation, or both. The logical behavior must be the same.

#### 3. `materialization_record`

A `materialization_record` captures one durable materialization or emission instance associated with a registered object.

A `materialization_record` is required whenever:
- an object has a durable payload or materialized manifest outside the registry itself, and
- the producing execution context or storage location matters for audit or retrieval

A backend may store materialization data inline, in a separate relation, or both. The logical behavior must be the same.

`materialization_record` is a registry-internal structure. It does not receive a project typed ID.

#### 4. Reverse-lookup index

The registry must support lookup of children by direct parent ID and child class, whether that is implemented as a stored index or derived query.

These registry internals are not first-class domain artifacts and do not receive separate typed IDs.

## Required Fields For Every Registry Entry

Every `registry_entry` must contain at least:

- `typed_id`
- `object_class`
- `id_family`
- `lifecycle_state`
- `direct_parent_map`
- `manifest_version`
- `fingerprint_map`
- `entry_created_at`
- `entry_updated_at`

`direct_parent_map` is a role-keyed mapping from parent role name to typed parent ID.

`fingerprint_map` stores whichever canonical fingerprint fields are required by the object class, such as:
- `content_hash`
- `artifact_hash`
- canonical definition/config fingerprint

`entry_created_at` and `entry_updated_at` are registry timestamps, not semantic identity inputs.

`object_class` must be specific enough to distinguish artifact types, not just broad families. For example, `dataset_build` is acceptable; a vague value like `artifact` is not sufficient by itself.

`id_family` must align with the typed-ID contract, for example:
- `definition_or_config`
- `deterministic_artifact`
- `execution_run`
- `execution_derived_artifact`

## Optional Object-Specific Blocks

A `registry_entry` may also expose these logical blocks where required by the object contract.

### Denormalized lineage block

This stores additional typed parent fields or role-sensitive references that a child contract intentionally denormalizes for faster lookup or validation.

### Runtime block

Where applicable:
- `code_version`
- `environment_reference`
- `hardware_profile`
- `run_started_at`
- `run_completed_at`
- `build_started_at`
- `build_completed_at`
- failure metadata

### Summary block

Where applicable:
- row counts
- exclusion counts
- fold counts
- selected column lists
- other lightweight audit summaries required for retrieval without payload scans

Runtime and summary fields may be required for truthfulness and auditability, but they must not be treated as semantic identity inputs for deterministic objects unless a specific contract explicitly says otherwise.

## Required Fields For Every Materialization Record

Every `materialization_record` must contain at least:

- `typed_id`
- `materialization_state`
- `storage_references`
- `materialized_at`
- `producer_run_id` or `none`
- `code_version` or `none`
- `environment_reference` or `none`

`producer_run_id` is provenance for the materialization event. It must not be silently promoted to a semantic direct parent unless the object contract explicitly says so.

A deterministic object may have multiple materialization records over time if:
- it is rebuilt equivalently by multiple runs
- it is copied to multiple storage backends
- it is re-materialized without changing semantic identity

## Lifecycle Contract

### Deterministic definitions/configs

Definition/config objects are expected to register only in terminal durable form.

Their `registry_entry` records are immutable once written.

### Deterministic artifacts

Deterministic artifact entries must not become visible as complete until:
- payload durability is satisfied for at least one materialization
- required direct semantic parents exist
- typed-ID validation succeeds
- required fingerprint fields are present
- required denormalized lineage fields are validated

A deterministic artifact `registry_entry` is immutable once committed.

Additional `materialization_record` entries may be appended later without changing the semantic `registry_entry`, provided the semantic manifest remains identical.

### Execution-scoped runs

Run records may appear in a non-terminal state.

Allowed run lifecycle states in V1 are:
- `running`
- `completed`
- `failed`

A run entry may transition from `running` to exactly one terminal state.

Typed ID, object class, and direct semantic parent links must not change across that transition.

### Execution-derived artifacts

Execution-derived artifacts must not become visible as complete until:
- the direct parent run exists
- required artifact fingerprints are present
- payload durability is satisfied
- required denormalized links are validated

They are immutable once committed.

Additional storage copies may be tracked through `materialization_record` entries without changing the semantic `registry_entry`.

## Registration Contract

### Direct-semantic-parent requirement

Every registered child object must declare its direct semantic parents explicitly by role.

The registry must reject entries that attempt to rely on:
- filename conventions
- implicit path structure
- inferred ancestry from naming patterns
- freeform untyped parent lists

### Existence requirement

A child entry must not be registered as complete unless all required direct semantic parents already exist in the registry.

For run records, “exist” means the parent entry is present. Terminality requirements are governed by the child contract where relevant.

### Class-and-role validation

The registry must validate that each direct parent role is filled by the correct typed-ID class.

Examples:
- `feature_set.canonical_bar_set_id` must point to a `canonical_bar_set`
- `training_run.dataset_build_id` must point to a `dataset_build`
- `prediction_run.model_artifact_id` must point to a `model_artifact`
- `simulation_run.prediction_artifact_id` must point to a `prediction_artifact`

### Redundant-link consistency

Some child contracts intentionally denormalize lineage by storing both:
- an execution parent, and
- one or more semantic parents implied by that execution parent

When that happens, the registry must validate that the denormalized fields agree with the referenced parent manifests.

Examples include:
- `model_artifact.training_run_id` agreeing with its stored `dataset_build_id` and `training_spec_id`
- `prediction_artifact.prediction_run_id` agreeing with stored `model_artifact_id`, `training_run_id`, and `dataset_build_id`
- `simulation_run` denormalized upstream references agreeing with the lineage of `prediction_artifact_id`

A registry entry with contradictory denormalized lineage must be rejected.

### Materialization-provenance registration

When a contract defines a producing execution that durably emits or writes an object without making that run a direct semantic parent, the registry must preserve that relationship through `materialization_record` provenance or an equivalent internal relation.

Example:
- `import_run` may produce a durable materialization of `canonical_bar_set`
- the registry must preserve the link from that materialization to `import_run_id`
- the registry must not rewrite the semantic `direct_parent_map` of `canonical_bar_set` to include `import_run_id` unless the object contract explicitly says so

## Idempotency And Conflict Rules

### Deterministic definitions/configs

Re-registering the same typed ID with an identical canonical manifest must be idempotent.

Re-registering the same typed ID with a different canonical manifest must fail.

### Deterministic artifacts

Re-registering the same typed ID with an identical semantic manifest and identical required fingerprints must be idempotent.

Re-registering the same typed ID with:
- a different semantic manifest
- a different required direct parent set
- a different required fingerprint

must fail.

Adding a new `materialization_record` for the same deterministic typed ID is not a semantic conflict if the underlying semantic manifest remains identical.

### Execution-scoped runs

A run typed ID identifies one concrete execution attempt.

Reusing the same run typed ID for a different execution record must fail.

### Execution-derived artifacts

Reusing the same typed ID for a different emitted artifact manifest must fail.

## Query Contract

The registry must support the following logical queries without requiring payload-table scans.

### Direct lookup

Lookup by `typed_id` must return the registered semantic manifest entry for that object.

### Parent traversal

Given a child `typed_id`, the registry must return its direct semantic parents by named role.

### Reverse lookup

Given a parent `typed_id`, the registry must support lookup of direct semantic children, optionally filtered by child class.

### Root traversal

The registry must support graph traversal from any terminal artifact or run back to upstream roots by following direct semantic parent links repeatedly.

### Class filtering

The registry must support listing entries by `object_class` and lifecycle state.

### Role-aware lineage answers

The registry must preserve role labels in query responses where the same field name may mean different lineage roles in different contexts.

Example:
- `dataset_build_id` on a `training_run` is the training dataset role
- `dataset_build_id` on a `prediction_run` is the scoring dataset role

A query surface must not erase those distinctions.

### Materialization provenance lookup

The registry must support:
- lookup of materialization records by `typed_id`
- lookup of emitted/materialized objects by `producer_run_id`
- retrieval of storage references without loading payload blobs

This is required so semantic lineage and physical provenance can be queried separately.

## Minimum Query Examples

A compliant registry must be able to answer questions like:

- which `feature_set` objects were built from this `canonical_bar_set_id`
- which `dataset_build` objects used this `label_set_id`
- which `training_run` entries consumed this `dataset_build_id`
- which `model_artifact` objects were emitted by this `training_run_id`
- which scoring dataset was used for this `prediction_artifact_id`
- which upstream `canonical_bar_set_id` ultimately fed this `simulation_run_id`
- which `import_run_id` materially produced this durable copy of `canonical_bar_set_id`
- which durable objects were emitted by this failed or completed `import_run_id`

These answers must come from registry metadata and parent/provenance traversal, not from loading artifact payload blobs.

## Failure And Commit Semantics

### No completed child without durable manifest and validated lineage

A child object must not be marked complete if:
- its manifest durability is missing
- required direct semantic parents are missing
- required fingerprints are missing
- required lineage validation failed

If the object class requires a durable payload outside the registry, at least one durable materialization must exist before the object is externally visible as complete.

### Failed runs are first-class registry citizens

The registry must preserve failed run records truthfully.

A failed run may exist with no emitted child artifacts.

Examples:
- a failed `import_run` with no successful `canonical_bar_set`
- a failed `training_run` with no `model_artifact`
- a failed `prediction_run` with no `prediction_artifact`

### Partial audit outputs

If a run contract explicitly allows partial audit output on failure, that audit output must remain clearly attached to the failed run and must not masquerade as a successful deterministic artifact.

### Orphan prevention

The registry must not leave a completed child manifest pointing to a missing direct semantic parent.

Backend implementations may temporarily stage incomplete writes internally, but incomplete state must not become externally visible as a valid completed entry.

## Validation Boundaries

The registry validates lineage structure, manifest integrity, and provenance consistency.

It does not replace stage-specific semantic validation.

Examples:
- the registry validates that `feature_set.canonical_bar_set_id` exists and is the correct type
- the feature contract validates whether that parent has compatible timeframe, fields, or lookback availability
- the registry validates that `dataset_build` stores the required direct parents
- the dataset contract validates split policy, row grain, and join semantics

This boundary must remain explicit.

## Storage-Independence Contract

A storage migration must not change lineage meaning.

Changes such as:
- SQLite to Parquet
- local disk to object store
- one partition layout to another
- one table name to another

must not change:
- typed IDs
- direct semantic parent links
- deterministic identity semantics
- query meaning

Only storage references inside `materialization_record` or other explicitly non-semantic storage fields may change.

## Invariants

- every registered typed ID has at most one authoritative semantic `registry_entry`
- every completed child entry has all required direct semantic parents present
- every semantic parent link is explicit and typed
- forward and reverse lineage queries are consistent with the same semantic parent graph
- denormalized lineage fields, when present, agree with their referenced parent manifests
- semantic lineage and materialization provenance remain distinguishable
- deterministic entry identity is not changed by local paths, runtime timestamps, or backend migration
- a deterministic object may have multiple materialization records without changing semantic identity
- run failures remain distinguishable from successful artifact emission
- transitive lineage is obtained by graph traversal over direct semantic parents, not by copying full ancestry into every child entry
- registry queries do not require loading domain payload blobs

## Failure Conditions

The registry must reject or fail registration when:
- a required direct semantic parent field is missing
- a parent typed ID has the wrong class or prefix
- a typed ID conflicts with an existing semantic manifest for the same ID
- a required fingerprint field is missing
- required denormalized lineage fields contradict parent manifests
- deterministic identity inputs cannot be validated according to the typed-ID contract
- a completed entry attempts to rely on unresolved or inferred lineage
- a materialization record claims a `producer_run_id` that does not exist or is of the wrong class

## Retrieval Expectations

The registry must make the following retrievable without payload scans:

- object class
- lifecycle state
- direct semantic parents by role
- key fingerprints
- code/environment metadata where applicable
- materialization provenance
- storage references
- reverse children by direct semantic parent and class

The registry should also support lightweight retrieval of manifest summaries suitable for audits, phase reviews, and debugging.

## Test Targets

At minimum, tests should assert:

- correct registration and direct lookup by typed ID
- failure on missing direct semantic parents
- failure on wrong parent class or wrong typed-ID prefix
- idempotent re-registration for identical deterministic manifests
- failure on semantic manifest conflict for reused deterministic typed IDs
- ability to append additional materialization records for identical deterministic objects
- distinct execution-scoped IDs across separate equivalent runs
- redundant-link consistency enforcement
- forward traversal from child to semantic parents
- reverse lookup from semantic parent to children
- provenance lookup from `producer_run_id` to emitted/materialized objects
- graph traversal from terminal artifacts back to upstream market-data roots
- stability of deterministic lineage under storage-path changes
- truthful preservation of failed run records

## Open Dependencies

This contract depends on and must remain aligned with:

- `docs/10_architecture/artifact_lineage.md`
- `docs/20_contracts/typed_ids.md`
- `docs/20_contracts/raw_market_data_batch.md`
- `docs/20_contracts/import_run.md`
- `docs/20_contracts/rejected_raw_row_log.md`
- `docs/20_contracts/canonical_bar_spec.md`
- `docs/20_contracts/canonical_bars.md`
- `docs/20_contracts/feature_spec.md`
- `docs/20_contracts/feature_store.md`
- `docs/20_contracts/label_spec.md`
- `docs/20_contracts/label_store.md`
- `docs/20_contracts/dataset_spec.md`
- `docs/20_contracts/split_config.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/training_spec.md`
- `docs/20_contracts/training_runs.md`
- `docs/20_contracts/prediction_spec.md`
- `docs/20_contracts/prediction_artifacts.md`
- `docs/20_contracts/simulation_spec.md`
- `docs/20_contracts/simulation_runs.md`
