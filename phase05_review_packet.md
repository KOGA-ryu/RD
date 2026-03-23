- status: scratch
- canonical_for: scratch_phase_05_review_packet
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 05 Review Packet

## Purpose

Scratch review aid for phase 05.

This file is not canonical. Use it to accelerate review, not to override:

- [docs/40_task_briefs/completed/task_phase_05_training.md](docs/40_task_briefs/completed/task_phase_05_training.md)
- [docs/60_reviews/accepted/review_phase_05_training.md](docs/60_reviews/accepted/review_phase_05_training.md)

## Control-State Read

- phase 05 is accepted in principle for control purposes
- it is no longer an active implementation slice

## Locked Decisions

- one `dataset_build`
- one fold only: `fold_000`
- fit split: `train`
- report splits: `train` and `test`
- no validation and no final refit
- first model family: repo-internal OLS linear regression
- no train-time transform chain in first slice
- metrics limited to `mae` and `mse`
- semantic parents:
  - `training_run` -> `dataset_build_id`, `training_spec_id`
  - `model_artifact` -> `training_run_id`

## Main Actions Taken

- added `app/training/`
- implemented deterministic `training_spec`
- implemented truthful `training_run`
- materialized JSON `model_artifact`
- persisted bounded metrics
- added typed retrieval for runs and artifacts
- registered training objects in lineage
- added verification for payload drift and lineage drift
- added multi-run retrieval coverage under one training spec

## Key Implementation Surfaces

- `app/training/training_spec.py`
- `app/training/materialize.py`
- `app/training/artifacts.py`
- `app/training/retrieval/`
- `app/training/verification.py`
- `tests/training/test_training_phase_05.py`

## Important Fixes During The Phase

- normalized `none` policy values at the training-spec boundary instead of leaking `NULL`
- zero-normalized near-zero exact-fit train metrics for deterministic persistence
- resolved the real control contradiction by making the slice truly no-selection:
  - `selection_split_names = []`
  - `primary_selection_metric = none`
  - `selection_metric_value = None`

## Proof Surface

- deterministic spec identity
- bounded OLS training correctness
- metrics persistence
- typed-ID retrieval
- multi-run listing by spec and dataset
- lineage registration and verification

## Kept Out Of Scope

- prediction generation
- simulation
- experiment frameworks
- calibration
- broader hyperparameter search

## Accepted Review Read

- bounded training lane is real in code
- the one control contradiction was closed before acceptance
