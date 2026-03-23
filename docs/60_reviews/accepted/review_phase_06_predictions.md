- status: active
- canonical_for: phase_06_predictions_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Review: Phase 06 Predictions

## Review Status

This is the active review surface for the first bounded prediction phase of `rudedude`.

Its job is to record whether the implementation actually matches the bounded promise made by:

- `current_phase.md`
- `docs/30_build_phases/phase_06_predictions.md`
- `docs/40_task_briefs/completed/task_phase_06_predictions.md`

This document is not evidence that phase 06 is complete.
It is the control surface that should record what changed, what remains risky, what was deferred, and whether the bounded prediction slice is truly acceptable.

Current review state:

- no remaining implementation findings in the bounded phase-06 slice
- the slice is implementation-complete enough for acceptance review
- phase 06 should stay active for control purposes until the review is explicitly accepted

## Reviewed Slice

Implement the first bounded prediction artifact slice for `rudedude` so one compatible `model_artifact` and one compatible `dataset_build` can be turned into one truthful `prediction_run` and one durable `prediction_artifact`.

The reviewed slice should prove all of the following in one coherent path:

- one deterministic `prediction_spec`
- one truthful `prediction_run`
- one durable `prediction_artifact`
- explicit row selection from one `dataset_build`
- explicit feature resolution from one `model_artifact`
- explicit separation between semantic spec identity and runtime provenance
- direct semantic parent links from run to model, dataset, and spec, and from artifact to run

## Phase And Task Alignment

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_06_predictions.md](../../30_build_phases/phase_06_predictions.md)
- task brief: [../../40_task_briefs/completed/task_phase_06_predictions.md](../../40_task_briefs/completed/task_phase_06_predictions.md)
- related question packet: none
- endgame: [../../../endgame.md](../../../endgame.md)

This review must not drift beyond the scope bounded by the phase doc and task brief.

## Canonical Inputs For Review

This review should be read against at least the following canonical docs:

- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md)
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Files Expected To Change

Primary implementation surfaces expected to move:

- `app/predictions/`
- `app/db/`
- `tests/predictions/`

Possible support surfaces:

- `current_phase.md`
- `docs/20_contracts/prediction_spec.md`
- `docs/20_contracts/prediction_artifacts.md`
- `docs/60_reviews/accepted/review_phase_06_predictions.md`

## Review Focus

### 1. Parent and compatibility boundary

Check that:

- one `prediction_run` derives from exactly one declared `model_artifact`, one declared `dataset_build`, and one declared `prediction_spec`
- feature resolution is enforced explicitly from the parent model feature list
- incompatible model and dataset parents fail rather than silently adapting

### 2. Input-row and scoring boundary

Check that:

- scored rows come only from the declared fold and split selector
- label columns are not used as inference inputs
- scoring does not reinterpret dataset fold membership
- any deployability rule remains explicit, bounded, and prediction-local
- no simulation assumptions leak into the slice

### 3. Run and artifact identity

Check that:

- `prediction_spec_id` is deterministic
- `prediction_run_id` is execution-scoped
- `prediction_artifact_id` is emitted cleanly from the run
- runtime provenance does not pollute `prediction_spec` identity

### 4. Retrieval and manifest truth

Check that:

- retrieval works by `prediction_run_id` and `prediction_artifact_id`
- row retrieval works by `(observation_id, fold_id, split_name)`
- range retrieval works by `(fold_id, split_name, as_of_ts)`
- prediction inspection does not require loading model binaries

### 5. Boundary enforcement

Check that the implementation did not widen into:

- simulation
- portfolio logic
- live serving

## Acceptance Checks

This review should not be marked accepted until all of the following are true:

- one bounded `prediction_spec` is implemented as a real deterministic definition object
- one bounded `prediction_run` executes from one `model_artifact` and one `dataset_build`
- one durable `prediction_artifact` is materialized
- lineage to the source model artifact and source dataset is explicit
- typed manifest and registry discipline are strong enough for later simulation phases
- tests lock row truthfulness, retrieval, and artifact persistence
- no simulation or portfolio logic leaked into this phase
