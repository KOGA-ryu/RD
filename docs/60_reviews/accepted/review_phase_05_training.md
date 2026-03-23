- status: active
- canonical_for: phase_05_training_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Review: Phase 05 Training

## Review Status

This is the active review surface for the first bounded training phase of `rudedude`.

Its job is to record whether the implementation actually matches the bounded promise made by:

- `current_phase.md`
- `docs/30_build_phases/phase_05_training.md`
- `docs/40_task_briefs/active/task_phase_05_training.md`

This document is not evidence that phase 05 is complete.
It is the control surface that should record what changed, what remains risky, what was deferred, and whether the bounded training slice is truly acceptable.

## Reviewed Slice

Implement the first bounded training artifact slice for `rudedude` so one compatible `dataset_build` can be turned into one truthful `training_run` and one durable `model_artifact`.

The reviewed slice should prove all of the following in one coherent path:

- one deterministic `training_spec`
- one truthful `training_run`
- one durable `model_artifact`
- explicit feature and target resolution from one `dataset_build`
- explicit fit/report split usage
- truthful metric persistence
- direct semantic parent links from run to dataset/spec and from artifact to run
- explicit separation between semantic definition identity and runtime provenance

## Phase And Task Alignment

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_05_training.md](../../30_build_phases/phase_05_training.md)
- task brief: [../../40_task_briefs/completed/task_phase_05_training.md](../../40_task_briefs/completed/task_phase_05_training.md)
- related question packet: none
- endgame: [../../../endgame.md](../../../endgame.md)

This review must not drift beyond the scope bounded by the phase doc and task brief.

## Canonical Inputs For Review

This review should be read against at least the following canonical docs:

- [../../20_contracts/training_spec.md](../../20_contracts/training_spec.md)
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md)
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Files Expected To Change

Primary implementation surfaces expected to move:

- `app/training/`
- `app/db/`
- `tests/training/`

Possible support surfaces:

- `current_phase.md`
- `docs/20_contracts/training_spec.md`
- `docs/20_contracts/training_runs.md`
- `docs/60_reviews/active/review_phase_05_training.md`

The review should push back on broader repo-wide edits that are not necessary to complete the bounded training slice.

## Contract Impact

If accepted, this phase should make the following materially true in code rather than only in docs:

- `training_spec` is a real deterministic definition object
- `training_run` is a real persisted execution record
- `model_artifact` is a real durable emitted artifact
- feature and target resolution are explicit, not implied
- metric persistence is truthful and reviewable
- typed IDs and direct parent links are emitted where the slice requires them
- runtime audit fields do not leak into deterministic `training_spec` identity

## Review Focus

### 1. Parent and compatibility boundary

Check that:

- one `training_run` derives from exactly one declared `dataset_build` and one declared `training_spec`
- feature and target resolution are enforced explicitly
- incompatible dataset parents fail rather than silently adapting

### 2. Split and fit boundary

Check that:

- fit rows come only from declared fit split names
- `test` rows are reported only
- no selection step is performed in this single-candidate slice
- training does not reinterpret dataset split membership

### 3. Run and artifact identity

Check that:

- `training_spec_id` is deterministic
- `training_run_id` is execution-scoped
- `model_artifact_id` is emitted cleanly from the run
- runtime provenance does not pollute `training_spec` identity

### 4. Metrics and retrieval

Check that:

- metrics are persisted by fold and split
- retrieval works by `training_run_id` and `model_artifact_id`
- metric or artifact inspection does not require reading opaque logs only

### 5. Boundary enforcement

Check that the implementation did not widen into:

- prediction generation
- simulation
- broad experiment-management design

## Risks

The main review risks are:

- training-time logic leaking backward into feature or dataset layers
- `training_run` and `model_artifact` collapsing into one identity surface
- metrics being stored as opaque blobs instead of explicit fold/split facts
- the slice proving only one happy-path run without durable retrieval or lineage discipline

## Missing Tests

Phase 05 should not be accepted unless tests cover at least:

- feature and target resolution correctness
- fit/report split correctness
- metric persistence correctness
- truthful run/artifact boundary
- retrieval correctness
- registry parent-edge correctness
- verifier behavior on corrupted paths

## Acceptance Checks

This review should not be marked accepted until all of the following are true:

- one bounded `training_spec` is implemented as a real deterministic definition object
- one bounded `training_run` executes from one `dataset_build`
- one durable `model_artifact` is materialized
- metrics and run metadata are persisted truthfully
- lineage to the source `dataset_build` is explicit
- typed manifest and registry discipline are strong enough for later prediction phases
- tests lock run truthfulness, metric persistence, and artifact persistence
- no prediction or simulation logic leaked into this phase
