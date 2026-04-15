- status: active
- canonical_for: reference_machine_builds
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-05
- owner: shared

# Reference Machine Builds

## Purpose

This file records the current reference hardware targets for the two dedicated Linux machines in the `rudedude` runtime:

1. the canonical ingest server
2. the canonical ML box

It exists so the repo has one place that captures the intended future hardware shape without mixing those notes into the active runtime or contract docs.

These are reference builds, not a requirement for current development on existing machines.

## Build 1: Dedicated Ingest Server

### Role

This machine is canonical for market data.

It owns:

- Massive credentials
- raw downloads
- staged daily-bar outputs
- canonical market-data SQLite DB
- `market_data_artifacts`
- nightly/bootstrap reports
- published immutable market snapshots

### Target Build

- CPU: Intel `Core i5-14500`
- Motherboard: Supermicro `X13SAE-F`
- RAM: `64GB ECC` as `2 x 32GB Kingston Server Premier KSM56E46BD8KM-32HA`
- Fast storage: `2 x 2TB WD Red SN700 NVMe` mirror
- Bulk storage: `6 x 24TB Seagate IronWolf Pro` in RAIDZ2
- Case: Fractal `Define 7 XL`
- PSU: quality `650W 80+ Gold`
- Cooler: Noctua `NH-U12S` class

### Why This Shape

- prioritize reliability and expansion over maximum CPU
- keep the live DB, `market_data_artifacts`, logs, and OS on mirrored NVMe
- keep raw/staged/snapshot/archive data on the bulk pool
- use ECC and a workstation/server board because this machine is the canonical market-data store

### Working Budget

- approximate CAD subtotal before tax: `CA$9,000`
- realistic landed total with tax: roughly `CA$10,000-CA$10,500`

## Build 2: Dedicated ML Box

### Role

This machine is canonical for downstream ML artifacts.

It owns:

- pulled immutable market snapshots
- mutable local ML workspaces cloned from one chosen snapshot
- feature, label, dataset, training, prediction, and simulation artifacts
- local SQLite DBs used for downstream ML workflows

It does not own Massive credentials and does not run raw market-data ingest.

### Target Build

- GPU: NVIDIA `RTX 5080 16GB`
- CPU: AMD `Ryzen 9 9950X`
- Motherboard: ASUS `ProArt X870E-Creator`
- RAM: `64GB DDR5` to start, with headroom to go higher later
- Storage: `2 x 4TB NVMe`
- PSU: Corsair `RM1000e`
- Case: Fractal `Meshify 2 XL`
- Cooler: Noctua `NH-D15` class

### Why This Shape

- optimize for local feature builds, dataset generation, training, and evaluation
- keep the ML box all-flash rather than spending on bulk HDD capacity
- prioritize GPU, RAM, and fast local NVMe because the ML box works from pulled snapshots and local mutable workspaces

### Working Budget

- approximate CAD subtotal before tax: `CA$5,400`
- realistic landed total with tax: roughly `CA$6,000`

## Control Notes

- these builds are aligned with [three_machine_runtime.md](three_machine_runtime.md)
- the ingest server is canonical for market data
- the ML box is canonical for downstream ML artifacts
- the dev Mac remains non-canonical
- do not point the ML box or Mac at the ingest server's live SQLite DB over a network mount

## Current Practical Guidance

- use existing hardware first where possible
- treat these as future target builds once the project justifies dedicated boxes
- if only one dedicated machine is added first, add the ingest server first
