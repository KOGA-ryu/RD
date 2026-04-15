- status: active
- canonical_for: program_map
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Program Map

## Purpose

This is the live forward roadmap for the mature `rudedude` repo stage.

The old numbered phase stack remains historical record. It is not the live forward roadmap anymore.

Use:

- [current_control_state.md](current_control_state.md) for what is active right now
- [promotion_frontier.md](promotion_frontier.md) for candidate-level promotion truth
- [../../roadmap.md](../../roadmap.md) for the historical phase-order record only

## Lane-State Vocabulary

Use these lane states only:

- `scaffolding`
- `provisional`
- `promotion_frontier`
- `blocked`
- `promoted`

This doc stays lane-level only. It is not a blocker matrix.

## Live Program Lanes

### Market-Data Truth

- status: `provisional`
- current truth:
  - canonical ingest, market-history assembly, daily-universe reporting, adjusted-parent checks, and readiness/reporting surfaces exist
- current gap:
  - market-data truth is strong enough to support backtesting lanes, but still remains a hardening lane rather than a finished/promoted one

### Rule-Strategy Lane

- status: `promotion_frontier`
- current truth:
  - rule-based baseline and rule-strategy promotion doctrine exist in repo truth
- current gap:
  - variant-level promotion truth remains frontier work, not promoted finality
- detail source:
  - [promotion_frontier.md](promotion_frontier.md)

### ML-Strategy Lane

- status: `promotion_frontier`
- current truth:
  - ML bridge, monthly proxy, exact action-aligned target, promotion doctrine, and walk-forward evaluation now exist in repo truth
- current gap:
  - role truth and readiness truth are explicit, but the frontier is still blocker-driven rather than promoted
- detail source:
  - [promotion_frontier.md](promotion_frontier.md)

### Promotion / Hardening Lane

- status: `provisional`
- current truth:
  - blocker doctrine, readiness semantics, benchmark-preflight truth, and promotion-lane role doctrine exist
- current gap:
  - hardening remains an active cross-cutting lane rather than a finished endpoint

### Execution Lane

- status: `scaffolding`
- current truth:
  - execution v1 now has a real tranche-3 implementation:
    - nested `execute` CLI
    - `execution_run` lineage/materialization
    - SQLite-backed execution journal tables
    - deterministic `idempotency_key` and `client_order_id`
    - `fake_paper` submit/status/reconcile/cancel flow
    - Alpaca paper plan/submit/reconcile/cancel flow
    - IBKR paper plan/submit/reconcile/cancel flow
    - broker account snapshots, submit-time broker preflight, and append-only partial-fill projection
    - `execute smoke-local` copied-DB smoke harness with forensic blocked/completed reports
- current gap:
  - current `data/db/stock_data.sqlite3` smoke completion is blocked by insufficient month-end anchors in feasible parents; this is a data-readiness blocker, not an execution-engine failure
  - no live broker integration and no fee/streaming realism yet

### Observability / UI Lane

- status: `provisional`
- current truth:
  - reporting, inspection, and `duckdb-report` surfaces exist
- current gap:
  - there is no mature first-class UI/control-plane lane yet

## Historical Split

The repo now has two different kinds of forward/backward control docs:

- historical phase stack:
  - `roadmap.md`
  - `docs/30_build_phases/`
  - completed and accepted phase docs
- live program-governance surfaces:
  - `current_control_state.md`
  - `program_map.md`
  - `promotion_frontier.md`

Do not use the old phase stack as the live roadmap for the mature repo stage.
