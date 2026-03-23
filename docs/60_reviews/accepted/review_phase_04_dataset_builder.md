- status: active
- canonical_for: phase_04_dataset_builder_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Review: Phase 04 Dataset Builder

## Review Status

This is the accepted review surface for the first bounded dataset-builder phase of `rudedude`.

Its job is to record whether the implementation actually matches the bounded promise made by:

- `current_phase.md`
- `docs/30_build_phases/phase_04_datasets.md`
- `docs/40_task_briefs/active/task_phase_04_dataset_builder.md`

This document records the accepted outcome of the bounded phase-04 slice.

Current control-state read:

- accepted in principle as the completed first bounded dataset-builder slice
- the latest review pass found no remaining implementation findings in the bounded slice
- remaining work moved forward to phase 05 training

## Reviewed Slice

Implement the first bounded dataset-builder artifact slice for `rudedude` so one compatible `feature_set` and one compatible `label_set` can be turned into one deterministic, time-aware `dataset_build`.

The reviewed slice should prove all of the following in one coherent path:

- one deterministic `dataset_spec`
- one deterministic `split_config`
- one deterministic `dataset_build`
- explicit feature-label alignment rules
- explicit time-aware split assignment
- deterministic `observation_id`
- exact retrieval by `dataset_build_id` and `observation_id`
- direct semantic parent links to feature, label, spec, and split parents
- explicit separation between semantic artifact identity and runtime provenance

## Phase And Task Alignment

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_04_datasets.md](../../30_build_phases/phase_04_datasets.md)
- task brief: [../../40_task_briefs/completed/task_phase_04_dataset_builder.md](../../40_task_briefs/completed/task_phase_04_dataset_builder.md)
- related question packet: none
- endgame: [../../../endgame.md](../../../endgame.md)

This review must not drift beyond the scope bounded by the phase doc and task brief.

## Canonical Inputs For Review

This review should be read against at least the following canonical docs:

- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- [../../20_contracts/dataset_spec.md](../../20_contracts/dataset_spec.md)
- [../../20_contracts/split_config.md](../../20_contracts/split_config.md)
- [../../20_contracts/feature_store.md](../../20_contracts/feature_store.md)
- [../../20_contracts/label_store.md](../../20_contracts/label_store.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Files Expected To Change

Primary implementation surfaces expected to move:

- `app/dataset_builder/`
- `app/db/`
- `tests/dataset_builder/`
- `tests/fixtures/`

Possible support surfaces:

- `current_phase.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/dataset_spec.md`
- `docs/20_contracts/split_config.md`
- `docs/60_reviews/active/review_phase_04_dataset_builder.md`

The review should push back on broader repo-wide edits that are not necessary to complete the bounded dataset-builder slice.

## Contract Impact

If accepted, this phase should make the following materially true in code rather than only in docs:

- `dataset_spec` is a real deterministic definition object
- `split_config` is a real deterministic definition object
- `dataset_build` is a real persisted deterministic artifact
- `observation_id` is persisted, not implied
- split assignment is explicit and time-aware
- typed IDs and direct parent links are emitted where the slice requires them
- runtime audit fields do not leak into deterministic dataset identity

## Review Focus

### 1. Parent and join boundary

Check that:

- one `dataset_build` derives from the declared compatible feature and label parents
- parent compatibility is enforced explicitly
- duplicate joined observation keys are rejected rather than silently collapsed

### 2. Split semantics

Check that:

- split assignment is time-aware only
- fold membership is explicit and reviewable
- split behavior does not depend on training code

### 3. Observation identity

Check that:

- `observation_id` is deterministic
- primary rows and fold memberships remain distinct payload components
- row-grain and eligibility behavior are explicit

### 4. Deterministic identity

Check that:

- `dataset_build_id` is stable across equivalent rebuilds
- runtime audit fields stay out of semantic identity

### 5. Retrieval and verification

Check that:

- retrieval works by `dataset_build_id` and `observation_id`
- verification catches payload drift and lineage drift

### 6. Boundary enforcement

Check that the implementation did not widen into:

- training
- prediction
- simulation

## Risks

The main review risks are:

- alignment semantics being weakened for convenience
- split semantics becoming ad hoc filtering instead of declared policy
- deterministic identity being polluted by runtime provenance
- dataset retrieval being usable only for one happy-path artifact

## Missing Tests

Phase 04 should not be accepted unless tests cover at least:

- alignment correctness
- duplicate-key rejection
- split assignment correctness
- deterministic `observation_id` behavior
- deterministic rebuild identity
- retrieval correctness
- registry parent-edge correctness
- dataset verification on both happy and corrupted paths

## Acceptance Checks

This review should not be marked accepted until all of the following are true:

- one bounded `dataset_spec` is implemented as a real deterministic definition object
- one bounded `split_config` is implemented and executed under time-aware rules
- one compatible `feature_set` and `label_set` can be materialized end to end into a `dataset_build`
- deterministic `observation_id` behavior is preserved
- retrieval works on known fixtures
- typed lineage and manifest discipline are strong enough for later training phases
- tests lock alignment, split correctness, and deterministic rebuild behavior
- no training, prediction, or simulation logic leaked into this phase
