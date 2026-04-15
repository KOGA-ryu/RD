- status: active
- canonical_for: execution_runs_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Contract: Execution Runs

## Purpose

The execution layer consumes strategy-facing monthly rebalance prediction artifacts, plans target portfolios on a raw tradable basis, emits durable execution journal rows, and records broker-facing workflow truth without reinterpreting strategy or promotion semantics.

In tranche 3, execution is:

- CLI-first
- paper-first
- `fake_paper` plus Alpaca paper and IBKR paper
- U.S. equity only
- monthly rebalance only
- long-only only

## Non-Goals

The execution layer does not:

- generate strategy selections
- reinterpret promotion readiness
- invent execution assumptions missing from the declared contract
- guarantee production broker behavior from paper fills
- infer live broker state from simulation outputs
- support intraday, options, futures, crypto, or non-U.S. equity execution in tranche 1

## Artifact Name

`execution_run`

## Identity And Runtime Boundary

`execution_run` is an execution-scoped durable run record.

Equivalent reruns with the same:

- `prediction_artifact_id`
- optional `simulation_run_id`
- `account_alias`
- planned target basket
- emitted `order_intent` rows

may reproduce the same planning payloads and `content_hash`, but they must still receive distinct `execution_run_id` values.

Runtime audit metadata must not influence `content_hash`.

## Direct Parents

An `execution_run` is derived from:

- exactly one `prediction_artifact`
- optionally one `simulation_run`, but only when it references the same `prediction_artifact`

The execution layer must not silently reinterpret other upstream objects as execution parents.

## Input Acceptance Contract

Execution may consume only strategy-facing monthly rebalance prediction artifacts.

Accepted in tranche 1:

- `rule_strategy`
- `rule_baseline`

Structurally allowed but fail-closed until tradable pricing resolves:

- strategy-facing ML monthly projection artifacts

Rejected in tranche 3:

- ordinary model-output prediction artifacts
- artifacts without `decision_ts`
- artifacts without `prediction_available_ts <= decision_ts`
- artifacts without `basket_target_count`
- artifacts whose raw tradable pricing cannot be resolved

## Planning Contract

Execution planning must:

1. resolve current account state
2. choose the latest plannable `decision_ts` with a next tradable `action_ts`
3. value current positions at raw close on `decision_ts`
4. build an equal-weight target basket
5. floor to integer target shares
6. emit durable `target_portfolio_rows`
7. emit durable `order_intent` rows

Tranche-3 planning price:

- `planning_reference_price_basis = raw_decision_close`

Tranche-3 fill price:

- raw open at `action_ts`

Execution must fail closed if raw tradable prices are unresolved.

## Required Run Fields

`execution_run` must persist at least:

- `execution_run_id`
- `prediction_artifact_id`
- `simulation_run_id` when present
- `account_alias`
- `broker`
- `execution_environment`
- `decision_ts`
- `action_ts`
- `planning_reference_ts`
- `planning_reference_price_basis`
- `strategy_family`
- `strategy_variant`
- `score_semantics`
- `basket_target_count`
- `intent_count_total`
- `blocked_intent_count_total`
- `submission_status`
- `reconciliation_status`
- `content_hash`
- `created_at`
- `completed_at`

## Journal Boundary

`execution_run` is the top-level typed object.

Row-level journal truth is downstream and durable, but not a separate top-level artifact family:

- `target_portfolio_rows`
- `order_intents`
- `execution_results`
- `execution_events`
- `execution_fills`

`order_intent` is the first durable execution boundary.

Order submission must not be the first durable boundary.

## Idempotency Contract

Execution must preserve:

- immutable `execution_run_id`
- deterministic `idempotency_key`
- deterministic broker-safe `client_order_id`

In tranche 3, `client_order_id` is a projection of `idempotency_key`. It must not become an independently authored truth surface.

The first broker acknowledgement must also persist `broker_order_id` as a separate broker-authored identity.

## Reconciliation Contract

In tranche 3:

- `fake_paper` still writes acknowledgements on submit and owns fills on reconcile
- Alpaca paper captures plan-time and submit-time broker snapshots separately
- Alpaca submit must run a submit-time broker preflight before any order leaves the repo
- Alpaca reconcile projects status and cumulative fills from append-only broker observations
- IBKR paper captures plan-time and submit-time broker snapshots separately
- IBKR submit must resolve unique `conid` mappings and run a submit-time broker preflight before any order leaves the repo
- IBKR reconcile projects status and fills from append-only broker observations
- sells reconcile first
- buys reconcile second in deterministic order:
  - `selection_rank ASC`
  - `symbol ASC`
- no negative cash
- no margin
- no shorts

If a buy cannot be funded at the actual raw open:

- the result must fail with `insufficient_cash_at_reconcile`
- positions and cash must remain unchanged for that leg

If the raw open at `action_ts` is missing or invalid:

- the result must fail with `missing_action_open_price`
- there must be no fallback to close, midpoint, or prior close

## State Separation Contract

Planning-state truth and execution-state truth must stay separate.

`order_intent.intent_status` is planning-state only:

- `queued`
- `validated`
- `blocked`

Blocked intents do not produce `execution_result` rows.

`execution_result.execution_status` is runtime-state only:

- `submitted`
- `filled`
- `cancelled`
- `failed`

## Tranche-3 Broker Boundary

Tranche 3 ships:

- `fake_paper`
- Alpaca paper
- IBKR paper

It does not ship:

- live trading
- streaming order updates
- fee realism

## Storage Contract

Tranche-3 execution writes to the repo’s primary SQLite store.

DuckDB remains downstream reporting/query infrastructure and must not be treated as the tranche-1 execution writer.
