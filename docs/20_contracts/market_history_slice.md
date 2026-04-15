- status: active
- canonical_for: market_history_slice_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-05
- owner: shared

# Contract: Market History Slice

## Purpose

`market_history_slice` is a deterministic market-data artifact used for local ML data preparation on one machine.

It exists to assemble multiple compatible cleaned `canonical_bar_set` parents into one trainable market-data parent without changing the canonical-bar-set contract.

## Core Rules

1. `market_history_slice` is a first-class deterministic artifact with typed ID `market_history_slice_id`.
2. It may only assemble `canonical_bar_set` parents.
3. All parent canonical-bar sets must agree on:
   - `canonical_bar_spec_id`
   - `symbol_namespace`
   - `timeframe_list`
   - `ts_timezone`
   - `ts_convention`
   - `price_basis`
4. Rows are combined by union over observation key `(ticker, timeframe, ts)`.
5. Identical duplicate rows across parents are allowed and counted.
6. Conflicting duplicate observation keys must fail materialization.
7. The artifact must never synthesize missing bars or fill gaps.

## Required Manifest Fields

- `market_history_slice_id`
- `canonical_bar_spec_id`
- `canonical_bar_spec_version`
- `canonical_bar_set_ids`
- `canonical_parent_count`
- `symbol_namespace`
- `timeframe`
- `timeframe_list`
- `ts_timezone`
- `ts_convention`
- `price_basis`
- `source_observation_count`
- `emitted_row_count`
- `duplicate_identical_count`
- `duplicate_conflict_count`
- `unique_trading_date_count`
- `content_hash`

## Direct Semantic Parents

`market_history_slice` has:

- one direct parent edge to `canonical_bar_spec_id`
- one direct parent edge for each contributing canonical-bar set

The contributing canonical-bar-set edges may be role-enumerated in lineage storage, but they must remain machine-checkable and complete.

## Deterministic Identity

`market_history_slice_id` must be derived from a canonical manifest that includes:

- artifact type
- `canonical_bar_spec_id`
- sorted `canonical_bar_set_ids`
- compatibility-defining market-data fields
- duplicate counters
- emitted semantic row payloads

Runtime-only fields such as local paths, wall-clock build times, and materialization references must not affect the ID.

## Downstream Use

Downstream ML stages may consume either:

- `canonical_bar_set`, or
- `market_history_slice`

When a downstream artifact is built from `market_history_slice`, it must retain the generic market-data parent ID and may leave `canonical_bar_set_id` empty.
