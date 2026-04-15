- status: active
- canonical_for: build_tasklist
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Rudedude Build Tasklist

Last updated: 2026-04-15

This is the working tasklist for the `rudedude` build. Keep this file current
as tasks move from planned work into implemented, verified tooling.

This file is an operator task board. It does not replace
[current_control_state.md](current_control_state.md), [program_map.md](program_map.md),
or the contract docs. If this file disagrees with a contract, the contract wins.

## Current Snapshot

- [x] Repo is operational, not greenfield.
- [x] NAS/Picard is the canonical overnight Massive market-data runner.
- [x] Dev Mac remains code/control-plane first, not the canonical market-data
  writer.
- [x] `data/db/stock_data.sqlite3` execution smoke remains blocked by
  insufficient month-end anchors in feasible parents.
- [x] That blocker is data-readiness, not an execution-engine failure.
- [x] Execution v1 exists as CLI-first, paper-first infrastructure with fake
  paper, Alpaca paper, and IBKR paper adapter shapes.
- [x] IBKR live/paper gateway testing is paused until the local/gateway session
  can be revisited.
- [x] Optimization sweep produced a real result and should now be parked.
- [x] DuckDB semantic tick staging is opt-in and byte-identical to Python on the
  local real raw tick sample.
- [x] Latest local optimization sample: opportunistic `pipbar`
  `2025-11-05.csv.gz` raw tick file, external to the default raw root.
- [x] Latest sample size: `2,657,605,595` compressed bytes.
- [x] Latest sample row count: `133,375,631`.
- [x] Python tick-staging baseline on that sample: about `222.77s`.
- [x] DuckDB semantic tick-staging candidate on that sample: about `87.64s`.
- [x] DuckDB real-sample output parity: `11,789` staged ticker files,
  byte-identical to Python.
- [x] C++ production integration remains unauthorized.
- [x] Optimization work is parked unless NAS validation or a measured C++ study
  reopens it.
- [ ] Current active task: Signal-Quality Calculators Pack 2 planning.

## Operating Rules

- [x] Treat Python orchestration as canonical until a narrower engine earns
  explicit parity and operational acceptance.
- [x] Treat DuckDB tick staging as opt-in until NAS validation passes.
- [x] Never quote optimization speed without parity status beside it.
- [x] Treat real raw tick `.csv.gz` files as required for tick-staging
  performance conclusions.
- [x] Treat staged daily CSVs, sidecar DBs, canonical bars, and imported daily
  bars as invalid substitutes for raw tick optimization evidence.
- [x] Use explicit `--input-path` for all serious benchmarks.
- [x] Treat auto-discovery as blocker/probe convenience only.
- [x] Preserve source-row open/close semantics for tick staging.
- [x] Preserve malformed-row, allowlist, and market-session skip counters as
  part of the staging contract.
- [x] Do not persist `promotion_endpoint_selectable` as authored truth.
- [x] Keep role truth separate from readiness truth.
- [x] Keep execution submit/reconcile behavior separate from strategy logic.
- [x] Keep broker adapters thin and swappable.
- [x] Keep market-state calculator primitives below feature, label, strategy,
  and execution artifact layers.
- [x] Keep generated reports, copied DBs, and benchmark outputs outside
  committed source unless explicitly promoted.
- [ ] Add a small routine for refreshing this tasklist after major slices.

## Phase 0: Control Model And Repo State

- [x] Establish `docs/doc_index.md` as the repo doc entry point.
- [x] Establish [current_control_state.md](current_control_state.md) as active
  scope truth.
- [x] Establish [program_map.md](program_map.md) as forward roadmap truth.
- [x] Establish [promotion_frontier.md](promotion_frontier.md) as promotion
  frontier truth.
- [x] Establish current role model: Planner Dex, Builder Dex, Librarian Dex.
- [x] Establish task brief and review packet pattern.
- [x] Add active task briefs for execution, backtesting, ML strategy work, and
  runtime hardening.
- [x] Add current C++/optimization audit docs.
- [ ] Clean or classify unrelated dirty worktree files before merge/review.
- [ ] Decide whether this tasklist should also be mirrored into any NAS/wiki
  operator surface.

## Phase 1: Market Data And NAS Runtime

- [x] Build Massive raw tick staging into per-ticker daily bars.
- [x] Add staged daily bar manifest and `_COMPLETE` marker contract.
- [x] Add ticker allowlist support for staging.
- [x] Add `market_hours_only` support for staging.
- [x] Add market-date bucketing in `America/New_York`.
- [x] Add early-close, holiday, DST, and exact boundary tests for staging.
- [x] Add nightly Massive runner shape and status/precheck tooling.
- [x] Add NAS runner scripts and QNAP runtime documentation.
- [x] Add snapshot/export direction for downstream machines.
- [ ] Re-check NAS runner state before any data-readiness planning.
- [ ] Confirm current NAS raw root, DB path, status file, and latest reports.
- [ ] Assemble or identify a feasible raw market-data parent with enough
  month-end anchors.
- [ ] Run smoke readiness with explicit parent ID after assembly.
- [ ] Keep `data/db/stock_data.sqlite3` blocker visible until feasible parents
  satisfy month-end anchor gates.

## Phase 2: Optimization Sweep

- [x] Read `cpp_optimization_similar_systems_report.md`.
- [x] Establish optimization policy: profile first, no custom C++ without
  measured need and semantic parity.
- [x] Add `scripts/profile_cpp_candidates.py`.
- [x] Add `tick-staging`, `daily-import-core`, and `index-lab` profiling
  candidates.
- [x] Add `tick-staging-bakeoff`.
- [x] Classify Numba as `compute_kernel_only`, not a full pipeline peer.
- [x] Require a real raw tick `.csv.gz` for production-relevant tick-staging
  conclusions.
- [x] Add `real-raw-tick-closeout`.
- [x] Reject staged daily CSVs and SQLite sidecars as benchmark substitutes.
- [x] Run real local sample closeout against the opportunistic `pipbar` sample.
- [x] Implement opt-in DuckDB semantic tick-staging engine.
- [x] Prove fixture parity for source-order open/close, malformed-before-
  allowlist precedence, and market-session filtering.
- [x] Prove real-sample byte parity versus Python on the `pipbar` sample.
- [x] Measure real local speedup: about `2.5x` versus Python.
- [x] Keep `native_integration_decision = not_authorized_by_profile_harness`.
- [ ] Run the DuckDB semantic engine on NAS hardware before operational
  adoption.
- [ ] If NAS DuckDB remains too slow, create a separate study-repo C++ streaming
  tick-staging prototype.
- [ ] Only consider production C++ if the study prototype beats DuckDB
  materially and preserves exact parity.

## Phase 3: Execution V1

- [x] Define execution v1 as CLI-first, paper-first, broker-neutral.
- [x] Add execution journal schema and deterministic execution identities.
- [x] Add `execute` CLI plan/validate/submit/status/reconcile/cancel shape.
- [x] Add fake-paper adapter.
- [x] Add paper-vs-live truth surfaces.
- [x] Add idempotency and replay invariants.
- [x] Add submit-time broker preflight separate from plan-time snapshot.
- [x] Add broker-native order identity handling.
- [x] Add append-only fill/event projection law.
- [x] Add copied-DB `execute smoke-local` harness.
- [x] Add explicit data-readiness blocker for insufficient month-end anchors.
- [ ] Resume IBKR Client Portal Gateway testing when local session constraints
  are cleared.
- [ ] Validate IBKR account `DUM305996` only through explicit paper-gateway
  connectivity checks.
- [ ] Run fake-paper smoke after a feasible parent exists.
- [ ] Run Alpaca paper smoke only after account/environment variables are
  intentionally configured.
- [ ] Keep live trading out of scope.

## Phase 4: Data Readiness And Backtesting

- [x] Document Massive backtesting program lane.
- [x] Add readiness commands for execution smoke and market-data parents.
- [x] Make month-end anchors the primary feasibility blocker.
- [x] Add smoke report forensic fields for source DB, copied DB, parent ID,
  blockers, artifacts, and execution summary.
- [x] Add smoke assembly helper that stays tiny and defers readiness judgment to
  smoke readiness.
- [ ] Re-check actual NAS runtime status and latest backfill state.
- [ ] Assemble completed raw marketdate parents from sidecar/NAS data only when
  input rules are clean.
- [ ] Produce a feasible parent that passes readiness.
- [ ] Run rule baseline on that feasible parent.
- [ ] Add richer data validation reports for coverage, continuity, OHLC sanity,
  symbol counts, and staged-to-imported consistency.
- [ ] Decide whether the next objective is data readiness, execution smoke, or
  ML-on-same-harness work.

## Phase 5: Rule Strategy Lane

- [x] Establish rule strategy registry as role authority.
- [x] Map current rule variants to `promotion_candidate_in_principle`.
- [x] Keep `promotion_endpoint_selectable` derived, not authored.
- [x] Keep role truth separate from readiness truth.
- [x] Add rule promotion/readiness reporting surfaces.
- [ ] Run rule baseline against a feasible market-data parent.
- [ ] Validate turnover, cost, benchmark, and fold summaries for the first
  feasible parent.
- [ ] Keep rule-side role diversity claims out of docs until variants actually
  exist.

## Phase 6: ML Strategy Lane

- [x] Add ML strategy promotion hardening work.
- [x] Require classification truth for strategy-facing ML artifacts.
- [x] Treat missing classification truth the same as bad classification truth.
- [x] Centralize classification truth status authority.
- [x] Surface current classification registry as
  `operational_ticker_keyed_not_historical`.
- [x] Keep historical-audited classification as future upgrade path, not current
  blocker.
- [ ] Run ML strategies on the same harness only after data-readiness is real.
- [ ] Preserve ordinary daily prediction artifact wall: no strategy-role fields
  serialized into ordinary artifacts.
- [ ] Keep ML support blocked where raw tradable pricing or classification truth
  is unresolved.

## Phase 7: Docs, Reviews, And Hygiene

- [x] Keep optimization policy in
  [cpp_optimization_candidate_audit.md](cpp_optimization_candidate_audit.md).
- [x] Keep similar-systems report advisory, not doctrine.
- [x] Keep current control state separate from this tasklist.
- [x] Add review packets for active implementation lanes.
- [x] Organize calculator math research under `docs/010_math/` instead of
  treating it as cleanup noise.
- [ ] Decide which optimization results should be summarized in review notes.
- [ ] Clean up or split oversized tests where test files are becoming landfill.
- [ ] Add a merge/review checklist for the DuckDB optimization slice.

## Phase 8: Market-State Calculators

- [x] Open Pack 1 as the active non-optimization objective.
- [x] Add a Pack 1 task brief:
  [task_market_state_calculators_pack_1.md](../40_task_briefs/active/task_market_state_calculators_pack_1.md).
- [x] Add `app/market_state/` as a pure calculator layer, not an artifact
  writer.
- [x] Add typed output-envelope and calculator-registry primitives.
- [x] Add price-basis, return, volatility/range, relationship, liquidity, and
  health calculator modules.
- [x] Add tests for the Pack 1 calculator formulas and validation laws.
- [x] Add a calculator research index:
  [calculator_research_index.md](../010_math/calculator_research_index.md).
- [x] Promote the initial calculator math research note:
  [calculator_math_research_overview.md](../010_math/calculator_math_research_overview.md).
- [x] Add Pack 1 market-state calculator research:
  [pack_01_market_state_calculators.md](../010_math/pack_01_market_state_calculators.md).
- [x] Authorize pandas for a DataFrame adapter layer while keeping NumPy kernels
  as lower-level primitives.
- [x] Add `app/market_state/frames.py` as the pandas frame contract.
- [x] Add tests for the pandas frame adapter.
- [x] Add `ewma_volatility_frame` to complete the Pack 1 adapter surface.
- [x] Keep the frame adapter under `app.market_state.frames` only, not
  top-level `app.market_state`.
- [x] Add the market-state frame adapter contract:
  [market_state_frame_adapter.md](../20_contracts/market_state_frame_adapter.md).
- [x] Add frame/kernels parity tests where output shape permits.
- [x] Add import-boundary tests to keep downstream modules from adopting the
  adapter before review.
- [x] Review whether feature-store materialization should reuse these
  primitives in a later slice:
  [review_market_state_downstream_api.md](../60_reviews/active/review_market_state_downstream_api.md).
- [x] Authorize only exact-parity top-level `app.market_state` NumPy kernel use
  for feature-store materialization.
- [x] Keep `app.market_state.frames` unauthorized for feature-store and other
  downstream paths.
- [x] Add a daily regular-session calendar adapter without duplicating
  market-calendar truth.
- [x] Wire missing-bar frame calculations to asset-local observed ranges.
- [x] Defer durable market-state calculator artifact contracts until a concrete
  downstream consumer requires persistence:
  [review_market_state_daily_calendar_adapter.md](../60_reviews/active/review_market_state_daily_calendar_adapter.md).
- [x] Start Pack 2 as a docs-only planning slice:
  [task_signal_quality_calculators_pack_2.md](../40_task_briefs/active/task_signal_quality_calculators_pack_2.md).
- [x] Add Pack 2 signal-quality calculator research:
  [pack_02_signal_quality_calculators.md](../010_math/pack_02_signal_quality_calculators.md).
- [ ] Review Pack 2 research and choose the first code-bearing calculator
  subset.

## Next 10 Tasks

1. [ ] Review Pack 2 research and choose the first code-bearing calculator
   subset.
2. [ ] Decide whether Pack 2 consumes existing label outputs or a dedicated
   forward-outcome input contract.
3. [ ] Re-check NAS runtime status directly before planning data-dependent work.
4. [ ] Run DuckDB semantic tick staging on an explicit NAS raw tick sample if
   optimization adoption is reconsidered later.
5. [ ] Produce a feasible raw market-data parent with enough month-end anchors.
6. [ ] Run smoke readiness with an explicit parent ID.
7. [ ] Resume IBKR paper-gateway testing after the local session constraint is
   cleared.
8. [ ] Add exact multi-period return or rolling close-price kernels only if
   feature-store migration needs them.
9. [ ] Add full listing/delisting lifecycle metadata before treating
   missing-bar rates as point-in-time universe truth.
10. [ ] Move accepted Pack 1 review packets out of `active/` when review archive
   hygiene is next scheduled.

## Core Commands

Optimization evidence:

```bash
./.venv/bin/python scripts/profile_cpp_candidates.py real-raw-tick-closeout \
  --input-path /path/to/raw/ticks.csv.gz \
  --output-root /tmp/rudedude_raw_tick_closeout \
  --cache-label warmish

./.venv/bin/python scripts/stream_ticks_to_daily_bars.py \
  /path/to/raw/ticks.csv.gz \
  /tmp/rudedude_duckdb_stage \
  --engine duckdb
```

Focused validation:

```bash
./.venv/bin/pytest -q \
  tests/test_stream_ticks_to_daily_bars.py \
  tests/test_cpp_candidate_audit.py \
  tests/test_main.py::test_cli_main_stage_ticks_routes_staging_filters_and_lane

./.venv/bin/python -m compileall app scripts tests
./.venv/bin/python scripts/validate_docs.py
```

Market-state calculator gate:

```bash
./.venv/bin/pytest -q \
  tests/market_state/test_market_state_calculators.py \
  tests/market_state/test_market_state_frames.py \
  tests/market_state/test_market_state_frame_boundaries.py

./.venv/bin/python scripts/profile_market_state_calculators.py \
  --assets 50 \
  --bars 60 \
  --json
```

NAS/runtime checks:

```bash
ssh koga@172.16.1.74 \
  '/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/apps/rudedude/scripts/nas/nightly-massive-status.sh'

ssh koga@172.16.1.74 \
  '/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/apps/rudedude/scripts/nas/nightly-massive-precheck.sh'
```

Execution smoke direction:

```bash
./.venv/bin/python app/main.py execute smoke-readiness \
  --db-path /path/to/copied.sqlite3 \
  --parent-id <explicit_parent_id>

./.venv/bin/python app/main.py execute smoke-local \
  --source-db-path /path/to/source.sqlite3 \
  --parent-id <explicit_parent_id> \
  --out-root /tmp/rudedude_execution_smoke
```
