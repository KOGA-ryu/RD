- status: scratch
- canonical_for: scratch_phase_01_review_packet
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 01 Review Packet

## Purpose

Scratch review aid for phase 01.

This file is not canonical. Use it to accelerate review, not to override:

- [current_phase.md](current_phase.md)
- [docs/40_task_briefs/completed/task_phase_01_market_data.md](docs/40_task_briefs/completed/task_phase_01_market_data.md)
- [docs/60_reviews/accepted/review_phase_01_market_data.md](docs/60_reviews/accepted/review_phase_01_market_data.md)

## Control-State Read

- phase 01 is accepted in principle for control purposes
- it is no longer the active implementation slice
- it is implemented strongly enough that later phases were built on top of it

## Locked Decisions

- canonical ownership moved under `app/market_data/`
- legacy compatibility bridges stayed in `app/retrieval/`, `app/pipeline/`, and `app/services/`
- `raw_market_data_batch`, `canonical_bar_set`, `import_run`, and `rejected_raw_row_log` were kept distinct
- typed IDs were introduced for market-data objects
- `raw_market_data_batch` became a real durable parent boundary before parse
- failed runs kept truthful DB state; completed runs got fuller artifact/registry coverage
- deterministic retrieval stayed narrow:
  - exact key lookup
  - ordered range retrieval
  - stable multi-ticker ordering

## Main Actions Taken

- moved canonical ingest/retrieval ownership into `app/market_data/`
- reduced legacy modules to shim-only bridges
- implemented first-pass artifact materialization and read helpers
- added typed artifact summaries and combined run views
- added completed-run verification across DB, manifests, and payload files
- added typed-ID-backed artifact lookup and a first-class `CanonicalBarSpec`
- added a minimal lineage registry with entries, parent edges, and materialization records
- closed the `raw_market_data_batch` durability gap
- added failed-run registry truth where appropriate
- fixed the DB connection context manager leak that broke broad pytest sweeps

## Key Implementation Surfaces

- `app/market_data/`
- `app/market_data/ingest/`
- `app/market_data/retrieval/`
- `app/market_data/artifact_retrieval.py`
- `app/market_data/artifact_verification.py`
- `app/market_data/lineage_registry.py`
- `app/retrieval/`
- `app/pipeline/`
- `tests/market_data/`

## Important Fixes During The Phase

- deterministic multi-ticker range ordering for price bars
- explicit rejection of bad ticker / bad limit input
- corrected canonical artifact identity so reruns do not drift on DB duplicate-skip counts
- separated verification concerns from retrieval concerns
- corrected semantic checks that initially compared against the wrong counters
- fixed file-descriptor leakage in DB connection handling

## Proof Surface

- focused market-data, retrieval, artifact, and lineage tests
- broad market-data sweep eventually passed cleanly
- phase-01 acceptance sweep ended at `79 passed`

## Kept Out Of Scope

- typed-ID migration across the whole repo before the market-data slice was real
- registry theory before concrete artifact chains existed
- features, labels, datasets, training, predictions, and simulation inside phase 01
- speculative schema redesign beyond the bounded slice

## Likely Review Targets

- phase 01 task/review still live in `active/` as historical review surfaces
- accepted-control state for phase 01 is weaker than phases 03 to 08
- any stale wording that still refers to `symbol` instead of `ticker` in upstream market-data contexts
