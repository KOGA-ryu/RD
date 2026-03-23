- status: superseded
- canonical_for: none
- supersedes: none
- superseded_by: ../../../current_phase.md
- last_updated: 2026-03-23
- owner: shared

# Question: Phase 07 Prediction Availability Boundary

## Status

This packet is no longer active.

## Resolution

The blocker was resolved by a narrow phase-06 follow-on rather than by weakening the simulation contract.

The repo now treats the first bounded prediction slice as historically available under one explicit deployability rule:

- `deployability_policy = bar_close_available_at_as_of_ts`
- `prediction_available_ts = as_of_ts`

That keeps the boundary clean:

- prediction artifacts declare when they become available
- simulation consumes that declared availability
- simulation does not invent `prediction_available_ts`

## Canonical Reading Path After Resolution

Use these docs instead of this packet:

- `../../../current_phase.md`
- `../../30_build_phases/phase_07_simulation.md`
- `../../40_task_briefs/active/task_phase_07_simulation.md`
- `../../20_contracts/prediction_spec.md`
- `../../20_contracts/prediction_artifacts.md`
- `../../20_contracts/simulation_runs.md`

## No Further Decision Needed

The original blocker is resolved.

Any new question about prediction actionability should be framed against the now-active phase-06 deployability rule, not against the earlier null-availability slice.
