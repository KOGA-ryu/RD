- status: active
- canonical_for: market_state_frame_adapter_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Market-State Frame Adapter Contract

## Purpose

This contract defines the pandas DataFrame adapter for Pack 1 market-state
calculators.

The adapter is caller-facing ergonomics over the lower-level NumPy kernels in
`app.market_state`. It is not a persistence contract, not a feature-store
contract, and not an authorization for downstream feature, label, backtest, or
execution paths to depend on the frame adapter without a later review slice.

Import boundary:

- authorized import: `app.market_state.frames`
- unauthorized top-level export: `app.market_state.<name>_frame`
- unauthorized downstream spread in this slice: feature-store, label-store,
  prediction, backtest, simulation, market-data, training, and execution
  modules

## Required Input Columns

Every frame calculator accepts a normalized bar-like `pandas.DataFrame`.

Required columns:

| column | meaning |
| --- | --- |
| `asset` | Stable asset identifier used for per-asset grouping. |
| `ts` | Bar timestamp. Values are parsed as timezone-aware UTC timestamps. |
| `open` | Raw bar open. |
| `high` | Raw bar high. |
| `low` | Raw bar low. |
| `close` | Raw bar close. |
| `volume` | Bar volume. |

Normalization rules:

- `ts` is parsed with `utc=True`.
- Numeric fields are coerced to numeric values.
- Rows are sorted by `asset`, `ts`, and source order using a stable sort.
- Duplicate timestamps within an asset are allowed but retain source order.
- Calculators do not read files and do not infer calendar truth internally.

## Optional Unlock Columns

| column | unlocks |
| --- | --- |
| `adj_close` | Adjusted close selection for close-based adjusted calculators. |
| `adj_factor` | Adjusted open/high/low/close calculation for range and gap calculators. |
| `trade_value` | Exact row-level VWAP and exact dollar ADV base. |
| `shares_outstanding` | Share turnover. |

Adjusted price law:

- Raw prices are never overwritten.
- Close-based adjusted calculators may use `adj_close`.
- Adjusted open/high/low calculations require `adj_factor`.
- ATR, overnight gap, and intraday adjusted variants must fail if they require
  adjusted fields that cannot be derived.

## Context

Frame calculators that need shared settings accept `MarketStateFrameContext`.

Fields:

| field | allowed values |
| --- | --- |
| `annualization` | Positive integer. Default: `252`. |
| `price_basis` | `raw` or `adjusted`. |
| `session_basis` | `regular` or `all`. |
| `now` | Optional timestamp used by freshness calculators. |

Window rules:

- Windows are positive integers.
- `min_periods` is positive when provided.
- `min_periods` cannot exceed `window`.
- Trailing windows only. Centered windows are not part of this contract.

## Daily Calendar Adapter

The market-state frame layer may use
`app.market_state.calendar.DailyRegularSessionCalendarAdapter` for v1
daily expected-bar calculations.

The adapter delegates trading-day truth to `app.market_data.market_calendar`.
It is intentionally narrow:

- supported frequency: `1D`
- supported session basis: `regular`
- returned timestamps: UTC-midnight daily trading-day keys
- unsupported intraday frequencies or `session_basis = all` must fail

Daily expected timestamps such as `2026-01-05T00:00:00Z` are trading-day keys.
They are not market open instants, market close instants, auction timestamps, or
early-close boundary timestamps. Early-close logic may affect whether a date is
a modeled trading day or associated session metadata; it must not mutate the
canonical daily timestamp key.

`missing_bar_rate_frame` evaluates each asset over that asset's observed
timestamp range. It must not count pre-listing or post-observation dates from
another asset's wider range as missing bars. Full point-in-time listing and
delisting lifecycle metadata remains future work.

## Output Envelope

Every adapter returns `MarketStateOutput`.

Required envelope fields:

- `calculator_name`
- `inputs`
- `parameters`
- `output_value`
- `output_timestamp`
- `window`
- `price_basis`
- `session_basis`
- `annualization_basis`
- `quality_flags`

The `output_value` shape depends on calculator family. Shape is contract, not
implementation accident.

## Row-Wise Output Example

Used by return, volatility, range, drawdown, ADV, turnover, and row-level VWAP
calculators.

| asset | ts | simple_return |
| --- | --- | --- |
| `AAPL` | `2026-01-02T00:00:00Z` | `NaN` |
| `AAPL` | `2026-01-05T00:00:00Z` | `0.0123` |

Row-wise outputs preserve one row per normalized input row with `asset`, `ts`,
and the calculator value column.

## Long-Form Beta Output Example

Used by rolling beta because each asset aligns against an external benchmark
return series.

| asset | ts | rolling_beta |
| --- | --- | --- |
| `AAPL` | `2026-03-31T00:00:00Z` | `1.08` |
| `MSFT` | `2026-03-31T00:00:00Z` | `0.94` |

The benchmark is caller-supplied and timestamp-indexed. Missing benchmark
timestamps are not filled by the adapter.

## Rolling Matrix Output Example

Used by rolling covariance and rolling correlation.

The output is a pandas object with a MultiIndex shaped like:

| index level | meaning |
| --- | --- |
| level 0 | `ts` |
| level 1 | row asset |

Columns are asset identifiers.

Example conceptual shape:

| ts | row asset | AAPL | MSFT |
| --- | --- | ---: | ---: |
| `2026-03-31T00:00:00Z` | `AAPL` | `0.0004` | `0.0002` |
| `2026-03-31T00:00:00Z` | `MSFT` | `0.0002` | `0.0003` |

Do not coerce matrix outputs into row-wise outputs just to make every
calculator look uniform.

## Health Summary Output Example

Used by missing-bar and stale-data calculators.

Missing-bar rate:

| asset | expected_bars | observed_bars | missing_bars | missing_bar_rate |
| --- | ---: | ---: | ---: | ---: |
| `AAPL` | `252` | `251` | `1` | `0.003968` |

Stale-data age:

| asset | last_seen_ts | as_of | stale_seconds |
| --- | --- | --- | ---: |
| `AAPL` | `2026-04-14T00:00:00Z` | `2026-04-15T00:00:00Z` | `86400` |

Health calculators are observability outputs. They do not decide strategy
eligibility by themselves.

## Quality Flags

Known quality flags:

- `return_leq_minus_one`: log return could not be computed for at least one
  simple return.
- `approx_dollar_volume_from_close_times_volume`: dollar ADV used
  `close * volume` because exact `trade_value` was absent.

Adding new flags is allowed when the flag describes observable data or
calculation quality. Flags must not silently change output meaning.

## Downstream Status

Approved status:

- isolated Pack 1 infrastructure
- direct tests
- research/UI inspection use with explicit imports from `app.market_state.frames`
- narrow feature-store use of top-level `app.market_state` NumPy kernels when
  exact feature semantics are parity-tested and documented in
  [review_market_state_downstream_api.md](../60_reviews/active/review_market_state_downstream_api.md)

Not approved yet:

- feature-store materialization dependency on `app.market_state.frames`
- label-store dependency
- simulation or backtest dependency
- execution dependency
- top-level `app.market_state` frame exports
- durable artifact contract for frame output
