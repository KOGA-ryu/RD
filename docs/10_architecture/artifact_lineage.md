- status: active
- canonical_for: artifact_lineage_architecture
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Artifact Lineage

## Purpose

This file defines the lineage graph for `rudedude`.

It specifies:

- which objects are first-class artifacts versus execution records
- which parent links must be stored directly
- how manifests, hashes, typed IDs, and durable payload components fit together
- what “rebuildable” means for each class of object
- what the lineage registry must expose to the rest of the system

This is the architecture-level spine that connects the contract docs.

## Scope

This file covers:

- lineage shape across market data, features, labels, datasets, training, prediction, and simulation
- direct-parent rules
- semantic-parent edges versus execution materialization edges
- deterministic versus execution-scoped identity
- manifest responsibilities
- registry responsibilities
- rebuildability semantics

This file does not redefine row schemas, split rules, feature math, label semantics, or training metrics. Those remain in the contract docs.

## Lineage Principles

### 1. Direct parents only

Every artifact or run record stores its direct parents explicitly.

Ancestors are reconstructed by graph traversal. They are not copied wholesale into every downstream manifest.

### 2. Typed links, never inferred links

Lineage must be expressed through typed ID fields, not through:

- filenames
- directory layout
- implicit naming conventions
- storage backend details
- nested opaque blobs

### 3. Semantic parent edges and execution materialization edges are different things

Some objects are defined semantically by reusable parents. Others are emitted by a concrete execution attempt.

Those are different edge types and must not be conflated.

Examples:

- `canonical_bar_set` is semantically defined by `raw_market_data_batch` and `canonical_bar_spec`
- `import_run` is the concrete execution attempt that may materialize that `canonical_bar_set`
- `model_artifact` is emitted by `training_run`
- `prediction_artifact` is emitted by `prediction_run`

Execution provenance matters, but it does not replace semantic parentage.

### 4. Logical artifacts, execution records, execution-derived artifacts, and payload components are different things

The system distinguishes:

- deterministic definitions and configs
- deterministic data artifacts
- execution-scoped run records
- execution-derived artifacts emitted by a run
- durable payload components that live inside a top-level artifact or run

This distinction is not cosmetic. It controls reproducibility expectations, registry behavior, and how contracts are written.

### 5. Simulation is downstream of prediction artifacts

Simulation does not consume raw model code as its primary input.

The model layer emits a `prediction_artifact`. Simulation consumes that scored artifact plus `simulation_spec`. This keeps inference separate from decision and portfolio logic.

### 6. Storage location is not lineage

A move from SQLite to Parquet, or from local disk to object storage, must not change lineage identities.

Paths and storage references are operational metadata, not semantic identity.

### 7. Rebuildability is class-dependent

Some IDs are expected to repeat under semantic equality. Others are expected to differ across reruns even when semantically equivalent.

The lineage model must make that visible instead of pretending everything behaves the same way.

## Graph Legend

This file uses two edge styles:

- `A + B -> C` means `C` is semantically defined by direct parents `A` and `B`
- `R => X` means execution record `R` materializes or emits `X`

The second edge type is execution provenance, not semantic parentage.

## Two Views Of The Graph

### Semantic definition-and-artifact graph

This is the graph of reusable semantic objects and deterministic artifacts.

```text
raw_market_data_batch
    + canonical_bar_spec
        -> canonical_bar_set

canonical_bar_set
    + feature_spec
        -> feature_set

canonical_bar_set
    + label_spec
        -> label_set

feature_set
    + label_set
    + dataset_spec
    + split_config
        -> dataset_build
```

### Execution and materialization graph

This is the graph of concrete attempts and the artifacts they emit.

```text
raw_market_data_batch
    + canonical_bar_spec
        -> import_run
            => canonical_bar_set
            => rejected_raw_row_log

dataset_build
    + training_spec
        -> training_run
            => model_artifact

model_artifact
    + scoring dataset_build
    + prediction_spec
        -> prediction_run
            => prediction_artifact

prediction_artifact
    + simulation_spec
        -> simulation_run
            => simulation payload components
```

### Canonical end-to-end chain

The intended end-to-end semantic chain is:

```text
raw_market_data_batch
-> canonical_bar_set
-> feature_set + label_set
-> dataset_build
-> training_run
-> model_artifact
-> prediction_run
-> prediction_artifact
-> simulation_run
```

`import_run` and `rejected_raw_row_log` form the ingest execution and audit lane around the canonical market-data artifact. They are part of lineage, but they are not the semantic center of the modeling chain.

That chain is not meant to imply every object has exactly one child. Fan-out is normal.

Examples:

- one `canonical_bar_set` may produce many `feature_set` artifacts
- one `feature_set` and one `label_set` may participate in many `dataset_build` artifacts
- one `dataset_build` may feed many `training_run` executions
- one `model_artifact` may score many datasets
- one `prediction_artifact` may be consumed by many simulation runs with different portfolio rules

## Artifact Classes And Identity Behavior

### Deterministic definition/config objects

These represent semantic definitions.

Examples:

- `canonical_bar_spec`
- `feature_spec`
- `label_spec`
- `dataset_spec`
- `split_config`
- `training_spec`
- `prediction_spec`
- `simulation_spec`

If the canonical semantic payload is identical, the typed ID must be identical.

### Deterministic data artifacts

These represent immutable data products.

Examples:

- `raw_market_data_batch`
- `canonical_bar_set`
- `feature_set`
- `label_set`
- `dataset_build`

If the semantic parents, definition/config IDs, and emitted content fingerprint are identical, the typed ID must be identical.

### Execution-scoped run records

These represent a concrete attempt.

Examples:

- `import_run`
- `training_run`
- `prediction_run`
- `simulation_run`

Equivalent reruns still receive different run IDs.

### Execution-derived artifacts

These are immutable outputs emitted by an execution-scoped parent.

Examples:

- `rejected_raw_row_log`
- `model_artifact`
- `prediction_artifact`

They are immutable after emission, but equivalent reruns do not need to reuse the same IDs because the parent execution ID changes.

### Durable payload components

These are durable, queryable components of a top-level artifact or run, but they are not separate top-level typed artifacts in V2.

Examples:

- `dataset_build` payload:
  - primary row data
  - fold-membership data

- `simulation_run` payload:
  - `decision_log`
  - `order_log`
  - `fill_log`
  - `trade_ledger`
  - `position_timeseries`
  - `portfolio_timeseries`
  - `summary_metrics`

A payload component may affect `content_hash`, completeness, and retrieval behavior without becoming its own top-level lineage node.

## Direct Parent-Link Matrix

| Node | Direct parent fields | Notes |
|---|---|---|
| `raw_market_data_batch` | none required internally | external file/source provenance is stored as metadata, not as an internal typed parent |
| `import_run` | `raw_market_data_batch_id`, `canonical_bar_spec_id` | execution record for one ingest attempt |
| `rejected_raw_row_log` | `import_run_id` | audit artifact emitted by ingest execution |
| `canonical_bar_set` | `raw_market_data_batch_id`, `canonical_bar_spec_id` | semantic artifact; `import_run` may materialize it but is not its semantic parent |
| `feature_set` | `canonical_bar_set_id`, `feature_spec_id` | point-in-time feature artifact |
| `label_set` | `canonical_bar_set_id`, `label_spec_id` | point-in-time label artifact |
| `dataset_build` | `feature_set_id`, `label_set_id`, `dataset_spec_id`, `split_config_id` | supervised-learning artifact with primary rows and fold-membership payloads |
| `training_run` | `dataset_build_id`, `training_spec_id` | execution record for model fitting and evaluation |
| `model_artifact` | `training_run_id`, `dataset_build_id`, `training_spec_id` | emitted fitted model package; `dataset_build_id` is the training-dataset role |
| `prediction_run` | `model_artifact_id`, `dataset_build_id`, `prediction_spec_id` | execution record for scoring; `dataset_build_id` is the scoring-dataset role |
| `prediction_artifact` | `prediction_run_id`, `model_artifact_id`, `training_run_id`, `dataset_build_id` | row-level scored outputs; `dataset_build_id` is the scoring-dataset role |
| `simulation_run` | `prediction_artifact_id`, `simulation_spec_id` | simulation is downstream of scored predictions; resolved replay lineage may be denormalized but is not a direct parent |

## Role-Sensitive Interpretation Of Reused Field Names

Some field names recur across artifact types but have different lineage roles.

The most important case is `dataset_build_id`.

- on `training_run` and `model_artifact`, `dataset_build_id` means the training dataset
- on `prediction_run` and `prediction_artifact`, `dataset_build_id` means the scoring dataset

The registry must preserve role labels in query results even if the physical field name is the same.

Another important case is `canonical_bar_set_id` on `simulation_run` metadata when it is stored.

- on `feature_set`, `label_set`, and upstream artifacts, `canonical_bar_set_id` is part of semantic parentage
- on `simulation_run`, a replay `canonical_bar_set_id` is resolved through prediction lineage and stored as denormalized audit metadata, not as a direct semantic parent

If a future artifact needs both roles on one record, it must use distinct field names rather than overloading one generic field.

## Materialization Edges Versus Parent Links

Some lineage questions are about semantic parentage. Others are about which run produced a durable output.

Those are both valid, but they answer different questions.

Examples:

- `canonical_bar_set` answers "what raw batch and canonicalization spec define this market-data artifact?"
- `import_run` answers "which concrete ingest attempt materialized or failed to materialize it?"
- `model_artifact` answers "which training attempt emitted this fitted package?"
- `prediction_artifact` answers "which scoring attempt emitted these predictions?"
- `simulation_run` answers "which prediction artifact and simulation spec drove this replay, and what payload components were produced?"

The registry should expose both semantic-parent traversal and execution provenance traversal without confusing them.

## Why Some Nodes Store Redundant Parent Links

Some artifacts intentionally store both:

- an execution parent, and
- selected semantic parents that could be discovered through that execution parent

Examples:

- `model_artifact` stores `training_run_id` and also stores `dataset_build_id` and `training_spec_id`
- `prediction_artifact` stores `prediction_run_id` and also stores `model_artifact_id`, `training_run_id`, and `dataset_build_id`
- `simulation_run` may store denormalized replay lineage such as `prediction_run_id`, `model_artifact_id`, `training_run_id`, `dataset_build_id`, or resolved `canonical_bar_set_id` in addition to its direct parents

This redundancy is intentional. It supports:

- direct retrieval without loading a parent run record
- portable manifests
- faster lineage queries
- easier validation at artifact boundaries

But redundant links must agree.

## Redundant-Link Consistency Rules

When an artifact or run stores both a direct execution parent and denormalized upstream lineage, the registry must validate consistency.

Examples:

- `model_artifact.training_run_id` must refer to a `training_run` whose `dataset_build_id` and `training_spec_id` match the artifact record
- `prediction_artifact.prediction_run_id` must refer to a `prediction_run` whose `model_artifact_id`, `dataset_build_id`, and `prediction_spec_id` agree with the emitted artifact manifest
- `prediction_artifact.training_run_id` must agree with the `training_run_id` implied by its parent `model_artifact`
- if `simulation_run` stores `prediction_run_id`, `model_artifact_id`, `training_run_id`, `dataset_build_id`, or resolved `canonical_bar_set_id`, those fields must agree with the lineage implied by `prediction_artifact_id`

A child object must never carry a contradictory denormalized lineage view.

## Payload Component Rules

Durable payload components belong to their parent artifact or run.

This means:

- payload components do not get independent top-level artifact identity in V2 unless explicitly promoted by contract
- payload components may still be named and retrieved independently
- payload components may still contribute to deterministic `content_hash`
- completeness of a parent artifact or run may depend on required payload components being durable

Examples:

- `dataset_build` is not complete unless both primary row data and fold-membership data are durable
- `simulation_run` is not complete unless its required ledgers, timeseries, and summary metrics are durable according to contract

## Manifest Responsibilities

Every artifact or run record must expose a manifest-like metadata record.

The manifest is the lineage unit. It is what the registry reads and validates.

At minimum, a manifest must contain:

### Identity block

- typed ID
- artifact/run class name
- ID family
- creation/build status

### Direct parent block

- direct parent typed IDs by role name

### Definition/config block

Where relevant:

- spec IDs
- config IDs
- role fields such as `fold_id`, `model_role`, or similar

### Content/fingerprint block

Where relevant:

- `content_hash`
- `artifact_hash`
- row counts
- exclusion counts
- emitted column lists
- required payload-component fingerprints where contract requires them

### Runtime block

Where relevant:

- `code_version`
- `environment_reference`
- `hardware_profile`
- `build_started_at`
- `build_completed_at`
- `run_started_at`
- `run_completed_at`

### Storage block

Where relevant:

- storage references
- table names
- partition references
- object keys

Storage references are operational. They do not define identity.

## Deterministic Manifest Subset

Not every manifest field participates in deterministic identity.

For deterministic definition IDs and deterministic artifact IDs, the canonical ID derivation input must exclude non-semantic runtime noise such as:

- local absolute paths
- wall-clock execution times
- temp names
- mutable ownership metadata
- storage backend location

The typed-ID contract defines the exact derivation policy. This file defines where those derivation inputs come from architecturally.

For deterministic artifacts with payload components, the canonical manifest must include every payload component that the contract declares identity-relevant.

Example:

- `dataset_build` identity depends on both primary row data and fold-membership data, not just one side of the payload

## Rebuildability Semantics

### Rebuildable with the same ID

These should reproduce the same typed ID when the semantic payload is unchanged:

- definition/config objects
- deterministic data artifacts

Examples:

- same `feature_spec` payload -> same `feature_spec_id`
- same `feature_set` parents, spec, and emitted content -> same `feature_set_id`
- same `dataset_build` parents, `dataset_spec`, `split_config`, primary row payload, and fold-membership payload -> same `dataset_build_id`

### Rebuildable with a different run ID

These represent attempts, so reruns intentionally differ:

- `import_run`
- `training_run`
- `prediction_run`
- `simulation_run`

Equivalent reruns can still be semantically compared through their manifests and fingerprints.

### Rebuildable but not ID-stable across reruns

These are immutable child artifacts of execution records:

- `rejected_raw_row_log`
- `model_artifact`
- `prediction_artifact`

Under strict determinism, emitted content may reproduce, but the typed ID may still differ because the parent execution ID differs.

That is acceptable.

### What “same result” means in later stages

For training, prediction, and simulation stages, sameness is evaluated by comparing:

- parent lineage
- spec/config lineage
- content or artifact fingerprints
- metric or payload outputs where relevant

It is not evaluated by demanding that execution-scoped IDs repeat.

## Registry Responsibilities

The lineage registry may be implemented in SQLite, Parquet metadata, manifests on disk, or another store, but it must provide the same logical behavior.

It must:

1. register every artifact and run record by typed ID
2. validate typed-ID class and prefix correctness
3. validate that required direct parents exist before a child is committed
4. validate redundant-link consistency where contracts require denormalized lineage
5. expose direct lookup by typed ID
6. expose reverse lookup by direct parent where indexed
7. expose artifact class, parent roles, payload-component names, and key manifest metadata without loading full payload blobs
8. preserve lineage across storage migration
9. never synthesize missing parent links from filenames or path conventions
10. distinguish semantic parents, execution provenance, and payload-component retrieval
11. distinguish execution failures from successful artifact emission

## Registry Query Expectations

The registry must make it straightforward to answer queries like:

- which `feature_set` artifacts were built from this `canonical_bar_set_id`
- which `dataset_build` artifacts used this `label_set_id`
- which `training_run` executions consumed this `dataset_build_id`
- which `model_artifact` objects were emitted by this `training_run_id`
- which scoring dataset and model artifact fed this `prediction_artifact_id`
- which replay `canonical_bar_set_id` was resolved for this `simulation_run_id`
- which `import_run` materialized this `canonical_bar_set_id`, if execution provenance is retained
- which payload components belong to this `dataset_build_id` or `simulation_run_id`

These queries must be answerable from manifests and parent links, not by scanning payload tables.

## Validation Boundaries

The registry validates lineage structure. It does not replace contract-specific semantic validation.

Examples:

- the registry checks that a `feature_set` points to a valid `canonical_bar_set_id`
- the feature builder checks that the parent artifact has the right timeframe and fields
- the registry checks that `prediction_artifact` links are internally consistent
- the prediction layer checks that required feature columns exist and match model expectations
- the registry checks that `dataset_build` declares the required payload components
- the dataset builder checks that split assignment and join semantics are correct

This separation matters. Lineage validity and semantic compatibility are related, but not identical.

## Commit And Failure Semantics

### Successful artifact creation

A successful deterministic artifact must not be registered as complete until:

- its required payload is durable
- its manifest is durable
- its semantic direct parents are validated
- its typed ID and hashes are validated

### Successful run completion

A successful run must not be registered as complete until:

- required run payloads or emitted child artifacts are durable
- its manifest is durable
- its direct parents are validated
- its required denormalized lineage fields, if any, are validated

### Failed executions

A failed execution may still leave behind a failed run record.

Examples:

- a failed `import_run` may exist with partial counters and no successful `canonical_bar_set`
- a failed `training_run` may exist with no `model_artifact`
- a failed `prediction_run` may exist with no `prediction_artifact`
- a failed `simulation_run` may exist with partial audit payload and no complete replay outputs

The registry must preserve truthful failure state rather than pretending every run emitted a complete child artifact or payload.

### Partial audit artifacts

If a contract explicitly allows partial audit material on failure, that material must still be clearly attached to a failed run and must not masquerade as a successful deterministic data artifact.

## Storage Migration Rule

No artifact or run may require a path-based identity.

If a payload moves:

- from SQLite to Parquet
- from local disk to object storage
- from one partition layout to another

the lineage graph must remain unchanged as long as the semantic artifact is unchanged.

Only storage references may change.

## Minimum Lineage Checks For CI

At minimum, automated checks should assert:

- every required direct parent field exists
- every parent field has the correct typed-ID prefix
- no registered child points to a missing parent
- execution materialization edges are not mistaken for semantic parent edges
- redundant direct or denormalized links agree with their execution parent manifests
- deterministic artifact manifests remain stable under storage-path changes
- execution-scoped reruns produce distinct run IDs
- deterministic artifacts with identical semantic manifests reproduce identical IDs
- required payload components exist for artifact/run classes that declare them
- graph traversal from any terminal artifact or run reaches the expected upstream market-data artifact

## Related Docs

- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/raw_market_data_batch.md](../20_contracts/raw_market_data_batch.md)
- [../20_contracts/import_run.md](../20_contracts/import_run.md)
- [../20_contracts/rejected_raw_row_log.md](../20_contracts/rejected_raw_row_log.md)
- [../20_contracts/canonical_bar_spec.md](../20_contracts/canonical_bar_spec.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/feature_spec.md](../20_contracts/feature_spec.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/label_spec.md](../20_contracts/label_spec.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/dataset_spec.md](../20_contracts/dataset_spec.md)
- [../20_contracts/split_config.md](../20_contracts/split_config.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/training_spec.md](../20_contracts/training_spec.md)
- [../20_contracts/training_runs.md](../20_contracts/training_runs.md)
- [../20_contracts/prediction_spec.md](../20_contracts/prediction_spec.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/simulation_spec.md](../20_contracts/simulation_spec.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
