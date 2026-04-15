- status: active
- canonical_for: review_market_state_downstream_api
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Review: Market-State Downstream API

## Decision Block

- Accepted for isolated downstream kernel use: yes
- Approved for feature-store frame adapter imports: no
- Approved for backtest, simulation, prediction, training, label-store, market-data, or execution imports: no
- Approved for durable market-state output artifacts: no
- Follow-up slice required before broader downstream adoption: yes

This review authorizes a narrow API boundary after Pack 1 closure:
feature-store materialization may import top-level `app.market_state` NumPy
kernels when the feature semantics are identical and covered by parity tests.
It does not authorize `app.market_state.frames` downstream imports.

## Review Metadata

- review_id: `review_market_state_downstream_api`
- status: accepted for narrow feature-store kernel use
- owner: shared
- current_control_state: [../../10_architecture/current_control_state.md](../../10_architecture/current_control_state.md)
- related_tasklist: [../../10_architecture/build_tasklist.md](../../10_architecture/build_tasklist.md)
- related_pack_review: [review_market_state_calculators_pack_1.md](review_market_state_calculators_pack_1.md)
- related_contract: [../../20_contracts/market_state_frame_adapter.md](../../20_contracts/market_state_frame_adapter.md)
- reviewed_on: 2026-04-15
- reviewer: Dex
- change_window: Pack 1 downstream API review

## Scope

This review covers whether existing downstream feature materialization should
depend on Pack 1 primitives.

Allowed in this slice:

- `app.feature_store` importing top-level `app.market_state` NumPy kernels
- parity-tested replacement where the existing feature has exact semantic
  equivalence with a Pack 1 kernel

Not allowed in this slice:

- downstream imports from `app.market_state.frames`
- top-level exports of frame adapter functions
- backtest, simulation, prediction, training, label-store, market-data, or
  execution imports of Pack 1 primitives
- rewriting feature-store outputs to match Pack 1 names or output envelopes
- durable artifact storage of `MarketStateOutput`

## Feature-Store Decision

Existing feature-store materialization computes:

| feature | current meaning | Pack 1 equivalence | decision |
| --- | --- | --- | --- |
| `return_1` | one-step close-to-close simple return | exact match to `simple_returns` | use kernel |
| `return_5` | five-bar close-to-close simple return | no current exact Pack 1 kernel | keep local |
| `rolling_mean_5` | five-bar rolling mean of close price | not rolling mean return | keep local |
| `rolling_std_5` | five-bar population standard deviation of close price | not realized return volatility | keep local |

Only `return_1` is authorized to use a Pack 1 primitive in this slice.

## Boundary Law

The dependency direction is:

`feature_store -> app.market_state` top-level NumPy kernels only.

The prohibited direction is:

`feature_store -> app.market_state.frames`

Frame adapters remain caller-facing research/UI ergonomics. They are not
feature-store materialization contracts and they are not durable artifact
schemas.

## Validation Requirements

Hard gates for this slice:

- feature-store `return_1` parity against `simple_returns`
- no downstream imports from `app.market_state.frames`
- full feature-store and market-state targeted tests
- full repo pytest
- compileall
- docs validation
- pip check
- `git diff --check`

## Follow-Up

Future downstream adoption requires a separate review before:

- adding exact Pack 1 kernels for multi-period returns or rolling close-price
  statistics
- migrating label-store, prediction, backtest, simulation, training, market-data,
  or execution paths to Pack 1 primitives
- making frame adapter outputs durable artifacts
- promoting frame adapter functions to top-level `app.market_state`
