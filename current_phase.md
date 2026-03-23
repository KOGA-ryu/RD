- status: active
- canonical_for: current_phase
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Current Phase

## Active Slice

`phase 06: predictions`

- phase doc: [docs/30_build_phases/phase_06_predictions.md](docs/30_build_phases/phase_06_predictions.md)
- active task brief: [docs/40_task_briefs/active/task_phase_06_predictions.md](docs/40_task_briefs/active/task_phase_06_predictions.md)
- active review: [docs/60_reviews/active/review_phase_06_predictions.md](docs/60_reviews/active/review_phase_06_predictions.md)

## Activation Status

Phase 00 is closed for control purposes.
Phase 01 remains open for review history, but it is no longer the active implementation slice.
Phase 02 is implementation-complete enough to review, but it is no longer the active implementation slice.
Phase 03 is accepted in principle for control purposes and is no longer the active implementation slice.
Phase 04 is accepted in principle for control purposes and is no longer the active implementation slice.
Phase 05 is accepted in principle for control purposes and is no longer the active implementation slice.

The repo’s market-data, feature-store, label-store, dataset-builder, and training base is now strong enough to support the first bounded prediction slice. Remaining control-surface cleanup should stay subordinate to the phase-06 prediction implementation unless it is required to keep the active implementation aligned with canonical contracts.

The first bounded phase-05 code slice is accepted enough to hand off to phase 06. The active control problem is now prediction generation, not more training mechanics.

### Question Packet Status

There is no canonical active question packet required at phase activation.

Open a question packet only if implementation exposes a real blocker such as:
- a contract contradiction
- a missing boundary needed for execution
- an unresolved semantic choice that cannot be settled from the active docs

## Phase Objective

Execute the first bounded prediction slice of `rudedude` by consuming one compatible `model_artifact` and one compatible `dataset_build` under one deterministic `prediction_spec` to produce one truthful `prediction_run` and one durable `prediction_artifact`.

This phase must prove that the repo can score reusable dataset artifacts under explicit contracts without collapsing:
- prediction spec identity into run metadata
- run identity into artifact identity
- model feature resolution into ad hoc dataset inspection
- prediction outputs into implicit trade or simulation actions

## Why This Phase Is Active

The current dependency chain now makes the prediction slice the correct next move:

- phase 01 produced a trustworthy canonical market-data base
- phase 02 produced a trustworthy reusable feature-store base
- phase 03 produced a trustworthy reusable label-store base
- phase 04 produced a trustworthy reusable dataset-builder base
- downstream simulation work depends on explicit prediction artifacts, not ad hoc scorer calls
- the prediction contracts are explicit enough to drive one bounded implementation slice
- the next proof the system needs is truthful prediction generation, not broader simulation work

## Scope In

- one bounded `prediction_spec`
- one bounded `prediction_run`
- one durable `prediction_artifact`
- deterministic row selection from one `dataset_build`
- deterministic feature resolution from one `model_artifact`
- exact retrieval by prediction typed IDs
- semantic manifest, typed-ID, and lineage-registration support required for this slice
- targeted tests that prove correctness, retrieval, and truthful run/artifact boundaries

## Scope Out

- prediction generation
- simulation
- portfolio semantics
- live serving
- broad postprocessing frameworks beyond what is needed to prove correctness and retrieval boundaries

## Files Allowed To Move In This Phase

Primary implementation surfaces expected to move:

- `app/predictions/`
- `app/db/`
- `tests/predictions/`

Control and support surfaces may also move when needed to keep implementation aligned:

- `current_phase.md`
- `docs/30_build_phases/phase_06_predictions.md`
- `docs/40_task_briefs/active/task_phase_06_predictions.md`
- `docs/60_reviews/active/review_phase_06_predictions.md`
- `docs/50_question_packets/active/` only when a genuine blocker appears
- relevant files under `docs/20_contracts/` and `docs/10_architecture/` only when implementation reveals a concrete contradiction, missing support contract, or rendering break

This phase should not widen into unrelated repo-wide cleanup unless that cleanup is necessary to keep the active implementation truthful.

## Deliverables

1. one bounded `prediction_spec` for the first approved prediction slice  
2. one bounded `prediction_run` implementation slice  
3. one durable `prediction_artifact` from one `model_artifact` plus one `dataset_build`  
4. exact retrieval for run and artifact records  
5. prediction-row retrieval and manifest retrieval  
6. prediction manifest and typed-ID support  
7. lineage registration for `prediction_spec`, `prediction_run`, and `prediction_artifact`  
8. verification support strong enough to audit prediction truth against persisted outputs  
9. targeted tests proving the above behavior  

## Risks

- the prediction slice widens into simulation or serving work
- label or split semantics leak into inference inputs
- execution provenance leaks into deterministic prediction-spec identity
- prediction run and prediction artifact identities collapse together
- the slice proves one happy-path run only, not durable artifact, retrieval, and registry behavior

## Required Hygiene During This Phase

- code changes must remain bounded to the phase-06 prediction slice
- if implementation exposes a genuine contract contradiction, resolve it explicitly rather than drifting the code silently
- question packets must be opened only for real blockers, not for routine implementation uncertainty
- stale active docs must not remain in active folders once superseded by implementation-facing material
- runtime provenance fields must stay out of deterministic semantic identity
- repo-relative links only in any supporting doc changes

## Exit Criteria

Phase 06 is complete only when all of the following are true:

- one bounded `prediction_spec` is implemented as a real deterministic definition object
- one reproducible `prediction_run` can execute from one `model_artifact` and one `dataset_build`
- one durable `prediction_artifact` is materialized
- prediction retrieval works on known fixtures
- typed lineage and manifest discipline are strong enough for later simulation phases
- targeted tests lock correctness, retrieval, and truthful run/artifact boundaries
- no simulation or serving logic leaked into this phase

## Phase 07 Entry Gate

Phase 07 may begin only when:

- phase 06 exit criteria are satisfied
- the active phase-06 review is explicitly accepted
- the prediction base is trustworthy enough for downstream simulation generation
- the prediction contracts no longer require immediate stabilization to support the next slice
- the active task brief for phase 07 exists
- simulation implementation can begin without reopening prediction-run or prediction-artifact boundaries

## Expected Next Slice

If phase 06 closes successfully, the next slice should move to bounded simulation generation, beginning with one deterministic `simulation_spec`, one bounded `simulation_run`, and one durable simulation payload set.

## Control Rule

If a proposed change:
- broadens the phase into simulation or serving work
- weakens prediction-run, prediction-artifact, compatibility, or retrieval semantics
- blurs semantic artifact identity with execution provenance
- bypasses truthful prediction-manifest or registry discipline
- or starts simulation work before the prediction base is trustworthy

then it is out of scope for the current phase.
