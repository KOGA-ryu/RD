- status: scratch
- canonical_for: scratch_phase_04_review_packet
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 04 Review Packet

## Purpose

Scratch review aid for phase 04.

This file is not canonical. Use it to accelerate review, not to override:

- [docs/40_task_briefs/completed/task_phase_04_dataset_builder.md](docs/40_task_briefs/completed/task_phase_04_dataset_builder.md)
- [docs/60_reviews/accepted/review_phase_04_dataset_builder.md](docs/60_reviews/accepted/review_phase_04_dataset_builder.md)

## Control-State Read

- phase 04 is accepted in principle for control purposes
- it is no longer an active implementation slice

## Locked Decisions

- first dataset slice uses one `dataset_spec`, one `split_config`, and one `dataset_build`
- split family is bounded and time-aware
- strict inner join on `(ticker, timeframe, as_of_ts)`
- both primary rows and fold-membership rows are first-slice requirements
- null policy is exclusion when required feature or label values are missing
- `observation_id` is derived from final `dataset_build_id | ticker | timeframe | as_of_ts`

## Main Actions Taken

- added `app/dataset_builder/`
- implemented deterministic `dataset_spec`
- implemented deterministic `split_config`
- materialized dataset primary rows and fold memberships
- added typed retrieval by `dataset_build_id` and `observation_id`
- registered dataset objects in lineage
- added verification for payload and lineage truth

## Key Implementation Surfaces

- `app/dataset_builder/materialize.py`
- `app/dataset_builder/artifacts.py`
- `app/dataset_builder/retrieval/`
- `app/dataset_builder/verification.py`
- `tests/dataset_builder/test_dataset_builder_phase_04.py`

## Important Fixes During The Phase

- replaced the initial two-pass artifact write with a one-pass deterministic build
- added explicit incompatible-parent regression for mismatched `canonical_bar_set_id`
- fixed the real review finding where `observation_id` was derived from a provisional `dataset_build_id`
- updated verification to reconstruct and check `observation_id` correctly

## Proof Surface

- deterministic dataset rows and fold memberships
- compatible-parent enforcement
- exact retrieval by build and observation id
- lineage registration and verification
- review regression for final `observation_id` derivation

## Kept Out Of Scope

- training
- train-only transforms
- predictions
- simulation
- broader split families

## Accepted Review Read

- bounded dataset-builder lane is real in code
- the one high review finding was closed before acceptance
