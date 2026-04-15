- status: active
- canonical_for: typed_ids_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Contract: Typed IDs

## Purpose

This file defines:

- the typed-ID namespace for first-class definitions, configs, artifacts, run records, and row-level identities
- which IDs are deterministic versus execution-scoped
- how canonical IDs relate to manifests and fingerprints
- how direct semantic parent links differ from materialization provenance
- direct parent-link requirements across the artifact graph

The goal is to make lineage portable, machine-checkable, and independent of storage backend, local filesystem layout, or ad hoc naming.

## Non-Goals

This file does not define:

- storage paths
- filename conventions
- binary serialization formats
- transitive lineage materialization strategy
- human-facing display names
- registry-internal `materialization_record` identifiers
- standalone project typed IDs for durable payload components unless a later contract explicitly promotes them

Those may reference typed IDs, but they do not replace them.

## Core Rules

1. Every first-class definition/config object, first-class artifact, execution-scoped run record, execution-derived artifact, and contract-promoted row-level object must have a typed ID.
2. Typed IDs are immutable once assigned.
3. A field named for one ID type must never hold another ID type.
4. Direct semantic parent links and materialization provenance are different things and must not be conflated.
5. Only contract-promoted first-class objects receive project typed IDs.
6. Durable payload components and registry-internal materialization records do not receive project typed IDs in V2 unless a contract explicitly promotes them.
7. Storage migration must not change typed IDs.
8. Execution timestamps, registry timestamps, local absolute paths, temporary file locations, and storage references must never influence deterministic IDs.

## ID Families

There are five ID families in V2.

### 1. Deterministic Definition IDs

These identify semantic definitions or configurations.

If the canonical definition payload is identical, the ID must be identical.

Examples:
- `canonical_bar_spec_id`
- `feature_spec_id`
- `label_spec_id`
- `dataset_spec_id`
- `split_config_id`
- `training_spec_id`
- `prediction_spec_id`
- `simulation_spec_id`

### 2. Deterministic Artifact IDs

These identify immutable first-class artifacts whose logical identity is determined by semantic parents, governing definitions/configs, and emitted semantic payloads.

If the canonical artifact manifest is identical, the ID must be identical.

Examples:
- `raw_market_data_batch_id`
- `canonical_bar_set_id`
- `feature_set_id`
- `label_set_id`
- `dataset_build_id`

### 3. Execution-Scoped IDs

These identify one concrete execution attempt or runtime record.

They must be unique per attempt and are not required to repeat across equivalent reruns.

Examples:
- `import_run_id`
- `training_run_id`
- `prediction_run_id`
- `simulation_run_id`

### 4. Execution-Derived Artifact IDs

These identify immutable first-class artifacts emitted by a specific execution-scoped parent.

They are immutable once emitted, but are not required to repeat across equivalent reruns because the parent execution ID may differ.

Examples:
- `rejected_raw_row_log_id`
- `model_artifact_id`
- `prediction_artifact_id`

### 5. Row-Level Deterministic IDs

These identify contract-promoted row-grain objects inside a parent artifact.

Examples:
- `observation_id`

## Canonical ID Format

All typed IDs must be lowercase ASCII strings with a fixed type prefix.

Generic form:

`<prefix>_<payload>`

Rules:
- prefix is lowercase and type-specific
- payload is lowercase alphanumeric
- no spaces
- no uppercase
- no filesystem path segments
- no semantic meaning should be inferred from payload structure beyond uniqueness and determinism class

Recommended regex:

`^[a-z][a-z0-9]*_[a-z0-9]{12,64}$`

The exact payload length may differ by ID family, but the project should keep it consistent within each family.

## Canonical Prefix Table

| ID field | Prefix | Family |
|---|---|---|
| `raw_market_data_batch_id` | `rmb_` | deterministic artifact |
| `canonical_bar_spec_id` | `cbspec_` | deterministic definition |
| `canonical_bar_set_id` | `cbs_` | deterministic artifact |
| `market_history_slice_id` | `mhs_` | deterministic artifact |
| `import_run_id` | `irun_` | execution-scoped |
| `rejected_raw_row_log_id` | `rrl_` | execution-derived artifact |
| `feature_spec_id` | `fspec_` | deterministic definition |
| `feature_set_id` | `fset_` | deterministic artifact |
| `label_spec_id` | `lspec_` | deterministic definition |
| `label_set_id` | `lset_` | deterministic artifact |
| `dataset_spec_id` | `dspec_` | deterministic definition |
| `split_config_id` | `splitcfg_` | deterministic definition |
| `dataset_build_id` | `dbld_` | deterministic artifact |
| `training_spec_id` | `tspec_` | deterministic definition |
| `training_run_id` | `trun_` | execution-scoped |
| `model_artifact_id` | `mart_` | execution-derived artifact |
| `prediction_spec_id` | `pspec_` | deterministic definition |
| `prediction_run_id` | `prun_` | execution-scoped |
| `prediction_artifact_id` | `part_` | execution-derived artifact |
| `simulation_spec_id` | `simspec_` | deterministic definition |
| `simulation_run_id` | `srun_` | execution-scoped |
| `execution_run_id` | `erun_` | execution-scoped |
| `order_intent_id` | `oint_` | row-level execution journal |
| `execution_result_id` | `eres_` | row-level execution journal |
| `execution_event_id` | `eevt_` | row-level execution journal |
| `execution_fill_id` | `efill_` | row-level execution journal |
| `observation_id` | `obs_` | row-level deterministic |

If new first-class object classes are introduced later, they must add an explicit prefix here before becoming canonical.

## Deterministic ID Derivation

Deterministic IDs must be derived from a canonically serialized semantic manifest.

That manifest must be serialized deterministically using all of the following rules:

- object keys sorted lexicographically
- timestamps normalized to canonical UTC ISO-8601 form where timestamps are part of the semantic payload
- semantically unordered collections sorted before serialization
- numeric formatting normalized
- explicit `null` used where semantic absence is meaningful
- no machine-local path strings
- no wall-clock runtime fields such as `build_started_at` or `run_completed_at`
- no registry timestamps such as `entry_created_at` or `materialized_at`
- no mutable ownership or status metadata
- no transient temp names
- no storage references or backend-specific locations
- no materialization-provenance fields such as `producer_run_id` unless that run is itself a declared direct semantic parent

For deterministic definition IDs, the canonical manifest is the semantic definition/config payload.

For deterministic artifact IDs, the canonical manifest must include:
- object class name
- direct semantic parent typed IDs
- relevant definition/config IDs
- every payload-component fingerprint that the object contract declares identity-relevant
- artifact `content_hash` or equivalent emitted-content fingerprint
- any additional semantic fields not already captured by parent IDs, config IDs, or required payload-component fingerprints

A change to any semantic manifest input must produce a new deterministic ID.

## Execution-Scoped ID Generation

Execution-scoped IDs must be unique per execution attempt.

They may be generated using a monotonic unique-ID strategy such as:
- UUIDv7
- ULID
- another collision-safe monotonic generator

The project should use one generator consistently.

Execution-scoped IDs must not be derived solely from semantic manifest equality, because multiple equivalent reruns must remain distinguishable as separate attempts.

## Execution-Derived Artifact ID Derivation

Execution-derived artifact IDs must be deterministic within the context of their parent execution.

They must be derived from a canonical manifest that includes:
- object class name
- direct parent execution-scoped ID
- role fields required to distinguish siblings
- emitted artifact fingerprint such as `artifact_hash` or `content_hash`

Examples:
- `rejected_raw_row_log_id` derives from `import_run_id` plus emitted log fingerprint
- `model_artifact_id` derives from `training_run_id`, `fold_id`, `model_role`, and `artifact_hash`
- `prediction_artifact_id` derives from `prediction_run_id` plus emitted artifact fingerprint

These IDs capture execution provenance by design. Equivalent reruns may therefore emit semantically similar outputs with different execution-derived artifact IDs.

## Row-Level Deterministic ID Derivation

### Observation ID

`observation_id` identifies one primary dataset row within one `dataset_build`.

It must be derived deterministically from:

- `dataset_build_id`
- `ticker`
- `timeframe`
- `as_of_ts`

Recommended canonical payload:

```text
dataset_build_id | ticker | timeframe | as_of_ts
```

with normalized serialization before hashing.

This means:
- the same market observation inside two different dataset builds gets two different `observation_id` values
- one `observation_id` maps to exactly one primary dataset row within one dataset build
- fold membership is not encoded into `observation_id`
- the same `observation_id` may appear in multiple fold-membership rows inside one `dataset_build` without implying duplicate primary row payload
- prediction artifacts and downstream evaluators can join back to dataset primary rows without ambiguity

## ID Validation Rules

Consumers must validate at least:

- prefix matches expected field type
- ID is lowercase
- ID matches the accepted lexical pattern
- required parent IDs are present
- parent ID types match their declared roles

Examples:
- a field named `feature_set_id` must contain an ID beginning with `fset_`
- a field named `dataset_build_id` must not contain `lset_`
- a field named `training_run_id` must not contain `trun` with missing separator or wrong case

## Direct Parent Versus Provenance Contract

Every first-class object must store its direct parents explicitly by role.

Direct parents must be recorded as named typed-ID fields, not as an untyped freeform list.

For deterministic objects, these are semantic parents.

For execution-derived artifacts, these are the direct execution and denormalized lineage parents declared by contract.

Provenance-only producer relationships that do not define semantic identity belong in registry materialization records or equivalent provenance structures, not in the direct parent map.

Examples:

- `canonical_bar_set` stores:
  - `raw_market_data_batch_id`
  - `canonical_bar_spec_id`

- `import_run` stores:
  - `raw_market_data_batch_id`
  - `canonical_bar_spec_id`

- `rejected_raw_row_log` stores:
  - `import_run_id`

- `feature_set` stores:
  - `canonical_bar_set_id`
  - `feature_spec_id`

- `label_set` stores:
  - `canonical_bar_set_id`
  - `label_spec_id`

- `dataset_build` stores:
  - `feature_set_id`
  - `label_set_id`
  - `dataset_spec_id`
  - `split_config_id`

- `training_run` stores:
  - `dataset_build_id`
  - `training_spec_id`

- `model_artifact` stores:
  - `training_run_id`
  - `dataset_build_id`
  - `training_spec_id`

- `prediction_run` stores:
  - `model_artifact_id`
  - `dataset_build_id`
  - `prediction_spec_id`

- `prediction_artifact` stores:
  - `prediction_run_id`
  - `model_artifact_id`
  - `training_run_id`
  - `dataset_build_id`

- `simulation_run` stores:
  - `prediction_artifact_id`
  - `simulation_spec_id`

Important example:
- `canonical_bar_set` may be materially produced or re-materialized by one or more `import_run` executions
- that producing-run provenance does not make `import_run_id` a direct semantic parent of `canonical_bar_set`
- the producing-run relationship belongs in registry provenance, not in the deterministic artifact parent map

## Parent-Link Invariants

- every required direct parent field is non-null
- every parent field holds the correct typed-ID class
- direct parent links are immutable after object creation
- semantic parent links and provenance-only materialization links must not be conflated
- transitive semantic lineage is reconstructed by following direct semantic parent links, not by duplicating all ancestors on every object
- if a semantic parent changes, the downstream deterministic artifact ID must change
- if an execution parent changes, the downstream execution-derived artifact ID must change
- adding or changing materialization provenance for an otherwise identical deterministic object does not change its typed ID

## What Must Not Affect Deterministic IDs

The following must never change a deterministic ID unless they are explicitly part of the semantic manifest:

- local absolute file paths
- temporary filenames
- build start/end timestamps
- run start/end timestamps
- registry timestamps such as `entry_created_at`, `entry_updated_at`, or `materialized_at`
- provenance-only `producer_run_id` values
- materialization counts
- storage references, table names, partition paths, or object-store keys
- storage backend choice
- storage location
- file ordering when order is semantically irrelevant
- doc metadata such as `status`, `owner`, or `last_updated`
- human-readable labels that are not canonical manifest fields

## Content Hash Versus Typed ID

`content_hash` and typed ID are related but not interchangeable.

- `content_hash` fingerprints emitted semantic payload content
- typed ID identifies the object within the typed lineage graph
- deterministic artifact IDs typically include `content_hash` and any required payload-component fingerprints in their canonical manifest
- execution-scoped IDs do not collapse to content equality
- model binaries may also expose `artifact_hash`; that hash is part of execution-derived artifact identity but is not itself the full typed ID
- provenance-only materialization metadata may reference a typed ID and storage copy without becoming part of the typed ID

## Failure Conditions

ID creation or validation must fail, not silently coerce, when:

- required parent IDs are missing
- an ID prefix does not match its declared field
- deterministic ID inputs cannot be canonically serialized
- a deterministic artifact manifest is missing required semantic fields or required identity-relevant payload-component fingerprints
- two different semantic manifests would produce the same typed ID under the chosen derivation method
- row-level IDs cannot be generated deterministically from required inputs
- a deterministic artifact ID would change solely because materialization provenance or storage metadata changed

## Retrieval Expectations

The system must support:

- direct lookup by typed ID
- validation of direct-parent completeness without loading payload blobs
- graph traversal from any first-class object to its direct semantic parents
- reverse-link indexing where implemented, without changing canonical forward-link requirements
- storage-backend migration without typed-ID remapping
- provenance lookup through registry mechanisms without redefining deterministic parent links

## Test Targets

At minimum, tests should assert:

- prefix correctness for each typed field
- deterministic definition IDs are stable on identical canonical manifests
- deterministic artifact IDs are stable on identical canonical manifests
- deterministic artifact IDs change when semantic parent IDs or identity-relevant payload fingerprints change
- deterministic artifact IDs do not change when only local paths, runtime timestamps, registry timestamps, or materialization provenance change
- execution-scoped IDs differ across repeated equivalent runs
- execution-derived artifact IDs change when parent execution IDs or artifact fingerprints change
- `observation_id` stability within a fixed `dataset_build`
- one primary row inside a dataset build maps to one `observation_id` even if that observation participates in multiple folds
- parent-link completeness and correct typed-parent roles
- failure on wrong-prefix assignment

## Open Dependencies

This contract should remain aligned with:
- `docs/10_architecture/artifact_lineage.md`
- `docs/20_contracts/lineage_registry.md`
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
