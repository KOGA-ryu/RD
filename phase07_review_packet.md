- status: scratch
- canonical_for: scratch_phase_07_review_packet
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 07 Review Packet

## Purpose

Scratch review aid for phase 07.

This file is not canonical. Use it to accelerate review, not to override:

- [docs/40_task_briefs/completed/task_phase_07_simulation.md](docs/40_task_briefs/completed/task_phase_07_simulation.md)
- [docs/60_reviews/accepted/review_phase_07_simulation.md](docs/60_reviews/accepted/review_phase_07_simulation.md)

## Control-State Read

- phase 07 is accepted in principle for control purposes
- it is no longer an active implementation slice

## Locked Decisions

- one `prediction_artifact` parent per simulation run
- replay source resolves from one upstream `canonical_bar_set_id`
- first bounded family only:
  - `threshold_long_only`
  - `market_next_bar_open`
  - `full_fill_next_bar_open`
  - `all_in_single_position`
  - `close_on_last_available_bar`
- prediction becomes actionable at the next observed bar open
- no same-bar action was introduced

## Main Actions Taken

- added `app/simulation/`
- implemented deterministic `simulation_spec`
- implemented truthful `simulation_run`
- materialized:
  - decision log
  - order log
  - fill log
  - trade ledger
  - position timeseries
  - portfolio timeseries
  - summary metrics
- added typed retrieval for runs and key payloads
- registered simulation objects in lineage
- added verification for payload and lineage drift
- added a second-parent simulation scenario

## Key Implementation Surfaces

- `app/simulation/simulation_spec.py`
- `app/simulation/materialize.py`
- `app/simulation/artifacts.py`
- `app/simulation/retrieval/`
- `app/simulation/verification.py`
- `tests/simulation/test_simulation_phase_07.py`

## Important Fixes During The Phase

- phase 07 did not start until the `prediction_available_ts` blocker was resolved
- alternate-parent simulation exposed a `fill_notional` serialization edge; canonical serialization was tightened so artifact payloads and DB rows agree exactly

## Proof Surface

- decision timing and next-bar-open fill timing
- typed-ID retrieval
- parent-scoped listing by prediction artifact and simulation spec
- lineage registration and verification
- bounded dependency sweeps stayed green

## Kept Out Of Scope

- live execution
- broker integration
- broader analytics-platform work
- prediction generation inside simulation

## Accepted Review Read

- bounded simulation lane is real in code
- no remaining implementation finding was left open at acceptance time
- commit `b04a28f` captured the accepted phase-07 plus phase-08 state
