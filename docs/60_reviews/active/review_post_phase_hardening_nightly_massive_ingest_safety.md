- status: active
- canonical_for: post_phase_hardening_nightly_massive_ingest_safety_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-04
- owner: shared

# Review: Post-Phase Hardening - Nightly Massive Ingest Safety

## Review Status

This is the active review surface for the bounded overnight Massive ingest safety slice.

The slice is in motion and this review is the live control surface for:

- queue discovery
- lock/disk safety
- prune behavior
- launchd scheduling support

Current review state:

- implementation is active
- acceptance depends on targeted operational proofs, not on manual confidence

## Reviewed Slice

Implement one unattended overnight Massive ingest runner that can queue missing recent trading days, continue past per-date failures, and reduce disk-fill risk by pruning only successful raw/staged data older than retention.

The boundary this slice must protect is:

- no change to artifact semantics
- no daemon/watcher behavior
- no unrelated parked CLI, DuckDB, or backtesting work

## Phase And Task Alignment

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- task brief: [../../40_task_briefs/active/task_post_phase_hardening_nightly_massive_ingest_safety.md](../../40_task_briefs/active/task_post_phase_hardening_nightly_massive_ingest_safety.md)
- related question packet: none
- endgame: [../../../endgame.md](../../../endgame.md)

This review must stay inside the bounded overnight-operations slice.

## Review Class

- dominant class: code-bearing
- allowed secondary work: one narrow control-sync update and one operational-doc update

## Claimed Change

Add one safe unattended overnight Massive ingest lane with:

- bounded recent-date queueing
- lock protection
- low-disk protection
- age-based successful-data pruning
- per-run JSON reporting
- launchd scheduling support

## What Actually Changed

### Canonical docs changed

- [../../../current_phase.md](../../../current_phase.md)
- [../../doc_index.md](../../doc_index.md)
- [../../40_task_briefs/active/task_post_phase_hardening_nightly_massive_ingest_safety.md](../../40_task_briefs/active/task_post_phase_hardening_nightly_massive_ingest_safety.md)

### Materialization-provenance docs changed

- this review
- [../../../scripts/README.md](../../../scripts/README.md)

### Implementation files changed

- overnight runner code under `app/market_data/`
- CLI route under `app/cli/`
- launchd template under `scripts/`
- targeted tests under `tests/`

## Acceptance Checks

This review should not be accepted until all of the following are true:

- queue discovery skips already-completed recent trading days
- low-disk conditions block unsafe downloads before execution proceeds
- successful old raw/staged data is pruned safely without touching DB state
- one failed date does not block later dates in the same overnight run
- run reports capture per-date results and run-level failure reasons
- the launchd template targets the new overnight entrypoint at `01:00`

## Acceptance Decision

- not yet accepted
