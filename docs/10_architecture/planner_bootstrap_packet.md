- status: active
- canonical_for: planner_bootstrap_packet
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-12
- owner: shared

# Planner Bootstrap Packet

## Purpose

This file is the compact bootstrap packet for a fresh `Planner Dex` thread.

It exists so planning can restart from a clean context window without reloading an oversized chat transcript.

This file is not a replacement for the canonical mission, architecture, contract, task-brief, or review docs.

It is a routing packet that points Planner Dex at the current working truth.

## What Planner Dex Should Assume

- the repo is operational, not greenfield
- the NAS runtime is real and active
- the market-data ingest lane now runs on the NAS, not on the Mac
- the repo has an explicit three-role working model:
  - `Planner Dex`
  - `Builder Dex`
  - `Librarian Dex`
- `Librarian Dex` is a first-class infrastructure role and may outrank immediate build work when librarian-system improvement creates more leverage

## Current Live Context

As of `2026-04-12`:

- the NAS at `Picard` is the canonical overnight market-data runner
- the NAS runtime and runner wrappers are documented in:
  - [qnap_nas_ingest_runtime.md](qnap_nas_ingest_runtime.md)
- a widened `bootstrap-massive-backfill` run was started on the NAS using the existing trading-day queue logic
- the run was started with `TARGET_TRADING_DAYS=120`
- the run was downloading raw Massive data and feeding it through the normal `rudedude` staging/import path

This packet should not be treated as the live operational status board.

Before making planning decisions that depend on runtime state, re-check the NAS runner directly.

## Current Role Model

The canonical role definition is:

- [three_dex_operating_model.md](three_dex_operating_model.md)

Planner Dex should operate with these assumptions:

- every meaningful task begins with a `Task Brief`
- Builder Dex owns implementation, testing, and verification
- Librarian Dex owns source packs, build documentation, wiki maintenance, and librarian-system improvement logs
- Builder Dex escalates and blocks when a brief is unsafe or incoherent

## Most Likely Next Build Direction

The likely next high-value build lane is:

- data validation and data-quality testing for the now-live ingest/output path

That means validating more than “the command ran.”

The next serious work likely needs to prove:

- expected trade-date coverage
- expected symbol coverage
- imported row shape and continuity
- OHLC and volume sanity
- staged-to-imported consistency
- snapshot and artifact integrity

This should be treated as the default next planning direction unless fresher runtime evidence or a higher-priority librarian issue overrides it.

## Planner Dex Reading Order

Start here for a fresh thread:

1. [current_control_state.md](current_control_state.md)
2. [program_map.md](program_map.md)
3. [promotion_frontier.md](promotion_frontier.md)
4. [../doc_index.md](../doc_index.md)
5. [three_dex_operating_model.md](three_dex_operating_model.md)
6. [qnap_nas_ingest_runtime.md](qnap_nas_ingest_runtime.md)
7. the active task brief under [../40_task_briefs/active/](../40_task_briefs/active/)
8. the active review under [../60_reviews/active/](../60_reviews/active/)

If the task is source-heavy, Planner Dex should also route through Librarian Dex before Builder Dex starts.

## Planner Dex Handoff Rules

Planner Dex should keep the next thread lean by treating:

- repo docs as durable truth
- NAS/wiki as durable source truth
- the thread as a temporary working conversation only

Planner Dex should carry forward only:

- current control state
- current runtime state
- the active role model
- the next target slice
- the real blockers and risks

Planner Dex should not carry forward:

- exploratory back-and-forth that is already reflected in docs
- shell mistakes
- stale intermediate plans
- repeated explanations of now-canonical decisions

## Trigger To Refresh This Packet

Refresh this file when any of the following change materially:

- the active role model
- the canonical runtime split
- the next likely build direction
- the active task brief or active review
- the main operational machine for ingest

## Control Rule

If a new planner thread starts to depend more on old chat history than on:

- `current_control_state.md`
- `program_map.md`
- `promotion_frontier.md`
- the active task brief
- the active review
- the canonical architecture docs
- the NAS/wiki source system

then planning has drifted away from the intended workflow and this packet should be refreshed before more work continues.
