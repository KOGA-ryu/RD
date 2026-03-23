- status: scratch
- canonical_for: scratch_phase_02_review_packet
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 02 Review Packet

## Purpose

Scratch review aid for phase 02.

This file is not canonical. Use it to accelerate review, not to override:

- [current_phase.md](current_phase.md)
- [docs/40_task_briefs/completed/task_phase_02_feature_store.md](docs/40_task_briefs/completed/task_phase_02_feature_store.md)
- [docs/60_reviews/accepted/review_phase_02_feature_store.md](docs/60_reviews/accepted/review_phase_02_feature_store.md)

## Control-State Read

- phase 02 is accepted in principle for control purposes
- it is no longer the active implementation slice

## Locked Decisions

- public phase-02 semantics use `ticker`, not `symbol`
- first feature family only:
  - `close_lag_1`
  - `close_lag_5`
  - `return_1`
  - `return_5`
  - `rolling_mean_5`
  - `rolling_std_5`
- row grain is `(ticker, timeframe, as_of_ts)`
- observed-bar-count semantics, not calendar-lag semantics
- warmup policy is `exclude_row`
- non-positive or non-finite referenced closes fail materialization
- `rolling_std_5` uses population stddev with `ddof = 0`
- retrieval is typed-ID only
- semantic parents stay exactly:
  - `canonical_bar_set_id`
  - `feature_spec_id`
- canonical float serialization is explicit and deterministic

## Main Actions Taken

- added `app/feature_store/`
- implemented first-class `FeatureSpec`
- implemented deterministic IDs and float serialization
- materialized durable `feature_set` artifacts and DB rows
- added typed retrieval for rows and summaries
- registered `feature_spec` and `feature_set` in lineage
- added verifiers for payload drift, lineage drift, and batch verification
- cleaned the public API so public reads return typed rows instead of raw JSON payloads

## Key Implementation Surfaces

- `app/feature_store/feature_spec.py`
- `app/feature_store/materialize.py`
- `app/feature_store/artifacts.py`
- `app/feature_store/retrieval/`
- `app/feature_store/verification.py`
- `tests/feature_store/test_feature_store_phase_02.py`

## Important Fixes During The Phase

- canonical float serialization was made explicit to avoid rebuild brittleness
- duplicate canonical parent observation keys became explicit build failures
- compatibility checks were locked against current phase-01 canonical-bar manifest fields
- multi-parent behavior under one spec was proven with a second fixture tree

## Proof Surface

- fixed-fixture correctness for all six features
- point-in-time safety
- warmup exclusion behavior
- deterministic rebuild identity
- typed-ID retrieval
- registry edges and materialization records
- verifier coverage for payload and lineage drift

## Kept Out Of Scope

- labels
- split logic
- dataset joins
- train-time fitting transforms
- training, predictions, and simulation
- feature execution runs as semantic parents

## Likely Review Targets

- phase 02 review/task remain in `active/` for review history
- control acceptance is weaker than phases 03 to 08
- any remaining contract wording that still implies `symbol` on the feature/dataset boundary
