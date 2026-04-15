- status: active
- canonical_for: three_machine_runtime
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-05
- owner: shared

# Three-Machine Runtime

## Purpose

This doc defines the intended runtime split for `rudedude` once dedicated Linux hosts are available.

It answers:

- which machine owns which data
- where canonical storage lives by domain
- how data crosses machine boundaries
- what the dev Mac should and should not do

## Topology

`rudedude` runs across three focused machines:

1. one Linux ingest server  
2. one Linux ML box  
3. one dev Mac  

The role split is deliberate:

- the ingest server owns market-data acquisition and canonical market-data storage
- the ML box owns downstream research and ML artifacts
- the Mac stays focused on code, UI work, and tiny sample data

## Canonical Ownership

### Ingest server is canonical for market data

The ingest server owns:

- Massive credentials
- raw Massive downloads
- staged tick-derived daily bars
- imported market-data SQLite DB
- `market_data_artifacts`
- nightly and bootstrap ingest reports
- published immutable market snapshots

This machine is the only place where canonical market-data ingestion runs.

### ML box is canonical for downstream ML artifacts

The ML box owns:

- pulled immutable market snapshots
- mutable local workspace clones derived from one chosen market snapshot
- feature, label, dataset, training, prediction, and simulation artifacts
- local SQLite DBs used for downstream ML work

The ML box does not own Massive credentials and does not run raw market-data ingest.

### Dev Mac is non-canonical

The Mac keeps:

- repo code
- fixtures
- tiny sampled snapshots when needed

The Mac must not become a canonical storage location for market or ML artifacts.

## Machine Boundary

The boundary between ingest and ML is an immutable market snapshot.

A market snapshot contains:

- one copied market-data SQLite DB
- one copied `market_data_artifacts/` tree
- one manifest
- one completion marker

The snapshot must not include:

- raw download cache
- staged directories
- logs
- lock/state files
- downstream ML artifacts

## Storage Rules

- do not open a live SQLite DB over a network mount
- do not point the Mac or ML box at the ingest server’s live DB path
- the ML box must pull completed snapshots and work locally
- snapshot publication is provenance, not semantic identity
- typed IDs, manifests, and lineage meaning do not change across machines

## Operational Flow

### Ingest server

1. run `nightly-massive-precheck`  
2. run `nightly-massive` or `bootstrap-massive-backfill`  
3. run `market-snapshot-export --skip-if-no-change`  

### ML box

1. run `market-snapshot-sync`  
2. run `ml-workspace-refresh`  
3. run downstream feature/label/dataset/training/prediction/simulation workflows against the local workspace  

### Dev Mac

- run code and UI work
- inspect tiny local samples if needed
- trigger remote jobs through shell/SSH when necessary

## Control Rule

If a proposed change:

- makes the Mac a canonical data store
- requires live remote SQLite access over mounted storage
- mixes canonical market-data ownership into the ML box
- or pushes downstream ML artifacts back into the ingest server by default

then it conflicts with the intended runtime split.
