- status: active
- canonical_for: market_data_retrieval_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Retrieval Contract

This document locks the current read layer for the repo's ML-first market data and artifact platform.

It exists so read access does not drift into scattered module-local SQL while the platform grows from market data into feature, label, dataset, prediction, and simulation artifacts.

## Source Of Truth

- SQLite remains the durable and authoritative source of truth
- retrieval functions read from SQLite
- retrieval functions do not cache, mirror, or persist alternate state

## Current Retrieval Scope

The current retrieval layer covers:

- `price_bars`
- `import_runs`
- `rejected_rows`

Not yet covered:

- downstream feature, label, dataset, prediction, simulation, or lineage tables as first-class retrieval contracts

## Read Layer Home

The canonical market-data read layer lives in:

```text
app/market_data/retrieval/
```

Transitional compatibility shims may remain in:

```text
app/retrieval/
```

Those shims are not the ownership boundary. Market-data retrieval semantics belong to `app/market_data/`, consistent with the architecture docs.

Downstream modules should use the canonical market-data retrieval layer instead of issuing their own SQL for covered entities.

## Current Public Retrieval Functions

### Price Bars

```python
get_price_bars(
    db_path: str,
    ticker: str | None,
    timeframe: str,
    start_ts: str | None,
    end_ts: str | None,
    limit: int | None = None,
) -> list[PriceBar]
```

```python
get_price_bar(
    db_path: str,
    ticker: str,
    timeframe: str,
    ts: str,
) -> PriceBar | None
```

Contract:
- range results are always ordered by `ts ASC`
- exact-key lookup returns one `PriceBar` or `None`
- missing key does not raise

### Import Runs

```python
get_import_run(
    db_path: str,
    import_batch_id: str,
) -> ImportRun | None
```

```python
list_import_runs(
    db_path: str,
    status: str | None = None,
    limit: int | None = None,
) -> list[ImportRun]
```

Contract:
- exact-key lookup returns one `ImportRun` or `None`
- list results are ordered by:
  - `started_at DESC`
  - then `import_batch_id DESC`
- optional `status` filtering is supported

### Rejected Rows

```python
list_rejected_rows_for_run(
    db_path: str,
    import_batch_id: str,
    limit: int | None = None,
) -> list[RejectedRow]
```

Contract:
- returns rejected rows for one `import_batch_id`
- results are ordered by:
  - `created_at ASC`
  - then `id ASC`
- empty result is valid for clean runs

## Return Types

Retrieval returns typed models only:

- `PriceBar`
- `ImportRun`
- `RejectedRow`

Retrieval does not return:

- `sqlite3.Row`
- untyped dicts
- mixed read/write helper shapes

## Validation Rules

Retrieval performs only minimal input validation in the current scope:

- required non-empty strings
- no empty timeframe

Retrieval does not currently own:

- business-rule validation
- timestamp-format parsing beyond basic presence checks

## Hash Table Policy

Hash tables are allowed only as local helper structures:

- exact-key lookup over already-fetched rows
- join alignment inside one call context

Hash tables are not:

- a replacement for SQL range retrieval
- a cache layer
- a second source of truth

## Core Invariants

- SQLite is the single source of truth
- ordering comes from SQL, not dict iteration
- missing exact-key reads return `None`
- unreadable or missing databases still fail loudly

## Current Migration Status

Current implemented retrieval contracts in this repo:

- `price_bars`
- `import_runs`
- `rejected_rows`

This is the current locked retrieval surface. Future ML artifact retrieval should be added as explicit contracts, not ad hoc SQL.
