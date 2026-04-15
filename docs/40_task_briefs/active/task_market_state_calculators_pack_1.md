- status: active
- canonical_for: market_state_calculators_pack_1
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Task Brief: Market-State Calculators Pack 1

## Objective

Build the first reusable market-state calculator layer for `rudedude`.

This pack is the calculation floorboard under feature generation, labels,
backtests, execution diagnostics, and monitoring. It does not decide what to
trade. It produces small, causal, reproducible, inspectable market-state
primitives with explicit metadata.

## Scope

This pack owns pure calculator primitives for:

- adjusted price
- simple return
- log return
- overnight gap return
- intraday return
- rolling mean return
- realized volatility
- EWMA volatility
- average true range
- rolling correlation
- rolling covariance
- beta
- VWAP
- average daily volume
- average daily dollar volume
- share turnover
- drawdown
- missing-bar rate
- stale-data age

## Non-Goals

This pack does not add:

- strategy selection logic
- feature-store artifact rewrites
- label-store rewrites
- database schema changes
- CLI commands
- persistence contracts for calculator outputs
- C++ or native optimization work

## Required Laws

- Calculators must be causal: trailing windows only, no centered windows.
- Price-basis-sensitive calculators must require explicit raw or adjusted
  series selection by the caller.
- Session-sensitive calculators must remain explicit about regular-session
  semantics; they must not infer exchange calendars inside generic math
  functions.
- Relationship calculators must operate on aligned return series, not prices.
- Liquidity calculators must keep share units and dollar units separate.
- Health calculators must use explicit expected-versus-observed counts or
  timezone-aware timestamps.
- Invalid prices, volumes, share counts, or timestamps must fail before
  producing polished nonsense.

## Implementation Shape

The initial code-bearing slice lives under `app/market_state/`:

- `prices.py`
- `returns.py`
- `volatility.py`
- `relationships.py`
- `liquidity.py`
- `health.py`
- `registry.py`
- `types.py`
- `frames.py`

The first slice exposes NumPy-based pure functions, an authorized pandas
DataFrame adapter layer, and a typed output envelope:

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

The registry records whether each calculator is `research_and_live`,
`research_only`, or `observability`.

The pandas adapter is a caller-facing frame contract. The NumPy functions
remain lower-level kernels and must not be deleted just because frame-level
adapters exist.

The pandas adapter remains namespaced under `app.market_state.frames`. It is
not exported from top-level `app.market_state` until a later downstream review
authorizes wider package-surface promotion.

## Acceptance Checks

- Unit tests cover every calculator family.
- Tests prove leading windows are not emitted before sufficient history exists.
- Tests prove price-basis selection is explicit.
- Tests prove missing-bar and stale-data health checks fail on invalid inputs.
- Tests prove the registry covers the full Pack 1 calculator list.
- Tests prove the pandas frame adapter preserves price-basis, session,
  relationship, liquidity, and health semantics.
- Tests prove row-wise frame adapters match NumPy kernels where shape permits.
- Tests prove downstream feature, label, prediction, simulation, backtest,
  market-data, training, and execution modules do not import the frame adapter
  in this slice.
- Contract documentation exists for required columns, optional unlock columns,
  output shapes, timestamp normalization, price-basis behavior, and quality
  flags:
  [market_state_frame_adapter.md](../../20_contracts/market_state_frame_adapter.md).
- `ewma_volatility_frame` exists and is tested.
- `compileall` passes for the new package and tests.

## Follow-Up Work

- Wire selected market-state primitives into feature-store materialization only
  after the primitive layer is reviewed.
- Add artifact-level persistence only when downstream consumers agree on the
  storage boundary.
- Add session-calendar wrappers for overnight, intraday, VWAP, missing-bar, and
  stale-age calculations without duplicating calendar truth.
- Start Pack 2 only after Pack 1 primitives stay stable under feature/backtest
  reuse.
