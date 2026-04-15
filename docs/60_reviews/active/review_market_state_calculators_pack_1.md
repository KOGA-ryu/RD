- status: active
- canonical_for: review_market_state_calculators_pack_1
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Review: Market-State Calculators Pack 1

## Decision Block

- Accepted for isolated merge: yes
- Approved for top-level frame export: no
- Approved for downstream frame adapter imports: no
- Approved for exact-parity feature-store NumPy kernel use: yes, after
  downstream API review
- Follow-up slice required before broader downstream adoption: yes

Pack 1 is accepted as isolated calculator infrastructure. It is not approved
for frame-adapter use in feature-store, label-store, prediction, simulation,
backtest, training, market-data, or execution paths.

## Review Metadata

- review_id: `review_market_state_calculators_pack_1`
- status: accepted for isolated merge
- owner: shared
- current_control_state: [../../10_architecture/current_control_state.md](../../10_architecture/current_control_state.md)
- related_program_map: [../../10_architecture/program_map.md](../../10_architecture/program_map.md)
- related_promotion_frontier: [../../10_architecture/promotion_frontier.md](../../10_architecture/promotion_frontier.md)
- related_task_brief: [../../40_task_briefs/active/task_market_state_calculators_pack_1.md](../../40_task_briefs/active/task_market_state_calculators_pack_1.md)
- related_downstream_review: [review_market_state_downstream_api.md](review_market_state_downstream_api.md)
- related_calendar_review: [review_market_state_daily_calendar_adapter.md](review_market_state_daily_calendar_adapter.md)
- related_question_packet: none
- reviewed_on: 2026-04-15
- reviewer: Dex
- change_window: Pack 1 calculator implementation and review closure

## Reviewed Slice

This review covers the first reusable market-state calculator layer under
`app/market_state/`.

The slice claimed to produce small, causal, inspectable primitives for price,
return, volatility, relationship, liquidity, and health state, plus a typed
output envelope, registry, pandas frame adapter, tests, and contract docs.

Boundary protected:

- no strategy selection logic
- no artifact writer
- no feature-store or label-store rewrites
- no persistence contract for calculator outputs
- no top-level `app.market_state` frame exports
- no downstream imports of `app.market_state.frames`
- no native/C++ optimization work

## File Manifest

Because the worktree is broadly dirty, this review records exact Pack 1 scope
instead of relying on `git status` noise.

### Owned Files

Code:

- `app/market_state/__init__.py`
- `app/market_state/_common.py`
- `app/market_state/frames.py`
- `app/market_state/health.py`
- `app/market_state/liquidity.py`
- `app/market_state/prices.py`
- `app/market_state/registry.py`
- `app/market_state/relationships.py`
- `app/market_state/returns.py`
- `app/market_state/types.py`
- `app/market_state/volatility.py`

Tests:

- `tests/market_state/__init__.py`
- `tests/market_state/test_market_state_calculators.py`
- `tests/market_state/test_market_state_frame_boundaries.py`
- `tests/market_state/test_market_state_frames.py`

Docs and operator surfaces:

- `docs/010_math/calculator_math_research_overview.md`
- `docs/010_math/calculator_research_index.md`
- `docs/010_math/pack_01_market_state_calculators.md`
- `docs/20_contracts/market_state_frame_adapter.md`
- `docs/40_task_briefs/active/task_market_state_calculators_pack_1.md`
- `docs/10_architecture/build_tasklist.md`
- `docs/doc_index.md`

Tooling and dependencies:

- `requirements.txt`
- `scripts/profile_market_state_calculators.py`

### Intentional Collateral Updates

- `tests/market_data/test_artifacts.py`: updated rejected-row manifest
  expectation to match the current expanded canonical bar spec payload.
- `tests/market_data/test_canonical_bar_spec.py`: updated canonical bar spec
  payload expectation to include raw price-basis and adjustment semantics.
- `tests/market_data/test_market_history_slice.py`: updated daily universe
  eligibility expectation to include `classification_truth_status`.

These are test expectation repairs for contracts already present in the repo.
They are not new market-state feature scope.

### Explicitly Out Of Scope

All other dirty worktree paths are out of scope for this review, including:

- existing dataset, feature-store, label-store, prediction, simulation,
  training, execution, backtesting, market-data, and lineage work outside the
  Pack 1 files listed above
- existing deleted `.gitkeep`, pipeline, retrieval, services, and old phase
  review files
- NAS/runtime scripts unrelated to `scripts/profile_market_state_calculators.py`
- execution v1, IBKR, Alpaca, DuckDB tick-staging, and C++ optimization work
- every active review/task packet not named for Market-State Calculators Pack 1

## Claimed Change

The task brief claimed this slice would add Pack 1 market-state calculators:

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

It also claimed the pandas frame adapter would remain an adapter over NumPy
kernels, not a replacement for them.

## What Actually Changed

### Implementation

- Added NumPy-based calculator kernels under `app/market_state/`.
- Added a typed `MarketStateOutput` envelope and calculator registry.
- Added a pandas frame adapter under `app.market_state.frames`.
- Completed the frame adapter surface with `ewma_volatility_frame`.
- Kept frame adapter symbols out of top-level `app.market_state`.
- Added a small non-blocking synthetic benchmark for frame adapter overhead.

### Tests

- Added formula, validation, and registry tests for Pack 1 kernels.
- Added frame adapter tests for price-basis, relationship, liquidity, health,
  ugly input, and source-order behavior.
- Added frame-vs-kernel parity tests where output shape permits.
- Added import-boundary tests proving downstream modules do not import
  `app.market_state.frames`.

### Docs

- Added calculator research notes under `docs/010_math/`.
- Added the Pack 1 task brief.
- Added the market-state frame adapter contract.
- Updated doc index and build tasklist to point at the active Pack 1 surfaces.

## Import Boundary

Allowed:

- `from app.market_state.frames import ...`

Not allowed in this slice:

- `from app.market_state import simple_return_frame`
- top-level `app.market_state` frame exports
- downstream imports from feature-store, label-store, prediction, simulation,
  backtest, market-data, training, or execution modules

## Parity Summary

| calculator | kernel exists | frame adapter exists | parity tested | notes |
| --- | --- | --- | --- | --- |
| adjusted price / adjusted close | yes | yes | yes | Frame adapter exposes adjusted close row-wise. |
| simple return | yes | yes | yes | Row-wise parity. |
| log return | yes | yes | yes | Row-wise parity. |
| overnight gap return | yes | yes | yes | Row-wise parity after first row. |
| intraday return | yes | yes | yes | Row-wise parity. |
| rolling mean return | yes | yes | yes | Row-wise parity. |
| realized volatility | yes | yes | yes | Row-wise parity. |
| EWMA volatility | yes | yes | yes | Row-wise parity with explicit `min_periods`. |
| average true range | yes | yes | yes | Row-wise parity. |
| drawdown | yes | yes | yes | Row-wise parity. |
| VWAP | yes | yes | partial | Kernel is scalar weighted average; frame is row-level exact VWAP from `trade_value / volume`. |
| average daily volume | yes | yes | yes | Row-wise parity. |
| average daily dollar volume | yes | yes | yes | Approximate fallback path is flagged. |
| share turnover | yes | yes | yes | Row-wise parity. |
| rolling covariance | yes | yes | shape-tested | Frame output is rolling matrix-shaped. |
| rolling correlation | yes | yes | shape-tested | Frame output is rolling matrix-shaped. |
| beta | yes | yes | shape-tested | Frame output is long-form benchmark-aligned. |
| missing-bar rate | yes | yes | behavior-tested | Frame path depends on injected calendar adapter. |
| stale-data age | yes | yes | behavior-tested | Frame path depends on fixed `now`/`as_of`. |

## Contract Impact

- `market_state_frame_adapter.md` is a new contract surface for the pandas
  adapter.
- Existing market-data contracts are not changed by Pack 1.
- Canonical bar spec and classification truth test updates reflect existing
  current contracts; this review does not claim those as Pack 1 semantics.

## Validation Checked

Scoped manifest commands:

```bash
git diff --name-only -- \
  app/market_state \
  tests/market_state \
  docs/20_contracts/market_state_frame_adapter.md \
  scripts/profile_market_state_calculators.py \
  requirements.txt \
  docs/40_task_briefs/active \
  docs/60_reviews/active
```

Result after this review packet was added:

```text
docs/40_task_briefs/active/task_post_phase_hardening_import_run_finalization_consistency.md
requirements.txt
```

Because most Pack 1 files are currently untracked, `git status --short` was
also used to build the manifest in this review.

Pack 1 targeted tests:

```bash
./.venv/bin/pytest -q \
  tests/market_state/test_market_state_calculators.py \
  tests/market_state/test_market_state_frames.py \
  tests/market_state/test_market_state_frame_boundaries.py
```

Final result:

```text
24 passed
```

Full repo tests:

```bash
./.venv/bin/pytest -q
```

Final result:

```text
412 passed in 70.85s
```

Other gates:

```bash
./.venv/bin/python -m compileall app tests scripts
./.venv/bin/python scripts/validate_docs.py
./.venv/bin/python -m pip check
git diff --check
```

Final results:

```text
compileall passed
validation passed: 169 markdown file(s) checked
No broken requirements found.
git diff --check passed
```

Downstream import scan:

```bash
rg "app\.market_state\.frames|from app\.market_state import .*_frame" \
  app/feature_store app/label_store app/predictions app/simulation \
  app/backtesting app/execution app/training app/market_data
```

Final result:

```text
no matches
```

Benchmark smoke:

```bash
./.venv/bin/python scripts/profile_market_state_calculators.py \
  --assets 50 \
  --bars 60 \
  --json
```

Final result:

```json
{
  "assets": 50,
  "bars_per_asset": 60,
  "benchmark": "market_state_frame_adapter_awareness",
  "frame_seconds": 0.007858,
  "frame_to_kernel_ratio": 0.652423,
  "kernel_seconds": 0.012045,
  "merge_gate": "non_blocking_unless_pathological",
  "note": "Synthetic awareness benchmark only; not a downstream integration authorization.",
  "rows": 3000,
  "semantic_class": "synthetic_row_wise_parity_scope",
  "window": 20
}
```

The benchmark is informational only.

## Missing Tests Or Validation

No required Pack 1 acceptance check is missing for isolated merge.

Known deferred validation:

- no downstream feature-store or backtest integration test, because downstream
  adoption is explicitly not authorized in this slice
- no real exchange-calendar wrapper test, because session-calendar wrappers are
  follow-up work
- no durable artifact materialization test, because output persistence is not
  part of Pack 1

## Risks

- The worktree is broadly dirty, so reviewers must use this review manifest
  rather than raw `git status` as the Pack 1 boundary.
- `pandas==3.0.2` and `numpy==2.4.4` are now explicit dependencies; full repo
  tests and `pip check` passed locally, but dependency changes remain worth
  watching in CI.
- Matrix-shaped and summary-shaped frame outputs are intentionally not forced
  into row-wise parity. The contract documents these shape exceptions.

## Acceptance Checks

This review is accepted only if:

- Pack 1 targeted tests pass.
- Full repo tests pass.
- `compileall`, doc validation, `pip check`, and `git diff --check` pass.
- Downstream import scan has no matches.
- Frame adapter remains under `app.market_state.frames`.
- Review file records the owned/collateral/out-of-scope manifest.
- No downstream adoption is included in the slice.

## Acceptance Decision

Accepted for isolated merge.

Reason:

- Pack 1 primitives and frame adapter are implemented.
- The adapter boundary is protected by code shape, docs, and tests.
- Targeted and full validation passed locally before review closure.
- Remaining work is downstream integration or session-calendar wrapping, not
  completion of Pack 1 itself.

## Deferred Scope To Defend

- Do not start Signal-Quality Calculators until this review is closed.
- Do not wire `app.market_state.frames` into feature-store, label-store,
  prediction, simulation, backtest, market-data, training, or execution paths.
- Do not add durable calculator artifacts until consumers and storage boundary
  are explicitly selected.
- Do not re-open C++ or DuckDB optimization work under the calculator review.
- Do not clean unrelated dirty-worktree files as part of this review.

## Cleanup Needed

- After final validation is recorded, move this review to
  `docs/60_reviews/accepted/` if the repo process wants accepted reviews out of
  `active/`.
- Keep the Pack 1 task brief active only if the team wants it to serve as the
  live downstream-adoption reminder; otherwise move it to completed in a
  separate docs-cleanup slice.

## Follow-On Work

The next implementation slice should be one of:

- downstream API review for feature-store/backtest reuse of Pack 1 primitives
- session-calendar wrapper work for overnight, intraday, VWAP, missing-bar, and
  stale-data calculations
- Pack 2 Signal-Quality Calculators after Pack 1 review is fully closed

The default next move is downstream API review, not implementation spread.
