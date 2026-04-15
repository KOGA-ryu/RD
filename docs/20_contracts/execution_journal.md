- status: active
- canonical_for: execution_journal_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Contract: Execution Journal

## Purpose

The execution journal is the durable row-level truth surface for planning, submission, reconciliation, and fill outcomes within one `execution_run`.

It exists so execution is auditable and idempotent rather than “best effort” logging.

## Journal Tables

The canonical tranche-3 execution journal tables are:

- `execution_accounts`
- `execution_account_snapshots`
- `execution_instrument_mappings`
- `execution_runs`
- `target_portfolio_rows`
- `order_intents`
- `execution_results`
- `execution_events`
- `execution_fills`

`execution_run` is the top-level typed object. The remaining journal rows are durable payload truth underneath that run.

## `execution_accounts`

`execution_accounts` is the persistent fake-paper account registry.

It must store:

- `account_alias`
- `broker`
- `execution_environment`
- `base_currency`
- `initial_cash_usd`
- `created_at`

`initial_cash_usd` is a creation invariant.

If an existing account is referenced again, a supplied `initial_cash` must exactly match the stored creation value or the command must fail.

## `execution_account_snapshots`

`execution_account_snapshots` is the broker-observed account truth surface for broker-backed planning and submit preflight.

It must store at least:

- `execution_account_snapshot_id`
- `execution_run_id`
- `account_alias`
- `broker`
- `snapshot_phase`
- `broker_account_id`
- `observed_ts`
- `cash_usd`
- `buying_power_usd`
- `open_order_count`
- `positions_json`
- `open_orders_json`
- `account_raw_json`
- `content_hash`

Broker-backed execution must distinguish:

- `plan_preflight`
- `submit_preflight`

## `execution_instrument_mappings`

`execution_instrument_mappings` is the persistent broker instrument-resolution cache.

It must store at least:

- `broker`
- `symbol`
- `asset_class`
- `broker_symbol`
- `conid`
- `mapping_status`
- `resolved_at`
- `instrument_raw_json`

In tranche 3, IBKR submit must resolve a unique `conid` from this cache or from a fresh broker lookup before any order leaves the repo.

## `target_portfolio_rows`

`target_portfolio_rows` captures the deterministic target basket before order emission.

It must store at least:

- `execution_run_id`
- `symbol`
- `timeframe`
- `selection_rank`
- `target_weight`
- `planning_reference_price`
- `target_qty`
- `current_qty`
- `delta_qty`

For tranche-1 buys, `selection_rank` is required and must be persisted before order emission.

## `order_intents`

`order_intents` is the first durable execution boundary.

It must store at least:

- `order_intent_id`
- `execution_run_id`
- `prediction_artifact_id`
- `simulation_run_id` when present
- `strategy_family`
- `strategy_variant`
- `account_alias`
- `broker`
- `symbol`
- `timeframe`
- `selection_rank`
- `side`
- `qty`
- `order_type`
- `time_in_force`
- `client_order_id`
- `idempotency_key`
- `decision_ts`
- `action_ts`
- `submit_not_before_ts`
- `submit_deadline_ts`
- `intent_status`
- `intent_block_reason`
- `broker_payload_json`

Planning-state truth only:

- `queued`
- `validated`
- `blocked`

Blocked intents must remain visible in the journal, but they must not produce `execution_result` rows.

## `execution_results`

`execution_results` is the broker-facing runtime outcome table.

It must store at least:

- `execution_result_id`
- `execution_run_id`
- `order_intent_id`
- `broker`
- `account_id`
- `broker_order_id`
- `client_order_id`
- `submitted_ts`
- `accepted_ts`
- `last_update_ts`
- `terminal_ts`
- `execution_status`
- `rejection_origin`
- `rejection_code`
- `rejection_message`
- `requested_qty`
- `filled_qty`
- `filled_avg_price`
- `filled_notional_usd`
- `broker_raw_json`
- `reconciliation_status`
- `result_hash`

Runtime-state truth only:

- `submitted`
- `partial_fill`
- `filled`
- `cancelled`
- `failed`

`blocked` is not an execution-result state.

`execution_results` is a projected summary surface. It must not become the primary source of fill truth.

## `execution_events`

`execution_events` is append-only state-transition truth.

It must store:

- `execution_event_id`
- `execution_result_id`
- `execution_run_id`
- `order_intent_id`
- `event_ts`
- `event_type`
- `from_status`
- `to_status`
- `event_dedupe_key`
- `event_payload_json`

Every submit, fill, cancel, and failure transition must produce an event row.

## `execution_fills`

`execution_fills` is append-only fill truth.

It must store:

- `execution_fill_id`
- `execution_result_id`
- `execution_run_id`
- `order_intent_id`
- `account_alias`
- `symbol`
- `side`
- `fill_ts`
- `broker_fill_id`
- `fill_dedupe_key`
- `fill_price`
- `fill_quantity`
- `fill_notional_usd`

In tranche 3:

- `fake_paper` still emits at most one fill row per order
- Alpaca paper may append multiple fill rows per order as cumulative broker observations advance
- IBKR paper may append multiple fill rows per order as broker executions accumulate
- failed or cancelled legs emit no fill rows

## Idempotency And Uniqueness

The journal must enforce idempotency both in code and in storage.

Required uniqueness surfaces:

- one order intent per `(execution_run_id, symbol)`
- one client-order identity per `(account_alias, broker, client_order_id)`

`client_order_id` is derived from `idempotency_key`. It must not be authored independently.

`broker_order_id` is broker-authored identity and must be persisted separately on first acknowledgement.

## Reconciliation Law

Reconciliation must:

1. load all non-terminal submitted or partially filled results
2. process sells first
3. process buys second in deterministic order:
   - `selection_rank ASC`
   - `symbol ASC`
4. on `fake_paper`, fill only at raw open on `action_ts`
5. on Alpaca paper, project status and cumulative fills from broker observations
6. on IBKR paper, project status and fills from broker observations
7. fail closed when the open is missing or invalid
8. fail closed when a buy cannot be funded

No fallback pricing is allowed.

No negative cash is allowed.

## Determinism And Audit

Journal writes must be:

- transactional
- append-heavy for events and fills
- deterministic in ordering
- exportable for audit

The execution journal is canonical operational truth. It is not optional debug logging.
