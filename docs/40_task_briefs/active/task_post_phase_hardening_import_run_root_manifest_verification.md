- status: active
- canonical_for: post_phase_hardening_import_run_root_manifest_verification_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Task: Post-Phase Hardening - Missing Root Import Run Manifest Verification

## Objective

Harden the completed market-data verification surface so a missing root `import_run` manifest is reported as a structured failed verification instead of making the run disappear from verification.

The bounded outcome is:

- `verify_completed_market_data_run_view(db_path, import_batch_id)` returns a failed `MarketDataRunVerification` when:
  - the DB `import_run` exists
  - the run is completed
  - `market_data_artifacts/import_runs/<import_batch_id>/manifest.json` is missing
- `verify_completed_market_data_runs(db_path, ...)` includes that failed verification in the batch instead of silently skipping the run

## Why This Task Exists

The numbered build-phase sequence is complete, so the next legitimate work is post-phase hardening rather than a fake phase 09.

One deferred hardening target is still open:

- missing root `import_run` manifest verification proof

The current market-data verification surface already proves broken linked-artifact behavior, but the root manifest case is not yet locked. That leaves a gap where a broken completed run can disappear from verification instead of being surfaced truthfully.

This task exists to close that one gap without reopening broader market-data, registry, or simulation work.

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- active review: none
- related question packet: none

## Task Class

- contract hardening

Allowed secondary work:

- one narrow control-sync update if the active control docs need to mention this hardening slice explicitly

## Scope

### In Scope

1. harden root-manifest verification for completed market-data runs
2. ensure missing root `import_run` manifests produce structured failed verification instead of `None`
3. ensure batch verification includes the broken run and marks the batch failed
4. add targeted tests for:
   - single-run root-manifest failure
   - batch verification including the broken completed run
5. keep the failure wording stable and reviewable

### Out Of Scope

- late import-run finalization failure window
- simulation artifact-only boundary decisions
- lineage graph verification changes outside the exact market-data verification surface
- raw-batch or canonical identity changes
- new artifact classes
- any new numbered build phase

## Canonical Inputs

This task is governed by:

- [../../../current_phase.md](../../../current_phase.md)
- [../../../endgame.md](../../../endgame.md)
- [../../doc_index.md](../../doc_index.md)
- [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../10_architecture/storage_strategy.md](../../10_architecture/storage_strategy.md)

## Semantic-Entry Versus Materialization-Provenance Impact

### Semantic-entry surfaces touched

- none required for the intended code path

### Materialization-provenance surfaces touched

- this task brief
- any targeted tests added for the hardening slice
- market-data verification code that reports artifact truth for one completed run

### Rule

Do not reinterpret `import_run` semantics. This task only hardens how a missing root manifest is reported.

## Contracts Touched

- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
  - rely only
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
  - rely only
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
  - rely only

## Architecture Touched

- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
  - rely only
- [../../10_architecture/storage_strategy.md](../../10_architecture/storage_strategy.md)
  - rely only

## Files Expected To Change

- `app/market_data/artifact_verification.py`
- `app/market_data/artifact_retrieval.py` only if strictly required to avoid silent disappearance behavior
- `tests/market_data/test_artifact_retrieval_api.py`

Possible narrow control surface:

- `current_phase.md` only if needed to name this hardening slice explicitly

## Files Not Expected To Change

- `app/market_data/artifacts.py`
- `app/market_data/import_runner.py`
- `app/market_data/lineage_registry.py`
- `app/lineage/`
- `app/simulation/`
- `docs/20_contracts/`
- `docs/30_build_phases/`
- `docs/60_reviews/`

## Constraints

- no scope drift beyond missing root `import_run` manifest verification
- no reopening of the late-finalization or simulation-boundary deferred risks
- no new artifact identity changes
- no fake phase-09 framing
- no silent skipping of broken completed runs in verification
- keep links repo-relative

## Validation Required

Required checks:

- targeted pytest for the market-data artifact retrieval / verification surface

At minimum, tests must prove:

1. when a completed DB `import_run` exists but `import_runs/<import_batch_id>/manifest.json` is missing:
   - `verify_completed_market_data_run_view(...)` returns a non-`None` failed verification
   - the verification names the missing root manifest explicitly
2. `verify_completed_market_data_runs(...)` includes that broken run in the batch
3. the batch is marked `ok=False`
4. the broken run does not disappear from the batch result because the root manifest is missing

## Risks

- accidentally fixing only the single-run path while batch verification still skips the broken run
- pushing the fix into generic retrieval behavior instead of the narrow verification boundary
- reopening broader market-data hardening items in the same pass

## Deliverables

1. one hardened root-manifest verification path  
2. one targeted single-run regression  
3. one targeted batch-verification regression  
4. a concise note of the exact behavior now guaranteed  

## Done Means

This task is done only when all of the following are true:

- a missing root `import_run` manifest for a completed DB run yields a structured failed verification
- batch verification includes that run and reports failure
- the run no longer disappears from verification because of the missing root manifest
- no broader hardening item was pulled into the same pass

## Handoff Output

At completion, leave behind:

- the bounded test proof for the root-manifest case
- the exact issue string or verification behavior now guaranteed
- one recommendation for the next deferred-risk hardening slice, if any

## Cleanup Required

- keep this task in `active/` only while the hardening slice is genuinely active
- if the slice is completed, move it to the correct historical location or supersede it explicitly
