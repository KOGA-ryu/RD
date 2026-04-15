- status: active
- canonical_for: post_phase_hardening_import_run_finalization_consistency_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-04
- owner: shared

# Task: Post-Phase Hardening - Import Run Finalization Consistency

## Objective

Harden the late `import_run` finalization window so a failure after downstream artifacts are materialized and/or registered does not leave a failed run record that falsely denies artifacts that were actually produced.

The bounded outcome is:

- if `canonical_bar_set` and/or `rejected_raw_row_log` are already durably materialized or registered, the final persisted truth for the run must not claim a simpler failed state that contradicts those already-produced artifacts
- the exact failure-window truth model must be explicit in code and tests

## Why This Task Exists

The numbered build-phase sequence is complete, so the next legitimate work is post-phase hardening rather than a fake phase 09.

One deferred hardening target is still open:

- late `import_run` finalization failure window

The risk is narrow but important: if the system fails after downstream artifact materialization/registration but before `import_run` finalization completes, the repo can retain a failed run record that falsely denies artifacts that were actually produced.

This task exists to close that one window without reopening missing-root-manifest work, simulation-boundary work, or broader market-data redesign.

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- active review: [../../60_reviews/active/review_post_phase_hardening_import_run_finalization_consistency.md](../../60_reviews/active/review_post_phase_hardening_import_run_finalization_consistency.md)
- related question packet: none

## Task Class

- contract hardening

Allowed secondary work:

- one narrow control-sync update if the active control docs need to mention this hardening slice explicitly

## Scope

### In Scope

1. define the exact desired truth model for the late `import_run` finalization window
2. harden the implementation so the final persisted run/artifact truth remains internally consistent in that window
3. add targeted tests for the window where:
   - `canonical_bar_set` and/or `rejected_raw_row_log` are already produced
   - `import_run` finalization fails afterward
4. keep the failure-window behavior explicit and reviewable

### Out Of Scope

- missing root `import_run` manifest verification
- simulation artifact-only boundary decisions
- raw-batch identity changes
- new artifact classes
- broad lineage-registry redesign
- any new numbered build phase

## Canonical Inputs

This task is governed by:

- [../../../current_phase.md](../../../current_phase.md)
- [../../../endgame.md](../../../endgame.md)
- [../../doc_index.md](../../doc_index.md)
- [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../20_contracts/rejected_raw_row_log.md](../../20_contracts/rejected_raw_row_log.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../10_architecture/storage_strategy.md](../../10_architecture/storage_strategy.md)

## Semantic-Entry Versus Materialization-Provenance Impact

### Semantic-entry surfaces touched

- none required for the intended code path unless a contradiction is discovered

### Materialization-provenance surfaces touched

- this task brief
- targeted tests for the finalization window
- import-run/artifact persistence code that records final run truth

### Rule

Do not reinterpret artifact classes. This task only hardens the consistency of persisted truth across a narrow late-failure window.

## Contracts Touched

- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
  - rely only
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
  - rely only
- [../../20_contracts/rejected_raw_row_log.md](../../20_contracts/rejected_raw_row_log.md)
  - rely only
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
  - rely only

## Architecture Touched

- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
  - rely only
- [../../10_architecture/storage_strategy.md](../../10_architecture/storage_strategy.md)
  - rely only

## Exact Desired Truth Model

For the bounded late-failure window:

1. if no downstream artifact was durably materialized, the run may remain a normal failed run
2. if `canonical_bar_set` and/or `rejected_raw_row_log` was durably materialized or registered before finalization failure, the final persisted truth must not falsely deny those artifacts
3. the final state must be internally consistent across:
   - DB `import_run`
   - artifact manifests
   - any first-pass registry/materialization records already written
4. tests must prove the chosen truth model directly, not by implication

## Exact Code Surface Likely Involved

- `app/market_data/import_runner.py`
- `app/market_data/artifacts.py`
- `app/market_data/lineage_registry.py` only if needed to keep already-written parent/materialization truth consistent
- targeted market-data tests covering lifecycle and artifact consistency

Likely tests to touch:

- `tests/market_data/test_import_runner.py`
- `tests/market_data/test_artifacts.py`
- `tests/test_pipeline.py`
- `tests/test_lifecycle_invariants.py`

## Files Expected To Change

- `app/market_data/import_runner.py`
- `app/market_data/artifacts.py` only if finalization consistency requires it
- `app/market_data/lineage_registry.py` only if required to keep already-written registry truth honest
- one or more of:
  - `tests/market_data/test_import_runner.py`
  - `tests/market_data/test_artifacts.py`
  - `tests/test_pipeline.py`
  - `tests/test_lifecycle_invariants.py`

Possible narrow control surface:

- `current_phase.md` only if needed to name this hardening slice explicitly

## Files Not Expected To Change

- `app/market_data/artifact_verification.py`
- `app/market_data/artifact_retrieval.py`
- `app/simulation/`
- `docs/20_contracts/`
- `docs/30_build_phases/`
- `docs/60_reviews/`

## Constraints

- no scope drift beyond late `import_run` finalization consistency
- no reopening missing-root-manifest work in this pass
- no reopening simulation-boundary work in this pass
- no new artifact identity changes unless the current code proves they are unavoidable for consistency
- no fake phase-09 framing
- keep links repo-relative

## Exact Tests To Add

At minimum, tests must prove:

1. a failure injected after downstream artifact materialization but before `import_run` finalization does not leave persisted truth that falsely denies those artifacts
2. if only one downstream artifact exists before failure, the final truth remains consistent with that exact partial state
3. if no downstream artifact exists before failure, normal failed-run behavior remains intact
4. lifecycle/invariant expectations reflect the chosen truth model explicitly

## Validation Required

Required checks:

- targeted pytest for the affected market-data lifecycle/artifact tests

At minimum, the pass must run:

- the focused tests that prove the late-finalization window
- any nearby invariant tests needed to show the run/artifact truth remains internally consistent

## Risks

- hardening only DB run status while leaving artifact/registry truth contradictory
- overcorrecting by silently treating every late failure as success
- widening into broader import-run redesign

## Deliverables

1. one explicit late-finalization truth model  
2. one hardened implementation path for that window  
3. targeted tests proving the selected truth behavior  
4. a concise note of the exact invariant now guaranteed  

## Done Means

This task is done only when all of the following are true:

- the late `import_run` finalization window has one explicit truth model
- persisted run/artifact truth no longer contradicts already-produced downstream artifacts
- tests prove the selected behavior directly
- missing-root-manifest hardening, simulation-boundary work, and broader redesign remain out of scope

## Handoff Output

At completion, leave behind:

- the bounded proof for the late-finalization window
- the exact persisted-truth rule now guaranteed
- one recommendation for the next deferred-risk hardening slice, if any

## Cleanup Required

- keep this task in `active/` only while the hardening slice is genuinely active
- if the slice is completed, move it to the correct historical location or supersede it explicitly
