- status: active
- canonical_for: post_phase_hardening_nightly_massive_ingest_safety_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-04
- owner: shared

# Task: Post-Phase Hardening - Nightly Massive Ingest Safety

## Objective

Implement a bounded overnight Massive ingest runner that can safely queue missing recent dates, download/stage/import them sequentially, continue past per-date failures, and prune old successful raw/staged files to reduce disk-fill risk.

The bounded outcome is:

- one `nightly-massive` operational entrypoint
- one bounded missing-trading-day backlog policy
- one lock + disk-guard policy that blocks unsafe unattended execution
- one per-run JSON report surface for audit
- one age-based prune policy for successful raw/staged data only

## Why This Task Exists

The repo already has manual and semi-resumable Massive helpers, but they still require an explicit date list and do not yet provide unattended queueing, disk guardrails, or per-run operational reports.

That makes “run while I sleep” possible only with manual babysitting and leaves open the main disaster risk for this repo’s local data workflow:

- unbounded raw/staged file growth on disk

This task exists to add one safe unattended operational lane without widening into broader market-data redesign or cloud job orchestration.

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- active review: [../../60_reviews/active/review_post_phase_hardening_nightly_massive_ingest_safety.md](../../60_reviews/active/review_post_phase_hardening_nightly_massive_ingest_safety.md)
- related question packet: none

## Task Class

- dominant class: code-bearing
- allowed secondary work: one narrow control-sync update and one operational-doc update for the new overnight runner

## Scope

### In Scope

1. add one app-owned overnight Massive runner with:
   - recent-backlog queue discovery
   - one-run lock protection
   - free-space guardrails
   - per-date continue-on-failure behavior
   - per-run JSON reporting
2. add one age-based prune workflow for successful raw/staged data older than the configured retention window
3. add one shared NYSE trading-day helper surface so backlog discovery and market-session staging use the same calendar rules
4. add one CLI route and one macOS `launchd` template for scheduled execution
5. add targeted tests for backlog selection, lock/disk safety, prune behavior, and continue-on-failure execution

### Out Of Scope

- changing canonical market-data artifact identity
- changing `import_run` truth semantics
- widening into DuckDB, backtesting, or unrelated CLI work
- replacing launchd with a full daemon or watcher
- cloud queue infrastructure

## Canonical Inputs

- [../../../current_phase.md](../../../current_phase.md)
- [../../../endgame.md](../../../endgame.md)
- [../../doc_index.md](../../doc_index.md)
- [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- [../../10_architecture/storage_strategy.md](../../10_architecture/storage_strategy.md)
- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
- [../../20_contracts/raw_market_data_batch.md](../../20_contracts/raw_market_data_batch.md)
- [../../repo_hygiene.md](../../repo_hygiene.md)
- [../../60_reviews/active/review_post_phase_hardening_nightly_massive_ingest_safety.md](../../60_reviews/active/review_post_phase_hardening_nightly_massive_ingest_safety.md)

## Semantic-Entry Versus Materialization-Provenance Impact

### Semantic-entry surfaces touched

- none intended

### Materialization-provenance surfaces touched

- overnight operational runner code
- run-report JSON output
- launchd scheduling template
- this task brief and active review

### Rule

Do not let overnight execution metadata redefine market-data artifact semantics.

## Contracts Touched

- [../../20_contracts/import_run.md](../../20_contracts/import_run.md)
  - rely only
- [../../20_contracts/raw_market_data_batch.md](../../20_contracts/raw_market_data_batch.md)
  - rely only

## Architecture Touched

- [../../10_architecture/storage_strategy.md](../../10_architecture/storage_strategy.md)
  - rely only

## Files Expected To Change

- `app/market_data/`
- `app/cli/`
- `tests/`
- `scripts/README.md`
- one `launchd` template under `scripts/`
- `current_phase.md`
- `docs/doc_index.md`
- this task brief and the active review

## Files Not Expected To Change

- `app/market_data/import_runner.py`
- `app/market_data/artifacts.py`
- `app/duckdb_support/`
- `app/backtesting/`

## Constraints

- no daemon or watcher in v1
- one nightly run only
- one process at a time
- prune only successful raw/staged data older than retention
- never auto-delete DB files
- continue past per-date failures but fail the overall run if any date fails
- repo-relative links only in docs

## Validation Required

- targeted pytest for overnight runner behavior
- targeted pytest for CLI routing
- full repo pytest

## Risks

- deleting raw/staged data that is not truly safe to prune
- lock behavior falsely blocking safe runs or allowing concurrent runs
- low-disk checks happening too late
- overnight execution polluting canonical semantics with runtime metadata

## Deliverables

1. one overnight Massive runner
2. one shared NYSE backlog helper surface
3. one lock + disk-guard implementation
4. one per-run report surface
5. one launchd template
6. targeted tests and updated operational docs

## Done Means

This task is done only when:

- the overnight runner can queue missing recent trading days without a hand-written date list
- unsafe low-disk and concurrent-run situations are blocked
- old successful raw/staged files can be pruned without touching DB state
- per-date failures are recorded and do not stop later dates in the same run
- tests prove the above behavior directly

## Handoff Output

- one runnable `nightly-massive` entrypoint
- one launchd template for nightly `01:00` execution
- one JSON report path for each overnight run
- one clear next step for any remaining operational hardening

## Cleanup Required

- update `current_phase.md` and `docs/doc_index.md` to point to this slice
- keep this review/task pair aligned while the overnight slice is active

## Control Rule

If a proposed change:

- weakens artifact lineage
- changes semantic artifact identity
- expands this slice into a daemon or cloud scheduler
- deletes data that is not explicitly safe to prune
- or widens into unrelated CLI/backtesting/DuckDB work

then it is out of scope for this task.
