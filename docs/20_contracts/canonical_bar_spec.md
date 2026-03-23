- status: active
- canonical_for: canonical_bar_spec_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Contract: Canonical Bar Spec

## Purpose

The `canonical_bar_spec` is the deterministic definition object that governs how raw market-data rows are interpreted, normalized, validated, and converted into canonical OHLCV bars.

It defines the semantic rules for turning a `raw_market_data_batch` into a `canonical_bar_set` through an `import_run`.

This spec exists so canonicalization behavior is explicit, versioned, repeatable, and separable from:

- raw input contents
- execution attempts
- storage backend choices
- downstream feature, label, dataset, training, prediction, or simulation logic

## Non-Goals

The `canonical_bar_spec` does not:

- discover files or batches
- record an execution attempt
- store canonical bars
- store rejected rows
- define storage paths or table names
- define downstream feature, label, or simulation semantics
- depend on wall-clock runtime metadata

Execution state belongs to `import_run`.
Materialized normalized bars belong to `canonical_bar_set`.
Rejected source rows belong to `rejected_raw_row_log`.

## Object Name

`canonical_bar_spec`

## Identity Class

`canonical_bar_spec` is a deterministic definition object.

If two canonical specs have identical canonical semantic payloads, they must have the same `canonical_bar_spec_id`.

If any semantic normalization rule changes, a new `canonical_bar_spec_id` must be produced.

Operational metadata such as local paths, run timestamps, or ownership fields must not affect identity.

## Consumed By

A canonical bar spec is consumed by:

- `import_run`
- `canonical_bar_set`

A `canonical_bar_set` is derived from exactly:

- one `raw_market_data_batch`
- one `canonical_bar_spec`

An `import_run` executes that canonicalization attempt and may emit:

- one `canonical_bar_set`
- one `rejected_raw_row_log`

## Responsibilities

The canonical bar spec must define all semantic rules required to answer these questions deterministically:

1. which raw rows are eligible for canonicalization
2. how raw symbols become canonical symbols
3. how raw timeframes become canonical timeframes
4. how raw timestamps become canonical bar timestamps
5. what price basis the canonical bars represent
6. which numeric coercions and rounding rules apply
7. which malformed rows are rejected
8. how duplicates are identified and resolved
9. whether multiple source feeds may be merged and, if so, under what precedence policy

If any of those questions cannot be answered deterministically from the spec plus the raw batch, the import must fail.

## Required Definition Fields

At minimum, the spec must define:

- `canonical_bar_spec_id`
- `canonical_bar_spec_version`
- `source_family`
- `source_schema_version` or equivalent schema descriptor
- `symbol_namespace`
- `required_raw_fields`
- `optional_raw_fields`
- `field_mapping_rules`
- `timeframe_mapping_rules`
- `source_ts_timezone`
- `source_ts_convention`
- `canonical_ts_timezone`
- `canonical_ts_convention`
- `bar_finalization_policy`
- `canonical_price_basis`
- `numeric_parse_policy`
- `rounding_policy`
- `invalid_row_policy`
- `duplicate_policy`
- `source_precedence_policy` or `none`

Additional fields are allowed only if they change normalization semantics or are required to validate compatibility.

## Source Schema Contract

The spec must declare how raw input fields map into canonical bar semantics.

This includes:

- which raw field supplies symbol
- which raw field supplies timeframe, if timeframe is source-dependent
- which raw field supplies timestamp
- which raw fields supply `open`, `high`, `low`, `close`, `volume`
- which optional fields may be preserved as approved canonical metadata
- which raw fields are ignored

The spec must not rely on implicit source conventions that are not written down.

If multiple source schema variants are accepted under one spec, the discrimination rule must be explicit and deterministic.

## Symbol Normalization Contract

The spec must define how raw symbols map into canonical `symbol` values under one declared `symbol_namespace`.

This includes, where applicable:

- case normalization
- exchange or venue suffix handling
- vendor-specific symbol alias mapping
- invalid or unresolved symbol behavior

Symbol normalization must be deterministic.

If a raw symbol cannot be resolved under the spec, the row must be rejected or the run must fail according to the declared invalid-row policy.

## Timeframe Contract

The spec must define how raw timeframe representations become canonical timeframe values.

This includes:

- accepted raw timeframe tokens or encodings
- canonical timeframe vocabulary
- how a missing raw timeframe is interpreted, if allowed
- whether one spec supports one timeframe only or a mapping of many

Timeframe normalization must be deterministic.

If a raw timeframe cannot be resolved, the row must be rejected or the run must fail according to policy.

## Timestamp Contract

The spec must define all timestamp semantics needed to derive canonical `ts`.

This includes:

- source timezone
- canonical timezone
- whether the raw timestamp denotes bar start, bar end, or another source-specific convention
- the deterministic conversion rule from source timestamp to canonical bar timestamp
- whether raw timestamps may require parsing from string, integer epoch, or another encoded form

V1 canonical expectations are:

- canonical timestamps are stored in `UTC`
- canonical `ts` denotes the bar end timestamp
- canonical bars are finalized bars only

If the source timestamp semantics are ambiguous, the import must fail.

## Bar Finalization Contract

The spec must define whether the source rows represent finalized bars.

V1 requires that emitted canonical bars correspond to finalized bars only.

If the raw source may contain partial, provisional, or still-open bars, the spec must declare exactly how those are identified and handled.

If the spec cannot distinguish finalized from non-finalized rows deterministically, the run must fail or reject those rows according to policy.

## Price Basis And Field Semantics

The spec must declare one canonical price basis for the emitted `canonical_bar_set`.

Examples may include:

- `raw`
- `split_adjusted`
- another explicitly defined basis

The spec must also define any required semantic interpretation of raw price and volume fields, including:

- allowed numeric encodings
- decimal coercion rules
- rounding policy
- whether optional fields such as `vwap`, `trade_count`, or `open_interest` are preserved

One canonical bar set must not mix price bases.

## Numeric Parsing And Rounding Contract

Numeric parsing must be deterministic.

The spec must define:

- accepted numeric encodings
- how empty strings, sentinel values, or malformed numerics are handled
- whether rounding is applied during normalization
- the rounding mode used, if applicable

The spec must not rely on implicit library defaults when those defaults could vary across environments.

## Invalid Row Policy

The spec must define which raw conditions make a row invalid and what happens next.

At minimum, the policy must cover:

- missing required fields
- unparseable timestamps
- unresolved symbols
- unresolved timeframes
- unparseable numeric values
- invalid price relationships
- invalid volume values
- prohibited non-finalized rows

The policy must distinguish:

- row rejection with audit logging
- run failure

Malformed rows must never become canonical bars.

## Duplicate Policy

The spec must define how duplicate observation keys are handled after normalization.

A duplicate exists when multiple raw rows normalize to the same canonical observation key:

`(symbol, timeframe, ts)`

The duplicate policy must define deterministic behavior for at least:

- identical duplicates
- conflicting duplicates

Supported patterns may include:

- collapse identical duplicates and count extras
- fail on conflicting duplicates
- choose a winner using an explicit deterministic precedence rule

Silent last-write-wins behavior is not allowed.

## Source Precedence Policy

If one spec allows canonicalization from multiple source feeds or file origins within one raw batch, the precedence rule must be explicit.

That rule must define:

- the allowed source identifiers
- the deterministic rank order among them
- how ties are resolved
- whether precedence applies only to conflicting duplicates or more broadly

If multi-source merging is not allowed, the spec must say so explicitly.

## Compatibility Contract

A `raw_market_data_batch` is compatible with a `canonical_bar_spec` only if all of the following are true:

- the batch belongs to the declared source family or accepted source families
- the batch schema is compatible with the declared field mapping rules
- required raw fields are present
- timestamp encoding is interpretable under the declared timestamp contract
- the batch does not violate any hard failure condition of the spec

Compatibility must be decidable before canonical bars are committed.

## Determinism Rules

The spec must be sufficient to guarantee that the same raw batch and same canonical bar spec produce the same normalization outcome, subject to the same code version and deterministic implementation.

In particular:

- file enumeration order must not matter unless it is itself part of an explicit declared precedence rule
- local paths must not matter
- runtime timestamps must not matter
- storage backend must not matter
- parallel execution must not change results

## Definition Manifest Expectations

The canonical manifest for `canonical_bar_spec` must include the semantic fields required to reconstruct normalization meaning.

It must exclude non-semantic runtime noise, including:

- run start and end timestamps
- local absolute paths
- temporary filenames
- owner/status metadata
- storage-specific locations

If those operational fields are needed for audit, they belong to execution records, not to the spec identity payload.

## Invariants

- one `canonical_bar_spec` defines one coherent normalization policy
- symbol normalization is deterministic
- timeframe normalization is deterministic
- timestamp normalization is deterministic
- canonical `ts` semantics are uniform within artifacts built from the spec
- invalid rows do not become canonical bars
- duplicate handling is deterministic
- source precedence behavior, if any, is deterministic
- identical semantic spec payloads reproduce the same `canonical_bar_spec_id`

## Failure Conditions

Canonicalization must fail, not silently coerce, when:

- required semantic fields of the spec are missing
- source timestamp semantics are ambiguous
- duplicate policy is incomplete or contradictory
- source precedence is required but not defined
- the source schema cannot be mapped deterministically
- the spec would require future inference or hidden defaults to normalize rows
- the spec identity payload cannot be serialized deterministically

## Retrieval And Usage Expectations

The system must support retrieving a canonical bar spec by `canonical_bar_spec_id` and using it to answer, without reading execution code:

- how raw rows were interpreted
- why a row would be rejected
- how duplicates were resolved
- what canonical timezone and timestamp convention were applied
- what price basis the resulting canonical bars represent

## Test Targets

At minimum, tests should assert:

- deterministic spec ID generation
- field mapping correctness on representative raw fixtures
- symbol normalization correctness
- timeframe normalization correctness
- timestamp conversion correctness
- finalized-bar filtering behavior
- invalid-row classification behavior
- identical-duplicate handling
- conflicting-duplicate handling
- source precedence behavior when configured
- invariance to file ordering when ordering is not semantically relevant

## Open Dependencies

This contract should remain aligned with:

- `docs/20_contracts/raw_market_data_batch.md`
- `docs/20_contracts/import_run.md`
- `docs/20_contracts/rejected_raw_row_log.md`
- `docs/20_contracts/canonical_bars.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
