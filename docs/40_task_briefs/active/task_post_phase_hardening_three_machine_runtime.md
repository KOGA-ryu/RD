- status: active
- canonical_for: post_phase_hardening_three_machine_runtime_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-05
- owner: shared

# Task: Post-Phase Hardening - Three-Machine Runtime

## Objective

Implement the first real three-machine runtime split for `rudedude`:

- Linux ingest server canonical for market data
- Linux ML box canonical for downstream ML artifacts
- dev Mac reduced to code plus tiny samples

The bounded outcome is:

- one immutable market snapshot export surface
- one snapshot sync surface for the ML box
- one local ML workspace refresh surface
- one Linux systemd deployment template set for ingest plus snapshot publication
- one truthful runtime-topology doc for this split

## Scope

### In Scope

1. add one server-side `market-snapshot-export` entrypoint
2. add one ML-side `market-snapshot-sync` entrypoint
3. add one ML-side `ml-workspace-refresh` entrypoint
4. add Linux `systemd` templates for nightly ingest and market snapshot export
5. add one runtime-topology doc that defines canonical ownership and snapshot boundaries
6. add targeted tests for snapshot export, sync, refresh, CLI routing, and template integrity

### Out Of Scope

- migrating away from SQLite
- making the ingest server canonical for downstream ML artifacts
- making the Mac a canonical data store
- live network-mounted SQLite access
- GPU training orchestration

## Contracts And Rules

- typed IDs and lineage semantics stay unchanged
- market snapshots carry provenance only
- raw/staged/log/state remain operational-only on the ingest server
- the ML box works from pulled immutable snapshots, not the ingest server’s live DB

## Validation Required

- targeted snapshot and CLI tests
- template tests
- full repo pytest

## Done Means

This task is done only when:

- the ingest server can publish immutable market snapshots
- the ML box can pull and verify snapshots
- the ML box can create a versioned local workspace from a pulled snapshot
- Linux service templates exist for the ingest-server path
- docs describe the runtime split truthfully
