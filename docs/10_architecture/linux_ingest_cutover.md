- status: active
- canonical_for: linux_ingest_cutover
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-06
- owner: shared

# Linux Ingest Cutover

## Purpose

This doc defines the one-time cutover from the dev Mac to a canonical Linux ingest server.

For the concrete QNAP/NAS runtime currently in use, also read:

- [qnap_nas_ingest_runtime.md](qnap_nas_ingest_runtime.md)

It answers:

- what the Linux box should own from day one
- how to seed Linux from the proven Mac overnight store
- what must not be copied
- how to validate the seed before enabling automation

## Chosen Cutover Shape

The Linux box becomes canonical for:

- nightly and bootstrap market-data ingest
- canonical market-data SQLite storage
- `market_data_artifacts`
- immutable market snapshot publication

The dev Mac becomes non-canonical again after the cutover.

## Canonical Linux Layout

Use one explicit Linux layout:

- repo root: `/srv/rudedude/repo`
- service user/group: `rudedude:rudedude`
- DB path: `/srv/rudedude/data/db/stock_data.sqlite3`
- raw root: `/srv/rudedude/data/raw/massive`
- staged root: `/srv/rudedude/data/staged`
- log root: `/srv/rudedude/data/logs`
- state root: `/srv/rudedude/data/state`
- snapshot root: `/srv/rudedude/data/market_snapshots`

Do not rely on repo defaults during Linux runs. Pass or export explicit Linux roots everywhere.

## Seed Source

Seed Linux once from the Mac's proven overnight market-data store:

- source DB: the Mac's proven overnight SQLite DB
- source artifact root: the sibling `market_data_artifacts/` tree beside that DB

Expected source truth before copy:

- readiness `60/60`
- `60` completed import runs
- `722,965` `price_bars`

## What To Copy

Copy:

- the proven market-data SQLite DB
- the sibling `market_data_artifacts/` tree

Do not copy:

- raw cache
- staged directories
- lock files
- state files
- launchd files

Linux should rebuild and retain its own raw/staged caches after cutover.

## Cutover Procedure

1. Stop all Mac ingest processes and verify no active `nightly-massive` or `bootstrap-massive-backfill` remains.
2. Run final Mac truth checks:
   - `nightly-massive-precheck`
   - `nightly-massive-status`
3. Copy the DB and `market_data_artifacts/` to the Linux canonical paths.
4. On Linux, verify ownership and directory creation for raw, staged, log, state, and snapshot roots.
5. Run Linux truth checks against the seeded DB:
   - `nightly-massive-precheck`
   - `nightly-massive-status`
   - DB count checks
6. Run one manual Linux `nightly-massive`.
7. Run one manual Linux `market-snapshot-export --skip-if-no-change`.
8. Enable the Linux nightly systemd timer only after the manual validation passes.
9. After the timer is enabled, do not run market-data ingest on the Mac against the canonical lane again.

## Linux Automation Rule

The Linux nightly systemd service should:

1. run `nightly-massive`
2. if ingest succeeds, run `market-snapshot-export --skip-if-no-change`

Snapshot export should be chained to the nightly ingest service rather than scheduled as an independent fixed-time timer.

Keep the standalone market snapshot service template for:

- manual exports
- recovery runs
- ad hoc validation

## Acceptance Checks

The cutover is accepted only if:

- Linux readiness remains `60/60` immediately after the seed
- Linux DB counts match the seeded Mac baseline exactly
- the first Linux nightly run returns `no_work` or one valid new trading day
- rerunning Linux nightly ingest does not create duplicate imports
- snapshot export creates a valid snapshot once, then returns `no_change` on an immediate rerun
- the Mac is no longer used as a canonical ingest writer
