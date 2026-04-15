- status: active
- canonical_for: review_market_state_daily_calendar_adapter
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Review: Market-State Daily Calendar Adapter

## Decision Block

- Accepted for Pack 1 closure: yes
- Approved for top-level calendar adapter export: no
- Approved for downstream frame adapter imports: no
- Approved for durable market-state output artifacts: no
- Pack 2 may open after this closure commit: yes

This review closes the remaining Pack 1 calendar and downstream API work. It
keeps the boundary narrow: daily regular-session expected-bar support for
missing-bar calculations, plus exact-parity feature-store use of top-level
NumPy kernels only.

## Review Metadata

- review_id: `review_market_state_daily_calendar_adapter`
- status: accepted for Pack 1 closure
- owner: shared
- current_control_state: [../../10_architecture/current_control_state.md](../../10_architecture/current_control_state.md)
- related_tasklist: [../../10_architecture/build_tasklist.md](../../10_architecture/build_tasklist.md)
- related_pack_review: [review_market_state_calculators_pack_1.md](review_market_state_calculators_pack_1.md)
- related_downstream_review: [review_market_state_downstream_api.md](review_market_state_downstream_api.md)
- related_contract: [../../20_contracts/market_state_frame_adapter.md](../../20_contracts/market_state_frame_adapter.md)
- reviewed_on: 2026-04-15
- reviewer: Dex
- change_window: Pack 1 downstream API and daily calendar adapter closure

## Reviewed Slice

This review covers the Pack 1 closure work after the initial calculator
implementation review:

- exact-parity feature-store use of `app.market_state.simple_returns` for
  `return_1`
- daily regular-session calendar adapter over `app.market_data.market_calendar`
- asset-local expected-bar ranges for `missing_bar_rate_frame`
- contract and tasklist updates that keep durable artifacts and downstream frame
  adoption unauthorized

Boundary protected:

- no top-level export of frame adapter functions
- no top-level export of the daily calendar adapter
- no downstream imports from `app.market_state.frames`
- no durable market-state output artifacts
- no Pack 2 code or docs in this closure commit

## File Manifest

Exact files owned by this closure:

Code:

- `app/feature_store/materialize.py`
- `app/market_state/calendar.py`
- `app/market_state/frames.py`

Tests:

- `tests/feature_store/test_feature_store_phase_02.py`
- `tests/market_state/test_market_state_calendar.py`
- `tests/market_state/test_market_state_frame_boundaries.py`
- `tests/market_state/test_market_state_frames.py`

Docs and review surfaces:

- `docs/10_architecture/build_tasklist.md`
- `docs/20_contracts/market_state_frame_adapter.md`
- `docs/doc_index.md`
- `docs/60_reviews/active/review_market_state_daily_calendar_adapter.md`
- `docs/60_reviews/active/review_market_state_downstream_api.md`

Explicitly out of scope:

- Pack 2 research or task docs
- feature-store frame adapter adoption
- backtest, prediction, training, execution, label-store, or market-data
  downstream adoption
- durable market-state artifact persistence
- full exchange-calendar or broker-calendar semantics

## What Actually Changed

Feature-store materialization now uses the top-level Pack 1 `simple_returns`
kernel for `return_1` only. Other feature-store values remain local because
they are not exact Pack 1 equivalents.

The new daily calendar adapter supports only `freq = "1D"` and
`session_basis = "regular"`. It returns UTC-midnight trading-day keys, not
market open times, market close times, auction timestamps, or early-close
boundary instants.

`missing_bar_rate_frame` now evaluates expected bars over each asset's observed
timestamp range. This prevents one asset's wider history from fabricating
missing bars before another asset's first observed row or after its last
observed row.

## Contract Impact

Changed:

- `market_state_frame_adapter.md` now documents the daily calendar adapter and
  the UTC-midnight trading-day key law.
- It also records that `app.market_state.frames` remains unauthorized for
  feature-store materialization.

Deferred:

- `MarketStateOutput` remains a runtime output envelope only.
- No durable market-state artifact contract is created in this closure.
- Any future persistence contract requires a concrete downstream consumer and a
  separate review.

## Validation Checked

Targeted validation:

```bash
./.venv/bin/pytest -q tests/market_state tests/feature_store
```

Result:

```text
43 passed
```

Downstream frame-import scan:

```bash
rg "app\.market_state\.frames|from app\.market_state import .*_frame" \
  app/feature_store app/label_store app/predictions app/simulation \
  app/backtesting app/execution app/training app/market_data
```

Result:

```text
no matches
```

Full validation:

```bash
./.venv/bin/pytest -q
./.venv/bin/python -m compileall app scripts tests
./.venv/bin/python scripts/validate_docs.py
./.venv/bin/pip check
git diff --check
```

Result:

```text
416 passed
compileall passed
validation passed: 170 markdown file(s) checked
No broken requirements found.
git diff --check passed
```

## Missing Tests Or Validation

No required Pack 1 closure check is missing.

Known deferrals:

- no full listing/delisting lifecycle metadata
- no intraday or all-session calendar adapter support
- no durable market-state output artifact tests
- no Pack 2 calculator tests

## Risks

- The current calendar adapter inherits the existing repo calendar's limits. It
  is a deterministic daily trading-day adapter, not a full exchange calendar.
- Missing-bar lifecycle correctness is still approximate until point-in-time
  listing and delisting metadata exists.

## Acceptance Decision

Accepted for Pack 1 closure.

Reason:

- The remaining Pack 1 calendar gap is closed without widening the frame adapter
  boundary.
- Exact-parity downstream kernel use is documented and tested.
- Durable artifacts remain explicitly deferred.
- Targeted and full validation passed locally.
