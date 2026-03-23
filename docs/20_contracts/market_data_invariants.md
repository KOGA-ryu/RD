- status: active
- canonical_for: market_data_invariants
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Market Data Invariants

## Purpose

This file defines explicit, testable invariants for the market-data ingress lane:

- raw market-data ingestion
- canonical bar normalization
- row rejection
- duplicate handling
- canonical bar persistence and retrieval
- import-run truthfulness

It is narrower than the full contract docs. Its job is to lock behavior that tests should assert directly across:

- `raw_market_data_batch`
- `canonical_bar_spec`
- `import_run`
- `rejected_raw_row_log`
- `canonical_bar_set`

## Terminology Bridge

The project is moving toward artifact-first naming, but current physical storage may still use legacy table names.

Use this mapping when reading tests or implementation code:

- `price_bars` = persisted canonical bar rows
- `import_runs` = import run records
- `rejected_rows` = rejected raw row log
- legacy `ticker` field = canonical `symbol`
- canonical bar observation key = `(symbol, timeframe, ts)`
- current physical uniqueness may still be expressed as `(ticker, timeframe, ts)`

The invariants below are written so they remain valid across that terminology bridge.

## Artifact And Execution Boundary Invariants

- `canonical_bar_set` is the deterministic normalized market-data artifact
- `import_run` is the execution record for one attempt to materialize canonical bars from one raw input batch under one canonicalization spec
- `rejected_raw_row_log` is an audit artifact emitted by one `import_run`; it is not part of canonical bar storage
- run status, counters, and failure metadata belong to `import_run`, not to `canonical_bar_set`
- runtime audit fields such as `import_run_id`, `started_at`, and `completed_at` must not change canonical row content for an otherwise equivalent successful build
- a failed `import_run` must not expose a partially committed `canonical_bar_set` as if it were a successfully completed canonical artifact

## Direct Parent And Identity Invariants

- a committed `canonical_bar_set` is defined by one raw market-data batch plus one canonical bar spec
- an `import_run` executes against exactly one raw market-data batch and one canonical bar spec
- a `rejected_raw_row_log`, when emitted, points to exactly one `import_run`
- direct parent links are explicit and typed; they are not inferred from filenames or paths
- canonical artifact identity and content hashes exclude non-semantic runtime audit fields

## Import-Run Count Invariants

These invariants describe the current runner counters and must remain true while those counters exist.

- for completed runs, `rows_parsed == rows_valid + rows_invalid`
- for completed runs, `rows_valid == rows_inserted + rows_duplicates_skipped`
- all run counts are integers greater than or equal to zero
- `files_discovered >= 0`
- failed runs may persist partial counts before all parsed rows are classified
- when failed runs persist partial counts, those counts must reflect only work completed up to the last commit boundary
- count fields must never silently include guessed or inferred rows that were not actually parsed

## Run Lifecycle And Status Invariants

- each pipeline execution that reaches run creation produces exactly one run record for its input batch
- a completed run has `status = "completed"`
- a failed run has `status = "failed"`
- `running` is a non-terminal state only
- terminal runs have non-empty `started_at` and `completed_at`
- terminal status must be truthful to actual execution outcome
- a failed run may preserve partial progress metadata, but must not claim completion
- equivalent reruns are not required to reuse the same `import_run_id` or runtime timestamps
- if an import run records an emitted `canonical_bar_set_id`, that artifact must refer to a completed canonical artifact produced by that run
- failed runs must not claim successful canonical artifact emission unless the contract explicitly supports it; v2 does not

## Observation Key And Timestamp Invariants

- canonical bar row identity is `(symbol, timeframe, ts)`
- within one persisted canonical bar artifact, at most one row may exist for a given observation key
- in the current physical schema, this corresponds to uniqueness on `(ticker, timeframe, ts)`
- `ts` is the canonical bar end timestamp
- stored timestamps in the current persistence contract are ISO-8601 UTC strings
- all emitted bars are treated as point-in-time known at `ts`
- V1 and v2 cover finalized bars only; partial or still-open bars must not be emitted
- missing bars are represented by absence, not by synthetic filler rows

## Parsed Row Fate Invariants

Each parsed source row must have one consistent fate.

A parsed row may become exactly one of:
- a persisted canonical bar row
- a rejected raw row
- a duplicate extra row that is skipped from canonical storage

Additional invariants:

- row-level normalization or validation failures become rejected rows rather than failed runs
- system-level failures still fail the run
- invalid rows are not inserted into canonical bar storage
- duplicates are not invalid rows
- duplicate rows are skipped during canonical load
- duplicate rows are not persisted to the rejected raw row log merely because they are duplicates

## Duplicate And Conflict Invariants

- identical duplicates may collapse to one canonical row
- when identical duplicates collapse, only one row contributes to canonical storage and the extras contribute to duplicate counts
- conflicting duplicates must never silently overwrite an existing canonical row
- conflicting duplicates require one of:
  - an explicit deterministic precedence rule, or
  - run/build failure
- if deterministic precedence exists, the winning row selection must be repeatable
- duplicate handling must not change the uniqueness invariant of canonical storage

## Value, Normalization, And Rejection Invariants

- symbol normalization is deterministic under the declared spec
- timeframe normalization is deterministic under the declared spec
- timestamp normalization is deterministic under the declared spec
- numeric parsing is deterministic under the declared spec
- stored price fields are finite when emitted
- emitted rows satisfy:
  - `high >= max(open, close, low)`
  - `low <= min(open, close, high)`
  - `volume >= 0`
- malformed or unparseable raw values do not become canonical rows
- if price basis is tracked for the artifact, it is uniform across the emitted canonical set
- rejection behavior is deterministic for the same malformed inputs and the same canonicalization spec

## Canonical Visibility And Commit-Boundary Invariants

- canonical rows become visible only as part of a committed canonical artifact
- partially staged rows must not appear as a completed `canonical_bar_set`
- failed-run persisted state may include truthful run metadata and audit artifacts, but must not masquerade as a successful canonical artifact
- exact-key and ordered-range retrieval must read committed canonical rows only

## Ordering And Retrieval Invariants

- within each `(symbol, timeframe)` partition, persisted canonical rows are ordered by `ts`
- ordered range retrieval by symbol/timeframe/timestamp must return rows in deterministic timestamp order
- exact-key retrieval by observation key must not return more than one row
- canonical rows, run metadata, and rejected-row logs are independently retrievable
- downstream stages must be able to read contiguous market-data ranges without recomputing normalization logic

## Persistence Invariants

These invariants describe the current persistence layer while the existing tables remain in use.

- `price_bars` uniqueness is `(ticker, timeframe, ts)`
- `import_runs.import_batch_id` is one row per run
- `rejected_rows` stores original raw row payloads and issue lists as JSON text
- when the current runner commits incrementally, failed-run persisted state may reflect only files or batches committed before the failure point
- persisted state must never imply work was committed when it was not

## Determinism Invariants

- given the same raw inputs, normalization spec, duplicate policy, and code version, the emitted canonical rows must be reproducible
- duplicate resolution outcomes must be reproducible
- partition or file boundaries must not change canonical row values
- rejection behavior must be reproducible for the same malformed inputs
- equivalent successful reruns may use different `import_run_id` values and runtime timestamps without changing canonical row content
- deterministic artifact identity must not change solely because runtime audit metadata changed

## Direct Test Targets

At minimum, tests should directly assert:

- completed-run count equations
- terminal status correctness
- uniqueness of canonical rows
- invalid-row exclusion from canonical storage
- duplicate skip behavior
- rejection-log persistence
- timestamp UTC normalization behavior
- deterministic ordered range retrieval
- failure on conflicting duplicates when no precedence rule exists
- no partially committed canonical artifact is exposed on failed runs
- canonical row content does not change solely because runtime audit fields differ across equivalent reruns
