- status: active
- canonical_for: market_state_calculators_research_pack_1
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Pack 1 Research: Market-State Calculators

## Purpose

This note captures the current research direction for the Market-State
Calculator pack.

It is advisory research material. It does not override:

- [../40_task_briefs/active/task_market_state_calculators_pack_1.md](../40_task_briefs/active/task_market_state_calculators_pack_1.md)
- [../10_architecture/strategy_calculator_blueprint.md](../10_architecture/strategy_calculator_blueprint.md)
- implemented code and tests under `app/market_state/`

## Core Build Claim

The correct build is not 18 unrelated indicators.

The pack needs:

- one normalized bar contract
- one result contract
- one injected calendar/session boundary source
- pure calculators on top of those contracts
- explicit metadata and quality flags for every result

The market-state layer should tell the rest of the system what the market
state is. It should not decide what to trade.

## Proposed Contract Shape

Research-preferred contracts:

- `CalcContext`
  - `annualization`
  - `price_basis`
  - `session_basis`
  - `now`
- `CalcResult`
  - `name`
  - `value`
  - `meta`
  - `quality_flags`
- `CalendarAdapter`
  - `expected_bars(start, end, freq, session_basis, asset=None)`

Important implication:

The calendar adapter is a boundary object. Exchange/session law should not be
embedded inside individual calculators.

## Proposed Normalized Bar Shape

Required base columns:

- `asset`
- `ts`
- `open`
- `high`
- `low`
- `close`
- `volume`

Optional columns:

- `adj_close`
- `adj_factor`
- `trade_value`
- `shares_outstanding`

Research rule:

Stable sorting by `asset`, `ts`, and source order is required before
calculator execution. Equal timestamps still need deterministic behavior.

## Price-Basis Rules

- Raw price fields must never be overwritten by adjusted fields.
- Close-based adjusted calculators may use `adj_close`.
- Adjusted range calculators such as ATR require `adj_factor`.
- If only `adj_close` exists, adjusted high/low/open cannot be inferred without
  declaring the approximation or failing closed.

This is a direct correction to sloppy adjusted-price handling: adjusted ATR
without `adj_factor` is not valid.

## Calculator Families

### Returns

Required calculators:

- adjusted close
- simple return
- log return
- overnight gap return
- intraday return
- rolling mean return

Research-preferred implementation mechanics:

- fractional change via explicit ratio or `pct_change`
- log return via `log1p(simple_return)`
- per-asset grouping
- quality flag when return is `<= -1` before log transform

### Volatility And Path State

Required calculators:

- realized volatility
- EWMA volatility
- ATR
- drawdown

Research-preferred rules:

- realized volatility records window, `min_periods`, `ddof`, and
  annualization
- EWMA volatility should make decay, annualization, and min-period behavior
  explicit
- ATR keeps gap information through previous close
- drawdown uses cumulative running peak

Open convention:

EWMA still needs one repo-level convention decision: whether output is an
observed same-period volatility state or a next-period forecast state.

### Relationships

Required calculators:

- rolling covariance matrix
- rolling correlation matrix
- rolling beta

Research-preferred rules:

- compute relationships on aligned return series, not prices
- covariance/correlation may be matrix-shaped outputs
- beta should align the asset return series with a benchmark return series by
  timestamp

Do not force all relationship outputs into row-wise long format if the natural
result is a matrix.

### Liquidity

Required calculators:

- exact VWAP
- average daily volume
- average daily dollar volume
- share turnover

Research-preferred rules:

- exact VWAP requires `trade_value` or lower-level notional aggregation
- OHLCV-only VWAP is not exact and should fail or be explicitly flagged as
  approximate
- dollar ADV may fall back to `close * volume` only with a quality flag
- turnover requires point-in-time `shares_outstanding`

### Health

Required calculators:

- missing-bar rate
- stale-data age

Research-preferred rules:

- missing-bar rate depends on an injected calendar adapter
- stale-data age depends on an explicit `as_of` or context `now`
- expected bars should eventually be clipped to each asset's tradable life

## Authorized Implementation Direction

Current implementation reality after authorization:

- The repo now authorizes `pandas` for the calculator frame-adapter layer.
- The first implementation slice lives under `app/market_state/`.
- It keeps NumPy-array primitives as lower-level kernels.
- It adds a pandas DataFrame-facing adapter instead of creating a separate
  `app/calculators` namespace.
- Frame-level calculators return the existing market-state output envelope.
- The frame adapter is imported from `app.market_state.frames` only; it is not
  exported from top-level `app.market_state` during the isolated Pack 1 slice.

Boundary:

Do not rewrite downstream feature, label, backtest, or execution paths until
the frame adapter is reviewed. Authorization means the adapter can exist and be
tested; it does not make persistence or feature-store integration automatic.

## Test Requirements

Minimum test cases:

- raw versus adjusted price basis
- gap return across sessions
- intraday return
- log return with valid values and `r <= -1`
- realized-volatility window behavior
- ATR with an overnight gap
- drawdown at new highs and troughs
- covariance and correlation with aligned and missing timestamps
- beta with missing benchmark timestamps
- VWAP refusal when `trade_value` is absent
- ADV approximate-dollar flag when `trade_value` is absent
- turnover refusal without `shares_outstanding`
- missing-bar rate with a fake calendar
- stale-data age with fixed `as_of`

## Anti-Patterns

- Do not let calculators read files directly.
- Do not let calculators choose their own price basis.
- Do not bury session logic inside return code.
- Do not approximate VWAP from OHLCV and call it exact VWAP.
- Do not pretend row-wise and matrix-shaped outputs are the same shape.
- Do not build one giant mutable calculator class.
