- status: active
- canonical_for: execution_v1_cli_first_paper_first_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Review: Execution v1 - CLI First, Paper First

## Review Metadata

- review_id: `review_execution_v1_cli_first_paper_first`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/active/task_execution_v1_cli_first_paper_first.md](../../40_task_briefs/active/task_execution_v1_cli_first_paper_first.md)
- reviewed_on: `2026-04-15`
- reviewer: `Codex`
- change_window: `execution-v1 smoke-local closeout: isolated copied-DB execution smoke harness and forensic blocker reporting`

## Review Status

This review is `active`.

This slice is code-bearing. The bounded execution v1 tranche now exists in repo code as:

- nested `execute` CLI commands
- `execution_run` materialization and lineage registration
- SQLite-backed execution journal tables
- deterministic `execution_run_id`, `idempotency_key`, and broker-safe `client_order_id`
- `fake_paper` submission, status, reconcile, and cancel flow
- Alpaca paper plan/submit/reconcile/cancel flow
- IBKR paper plan/submit/reconcile/cancel flow
- broker account snapshots for plan-time and submit-time truth
- broker instrument mapping cache for IBKR `conid` resolution
- broker-native `broker_order_id` persistence plus append-only fill/event projection
- `execute smoke-local` local smoke harness for copied-DB rule-baseline-to-fake-paper acceptance

## Packet Truth

The packet now locks these execution truths:

- execution v1 is CLI-first and paper-first
- execution consumes deterministic strategy outputs; it does not reinterpret strategy truth
- `order_intent` is the first durable execution boundary
- journaling and reconciliation are first-class execution requirements, not optional logging
- broker adapters remain thin and swappable
- Alpaca is the first implemented paper adapter
- IBKR is the second implemented paper adapter
- smoke-local is a control harness that exercises existing execution semantics; it does not author new persistent execution truth

## Current Truth

The repo already carries:

- deterministic strategy outputs and simulation artifacts suitable as execution inputs
- artifact identity patterns and downstream reporting surfaces
- active promotion and hardening doctrine for rule and ML lanes

The repo now carries:

- execution journal tables
- execution service code and typed IDs
- `fake_paper` adapter
- reconcile-owned fills and execution events
- Alpaca paper adapter
- IBKR paper adapter
- isolated copied-DB smoke path that writes a forensic report for both blocked and completed runs

The repo does not yet carry:

- live broker integration
- fees or streaming execution updates
- a live repo market-data parent that currently satisfies the smoke harness month-end anchor floor

That means execution is now a real scaffolding lane in this slice, not merely a planning/control packet, but it still remains broker-neutral and paper-only.

## Smoke-Local Closeout

The smoke-local tranche is accepted as a local acceptance harness:

- it copies the source DB before schema compatibility repair or generated artifact writes
- it limits automatic parent selection to consumable `cbs_*` and `mhs_*` parents
- it treats month-end anchor count as the primary preflight gate
- it writes `smoke_report.json` with source DB path, copied DB path, source DB fingerprint, selected parent, blockers, schema repair action, artifact IDs when present, execution run ID when present, and final cash/fill summary when completed
- passing preflight exercises rule baseline, simulation, fake-paper plan, validate, submit, and reconcile

Current live-DB result:

- `data/db/stock_data.sqlite3` currently blocks because feasible parents do not satisfy the required month-end anchor floor.
- This is a data-readiness blocker, not an execution-engine failure.

## Validation Notes

This slice ran, at minimum:

- `./.venv/bin/pytest -q tests/test_execution.py`
- `./.venv/bin/pytest -q tests/test_execution_smoke.py`
- `python3 -m compileall app tests`
- `python3 scripts/validate_docs.py`

Expected result for acceptance:

- targeted execution tests pass
- live control docs reflect execution tranche-1 as implemented scaffolding
- execution remains honest about the absence of real broker adapters
