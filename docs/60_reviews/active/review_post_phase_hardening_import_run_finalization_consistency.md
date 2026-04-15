- status: active
- canonical_for: post_phase_hardening_import_run_finalization_consistency_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-04
- owner: shared

# Review: Post-Phase Hardening - Import Run Finalization Consistency

## Review Status

This is the active review surface for the bounded post-phase hardening slice covering late `import_run` finalization consistency.

The slice is already implemented enough to review and validate, but it is not yet accepted.

Current review state:

- the late finalization failure window is implemented and targeted tests pass
- the active control surfaces now have a live review surface for this slice
- acceptance is still blocked on tighter proof of the partial-state cases named by the task brief

## Reviewed Slice

Harden the late `import_run` finalization window so a failure after downstream artifacts are materialized and/or registered does not leave persisted run truth that falsely denies those already-produced artifacts.

The reviewed slice is allowed to touch only:

- `app/market_data/import_runner.py`
- `app/market_data/artifacts.py` only if needed for persisted-truth consistency
- lineage-registration surfaces only if needed to keep already-written artifact truth honest
- targeted lifecycle and market-data tests proving the late finalization window

The boundary this slice must protect is:

- no missing-root-manifest hardening
- no simulation-boundary work
- no broader market-data redesign
- no unrelated CLI, DuckDB, backtesting, or module-topology refactor work

## Phase And Task Alignment

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- task brief: [../../40_task_briefs/active/task_post_phase_hardening_import_run_finalization_consistency.md](../../40_task_briefs/active/task_post_phase_hardening_import_run_finalization_consistency.md)
- related question packet: none
- endgame: [../../../endgame.md](../../../endgame.md)

The reviewed hardening behavior remains inside the activated post-phase slice.

There are broader unrelated worktree changes present in the repo, but they are explicitly out of scope for this review and must not be used as evidence that this slice widened legitimately.

## Review Class

- dominant class: contract hardening
- allowed secondary work: one narrow control-sync pass so the active slice has a live review surface

## Claimed Change

Harden the late `import_run` finalization window so a failure after downstream artifact materialization and/or registration does not leave a failed run record that falsely denies artifacts that were already produced.

## What Actually Changed

### Canonical docs changed

- [../../../current_phase.md](../../../current_phase.md)
- [../../doc_index.md](../../doc_index.md)
- [../../40_task_briefs/active/task_post_phase_hardening_import_run_finalization_consistency.md](../../40_task_briefs/active/task_post_phase_hardening_import_run_finalization_consistency.md)

### Materialization-provenance docs changed

- this review surface

### Implementation files changed

- [../../../app/market_data/import_runner.py](../../../app/market_data/import_runner.py)
- [../../../tests/market_data/test_import_runner.py](../../../tests/market_data/test_import_runner.py)
- [../../../tests/test_lifecycle_invariants.py](../../../tests/test_lifecycle_invariants.py)

No contract or architecture semantics were redefined for this slice.

## Files Touched

- control docs:
  - [../../../current_phase.md](../../../current_phase.md)
  - [../../doc_index.md](../../doc_index.md)
  - [../../40_task_briefs/active/task_post_phase_hardening_import_run_finalization_consistency.md](../../40_task_briefs/active/task_post_phase_hardening_import_run_finalization_consistency.md)
  - [review_post_phase_hardening_import_run_finalization_consistency.md](review_post_phase_hardening_import_run_finalization_consistency.md)
- code:
  - [../../../app/market_data/import_runner.py](../../../app/market_data/import_runner.py)
- tests:
  - [../../../tests/market_data/test_import_runner.py](../../../tests/market_data/test_import_runner.py)
  - [../../../tests/test_lifecycle_invariants.py](../../../tests/test_lifecycle_invariants.py)

## Semantic-Entry Versus Materialization-Provenance Impact

### Semantic-entry surfaces changed

- none

### Materialization-provenance surfaces changed

- `import_run` persistence and registry recording in [../../../app/market_data/import_runner.py](../../../app/market_data/import_runner.py)
- targeted lifecycle proofs in [../../../tests/market_data/test_import_runner.py](../../../tests/market_data/test_import_runner.py) and [../../../tests/test_lifecycle_invariants.py](../../../tests/test_lifecycle_invariants.py)
- active control/review surfaces for this slice

### Review check

This slice keeps semantic artifact identity separate from runtime execution truth.

The hardening changes affect how one concrete failed run records already-produced outputs; they do not redefine `canonical_bar_set` or `rejected_raw_row_log` semantics.

## Contract Impact

- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
  - relied on as written
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
  - relied on as written
- [../../20_contracts/rejected_raw_row_log.md](../../20_contracts/rejected_raw_row_log.md)
  - relied on as written
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
  - relied on as written

No contract gap was fixed in docs in this slice.

## Architecture Impact

- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
  - relied on as written
- [../../10_architecture/storage_strategy.md](../../10_architecture/storage_strategy.md)
  - relied on as written

The slice remains consistent with the architecture layer.

## Validation Checked

The following checks were actually run:

- `./.venv/bin/pytest -q tests/market_data/test_import_runner.py tests/test_lifecycle_invariants.py`
- `./.venv/bin/pytest -q`

These checks currently pass.

## Missing Tests Or Validation

- no explicit test yet proves the partial-state case where exactly one downstream artifact exists before the late finalization failure
- no direct proof yet distinguishes that partial-state case from the already-covered “both downstream artifacts exist” case
- the broader unrelated worktree has not yet been separated into its own parked control surfaces, so scope discipline still depends on reviewer enforcement rather than clean file placement alone

## Risks

- the slice could be marked accepted too early without the partial-state proof required by the active task brief
- broader unrelated CLI, DuckDB, backtesting, and module-topology worktree changes could be mistaken for part of this hardening slice
- active-folder hygiene remains imperfect outside this one slice, which increases the chance of future scope drift

## Acceptance Checks

This review should not be marked accepted until all of the following are true:

- the active control surfaces agree on this review as the live review packet for the hardening slice
- the late finalization window is proven for the “both downstream artifacts exist” case
- the late finalization window is also proven for the exact partial-state case where only one downstream artifact exists before failure
- the review still shows no semantic-entry leak from runtime provenance into deterministic artifact identity
- unrelated parked work remains excluded from this slice

## Acceptance Decision

- not yet accepted
