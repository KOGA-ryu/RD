- status: active
- canonical_for: execution_v1_cli_first_paper_first_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Task Brief: Execution v1 - CLI First, Paper First

## Objective

Implement the first bounded execution slice for `rudedude` as a CLI-first, paper-first U.S. equity execution system.

This active slice now owns the tranche-3 code path that turns deterministic monthly rebalance targets into journaled `order_intent` rows, `fake_paper`, Alpaca paper, and IBKR paper submissions, reconcile-owned fills, and `execution_result` truth without widening into live-execution bravado or strategy reinterpretation.

The smoke-local closeout adds a local forensic acceptance harness for this execution lane. It does not change contract-level execution truth: it exercises the existing `execution_run` and journal semantics against an isolated copied DB.

## Scope

This tranche is bounded to:

- deterministic execution pipeline:
  - `prediction_artifact -> target_portfolio -> order_intent -> risk_checks -> execution_plan -> broker_adapter -> acknowledgements/fills -> execution_result -> journal`
- SQLite-backed immutable execution journaling in the primary repo store
- DuckDB remains downstream reporting/query infrastructure, not the tranche-1 execution writer
- deterministic `run_id`, `idempotency_key`, and broker-facing client IDs
- CLI-first operator workflow
- paper-first broker support
- Alpaca adapter first
- IBKR adapter second
- monthly rebalance, U.S. equity, long-only basket execution only

## Non-Goals

This slice does not authorize:

- live trading by default
- intraday alpha execution
- options, futures, crypto, or non-U.S. equity execution
- smart-routing research
- cost-model realism beyond basic broker acknowledgements and fill capture
- strategy reinterpretation or promotion-lane rule changes
- UI-first execution control planes

## Required Control Questions

This code slice must answer, explicitly:

1. what exact artifact and journal boundaries separate target construction from broker submission
2. how idempotency is enforced across reruns, retries, and broker ambiguity
3. how paper trading is kept operationally useful without pretending it is performance truth
4. how reconciliation turns broker responses into deterministic journal truth rather than “best effort” logs

## Canonical Execution Posture

Execution v1 must stay explicit about timing and tradability:

- supported venue scope: `us_equity`
- control plane: `cli_first`
- environment posture: `paper_first`
- rebalance cadence: `monthly`
- `decision_ts = month_end_close`
- `action_ts = next_trading_day_open`
- execution price basis: `tradable_raw_basis`

Execution v1 must not silently substitute adjusted analytics values into broker-facing order sizing or order payloads.

## Required Pipeline Law

This slice must preserve this pipeline exactly:

1. consume deterministic strategy output
2. build target portfolio without broker side effects
3. resolve current broker portfolio truth
4. compute trade deltas
5. emit immutable `order_intent`
6. perform risk checks and validation
7. submit through broker adapter
8. track acknowledgements, state transitions, and fills
9. reconcile against broker truth
10. persist `execution_result` and journal rows

Order submission must not be the first durable boundary. `order_intent` is the first durable execution boundary.

## Required Canonical Objects

This slice formalizes at least these durable objects:

- `execution_run`
- `order_intent`
- `execution_result`
- `execution_event`
- `execution_fill`

Required `order_intent` truths include:

- `order_intent_id`
- `run_id`
- `decision_ts`
- `action_ts`
- `prediction_artifact_id`
- `simulation_run_id` when available
- `strategy_family`
- strategy variant identity
- `broker`
- `account_alias`
- `symbol`
- `side`
- `qty` or `notional_usd`
- `order_type`
- `time_in_force`
- `client_order_id`
- `idempotency_key`
- `submit_not_before_ts`
- `submit_deadline_ts`
- `intent_status`
- `intent_block_reason`
- `broker_payload_json`

Required `execution_result` truths include:

- `execution_result_id`
- `run_id`
- `order_intent_id`
- `broker`
- `account_id`
- `broker_order_id`
- `client_order_id`
- `execution_status`
- `submitted_ts`
- `accepted_ts`
- `last_update_ts`
- `terminal_ts`
- `requested_qty`
- `requested_notional_usd`
- `filled_qty`
- `filled_avg_price`
- `filled_notional_usd`
- `reconciliation_status`
- `broker_raw_json`
- `result_hash`

## Required Identity and Idempotency Law

This slice must lock:

- `run_id` is immutable per execution session
- `idempotency_key` is deterministic per intended trade
- broker-facing client IDs are deterministic projections of `idempotency_key`
- retries must query by broker-facing client ID before re-submitting after ambiguous failures
- duplicate-prevention must exist both in code and in SQLite uniqueness constraints

This slice must not author a second independent broker-idempotency truth that can drift from internal execution identity.

## Required Broker Boundary

The broker adapter must remain thin and swappable.

Required broker-neutral operations:

- `validate_connectivity`
- `get_account_state`
- `list_open_orders`
- `submit_orders`
- `get_order_status`
- `cancel_order`
- optional `stream_order_updates`

Adapter order for later real-broker work:

- Alpaca first
- IBKR second

This slice must keep broker auth and payload shapes out of strategy logic while preserving one internal execution model.

## Required Paper-Trading Truth

Paper trading is operational truth for workflow correctness only.

This slice must keep visible:

- `execution_environment = paper | live`
- broker name
- explicit paper/live warnings on execution reports and summaries

This slice must not use paper fills as evidence of strategy quality or production slippage realism.

## Required Timing and Auction Truth

To support next-open execution honestly, this slice must decouple:

- intent creation time
- broker submission window

Execution v1 must support auction-aligned open submission where the broker supports it, but must not claim guaranteed “fill at the open” semantics merely because an intent exists.

Submission windows must fail closed when the selected order type or time-in-force can no longer satisfy the intended action window.

## Required Journal and Storage Truth

Execution journaling must be first-class:

- SQLite transactions for write batches
- uniqueness constraints for idempotency
- append-heavy event/fill journaling
- deterministic exportability for audit

Execution journaling is not optional debug logging. It is the canonical execution truth surface.

## Smoke-Local Control Harness

The current local smoke harness is `execute smoke-local`.

It must remain a control and acceptance harness, not a new execution contract:

- copy the source DB into an isolated smoke run directory
- run prediction schema compatibility repair against the copied DB only
- select only repo-consumable market-data parents:
  - `cbs_*`
  - `mhs_*`
- treat month-end anchor count as the primary preflight blocker
- write forensic `smoke_report.json` on both blocked and completed runs
- on passing preflight, run:
  - rule baseline
  - simulation
  - fake-paper plan
  - validate
  - submit
  - reconcile

Current live repo data truth:

- `data/db/stock_data.sqlite3` is currently blocked for smoke completion because feasible parents do not satisfy the required month-end anchor floor.
- This is a data-readiness blocker, not an execution-engine failure.

## Inputs

Use these current repo truths as prerequisites:

- [../../10_architecture/current_control_state.md](../../10_architecture/current_control_state.md)
- [../../10_architecture/program_map.md](../../10_architecture/program_map.md)
- [../../10_architecture/promotion_frontier.md](../../10_architecture/promotion_frontier.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)

## Review Pair

Use [../../60_reviews/active/review_execution_v1_cli_first_paper_first.md](../../60_reviews/active/review_execution_v1_cli_first_paper_first.md) as the live review pair for this packet.
