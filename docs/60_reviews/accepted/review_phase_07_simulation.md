- status: active
- canonical_for: phase_07_simulation_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Review: Phase 07 Simulation

## Review Status

This is the accepted review surface for the first bounded simulation phase of `rudedude`.

Its job is to record whether the implementation actually matches the bounded promise made by:

- `current_phase.md`
- `docs/30_build_phases/phase_07_simulation.md`
- `docs/40_task_briefs/active/task_phase_07_simulation.md`

This document records the accepted control state for the bounded simulation slice after implementation review.

Current review state:

- no remaining implementation findings in the bounded phase-07 slice
- the slice was implementation-complete enough for acceptance review
- phase 07 has been accepted for control purposes and is no longer the active implementation slice

## Reviewed Slice

Implement the first bounded simulation slice for `rudedude` so one compatible `prediction_artifact` can be turned into one truthful `simulation_run` with durable payloads and metrics.

The reviewed slice should prove all of the following in one coherent path:

- one deterministic `simulation_spec`
- one truthful `simulation_run`
- explicit decision timing, fill, and valuation rules
- explicit lineage to the source prediction artifact and resolved replay market data
- explicit separation between semantic spec identity and runtime provenance

## Phase And Task Alignment

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_07_simulation.md](../../30_build_phases/phase_07_simulation.md)
- task brief: [../../40_task_briefs/completed/task_phase_07_simulation.md](../../40_task_briefs/completed/task_phase_07_simulation.md)
- related question packet: none
- endgame: [../../../endgame.md](../../../endgame.md)

This review must not drift beyond the scope bounded by the phase doc and task brief.

## Canonical Inputs For Review

This review should be read against at least the following canonical docs:

- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Review Focus

### 1. Parent and lineage boundary

Check that:

- one `simulation_run` derives from exactly one declared `prediction_artifact` and one declared `simulation_spec`
- replay market-data lineage resolves deterministically
- resolved replay lineage is persisted truthfully in run metadata

### 2. Actionability and fill boundary

Check that:

- decision timing is explicit
- fill timing is explicit
- no action is taken before the declared actionable timestamp
- no live execution assumptions leak into the slice

### 3. Run and spec identity

Check that:

- `simulation_spec_id` is deterministic
- `simulation_run_id` is execution-scoped
- runtime provenance does not pollute `simulation_spec` identity

### 4. Retrieval and payload truth

Check that:

- retrieval works by `simulation_run_id`
- decision, fill, position, and metric inspection do not require opaque logs only
- payload components and summary metrics remain mutually consistent

### 5. Boundary enforcement

Check that the implementation did not widen into:

- training
- prediction generation
- live execution
- broker integration

## Acceptance Checks

This review should not be marked accepted until all of the following are true:

- one bounded `simulation_spec` is implemented as a real deterministic definition object
- one bounded `simulation_run` executes from one `prediction_artifact`
- durable simulation payloads and metrics are materialized
- lineage to the source prediction artifact and replay market data is explicit
- typed manifest and registry discipline are strong enough for final lineage completion
- tests lock decision truth, fill truth, and summary-metric truth
- no live execution logic leaked into this phase
