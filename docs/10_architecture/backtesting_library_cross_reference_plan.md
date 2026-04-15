- status: active
- canonical_for: backtesting_library_cross_reference_plan
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-12
- owner: shared

# Backtesting Library Cross-Reference Plan

## Purpose

This file gives `Librarian Dex` one concrete operating plan for cross-referencing:

- the math needed to implement the first backtesting slice
- the repo code surfaces that will carry that math
- the library and wiki sources that should justify each build choice

It is a support plan for the active backtesting packet.

It is not a replacement for the task brief, the strategy calculator blueprint, or the canonical wiki lane.

## Target Slice

The immediate target is:

- [../40_task_briefs/active/task_backtesting_data_validation_and_reporting.md](../40_task_briefs/active/task_backtesting_data_validation_and_reporting.md)

The first downstream build question is not “which strategy should we code first?”

It is:

- which math rules, data-trust thresholds, and report semantics must be justified before Builder Dex writes the first backtesting reporting code

## Control Truth

The active implementation slice remains:

- `post-phase hardening: single-machine ml data prep`

This plan does not activate the backtesting implementation slice.

It only tells `Librarian Dex` how to package the supporting math-to-code cross-reference packet so Builder Dex can start cleanly when that slice is explicitly activated.

## Inputs Librarian Dex Must Start From

### Repo-side control docs

- [planner_bootstrap_packet.md](planner_bootstrap_packet.md)
- [three_dex_operating_model.md](three_dex_operating_model.md)
- [project_shape_doctrine.md](project_shape_doctrine.md)
- [strategy_calculator_blueprint.md](strategy_calculator_blueprint.md)
- [../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)
- [../40_task_briefs/active/task_backtesting_data_validation_and_reporting.md](../40_task_briefs/active/task_backtesting_data_validation_and_reporting.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/market_history_slice.md](../20_contracts/market_history_slice.md)
- [../20_contracts/market_data_invariants.md](../20_contracts/market_data_invariants.md)
- [../20_contracts/simulation_spec.md](../20_contracts/simulation_spec.md)

### Canonical wiki lane

- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/index.md`
- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/strategy_calculator_blueprint.md`
- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/methodology_and_promotion_gates.md`
- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/data_validation_and_universe_rules.md`
- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/implementation_playbook.md`
- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/research_scope_and_source_map.md`

### Primary library shelves

- `/share/CE_CACHEDEV1_DATA/wiki/sources/trading`
- `/share/CE_CACHEDEV1_DATA/wiki/sources/math`
- `/share/CE_CACHEDEV1_DATA/wiki/sources/computer`
- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/oss_teardowns/nautilustrader`

### Local library-assistant surfaces

- `app/library_assistant/service.py`
- `app/cli/parser.py`
- `app/cli/main.py`
- `app/cli/commands.py`

## Preflight Rules

Before doing cross-reference work, `Librarian Dex` must verify:

1. the library data root exists
   - expected default: repo-local `rudedude_library/data/default`
2. the review-hub notes root exists
   - expected default: repo-local `rudedude_review_hub/synthesis/textbook_engine_notes`
3. the `rudedude_library` package is importable in the active environment

Current repo reality at the time of this plan:

- the library data root exists
- the review-hub root exists
- `rudedude_library` is not importable in the current Python environment

That means `Librarian Dex` must treat library importability as the first operational check.

If importability still fails when the cross-reference pass begins, `Librarian Dex` should:

- record it in the `Librarian Improvement Log`
- use direct NAS/wiki retrieval as the fallback
- avoid pretending the local `library-search`, `library-explain`, or `library-build-brief` commands are usable until the environment issue is fixed

## NAS Safety Rule

The NAS is currently performing active data-writing work.

Because of that, `Librarian Dex` must treat the NAS and wiki roots as:

- read-only for this cross-reference pass

That means:

- allowed:
  - read wiki pages
  - read source shelves
  - read OSS teardown pages
  - read NAS-hosted notes and summaries
- not allowed:
  - edit wiki pages
  - create new wiki pages
  - reorganize NAS folders
  - write helper artifacts onto the NAS during the pass

If new source-pack or cross-reference documents are needed while the NAS is in this active-writing state, `Librarian Dex` should:

- draft them locally first
- return the proposed NAS/wiki target paths
- defer actual NAS/wiki writes until the runtime is no longer in a sensitive write window

## Deliverables Librarian Dex Must Produce

For this slice, `Librarian Dex` should produce three bounded outputs.

### 1. Curated Source Pack addendum

This addendum should be narrowly scoped to:

- `data_validation_and_reporting`

It should not re-dump the full backtesting research lane.

It should rank only the sources needed for:

- adjusted-price truth
- calendar and coverage math
- universe eligibility math
- OHLCV anomaly rules
- walk-forward/window semantics
- daily-bar cost scaffold math
- OSS code-shape comparisons

### 2. Math-to-code cross-reference matrix

This is the main output.

It should map:

- one build concern
- one math rule or formula
- one or more source citations
- one or more repo code targets
- one or more test/report targets
- one explicit truthfulness risk or blocker

### 3. Librarian Improvement Log

This must record:

- broken retrieval flows
- missing concept tags
- weak source summaries
- duplicate sources
- missing review-hub notes
- any repeated manual steps that should become tooling

## Output Location Rule

The canonical research-facing outputs should live in the existing wiki lane, not only in chat.

Recommended new wiki artifacts:

- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/data_validation_and_reporting_source_pack.md`
- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/data_validation_and_reporting_math_code_cross_reference.md`

While the NAS remains in an active data-writing window, treat those as planned target paths only.

During that window:

- draft locally
- keep the repo to pointers and control references only
- do not write the final artifacts to the NAS/wiki yet

## Cross-Reference Workflow

### Step 1: Freeze the build target inventory

Read the active task brief first and list the exact repo surfaces Builder Dex is expected to change:

- `app/duckdb_support/reports.py`
- `app/cli/parser.py`
- `app/cli/main.py`
- `app/cli/commands.py`
- `app/market_data/inspection.py`
- `app/market_data/history_slices.py`
- `tests/test_duckdb_reports.py`
- `tests/test_main.py`
- `tests/market_data/test_market_history_slice.py`
- `tests/market_data/test_inspection.py`

Then classify each as:

- already exists and must be extended
- exists but does not yet express the needed semantics
- missing and likely needed later

### Step 2: Break the slice into math questions

Do not search the library with one broad query like “backtesting data validation.”

Split the slice into distinct math questions:

1. price basis and adjusted-price truth
2. trading-calendar spine and expected-date coverage
3. symbol-level coverage and incident-day thresholds
4. liquid-core universe eligibility and exclusion reasons
5. OHLCV sanity and duplicate/conflict handling
6. walk-forward window semantics versus latest-holdout semantics
7. cost-report scaffold math using `ADV`, realized volatility, and participation

### Step 3: Run one library retrieval pass per math question

Preferred command family when the library package is importable:

```bash
python3 -m app.cli.main library-search --query "<query>" --mode hybrid --limit 8
python3 -m app.cli.main library-explain --query "<query>" --mode hybrid --limit 5
python3 -m app.cli.main library-build-brief --query "<query>" --path "<repo-file>"
```

If importability is still broken, use NAS/wiki retrieval directly and produce the same output manually.

### Step 4: Bind each math question to code targets

For every retrieved math concept, ask:

- which repo file should own this rule
- which report should surface it
- which test should prove it
- which contract or architecture doc constrains how it may be implemented

Do not allow a source note to remain detached from code ownership.

### Step 5: Build the cross-reference matrix

For each row in the matrix, record:

- build concern
- math rule or formula
- source citation or NAS/wiki path
- target repo files
- target tests
- target user-visible report surface
- blocker or uncertainty

If a row cannot name code ownership, it is not ready for Builder Dex.

### Step 6: Surface blockers explicitly

`Librarian Dex` must stop and flag a blocker whenever:

- the literature assumes adjusted closes but repo reality is still raw-price only
- a point-in-time universe rule cannot be justified from available sources
- a desired report concept has no clean home inside existing `duckdb-report` surfaces
- the available math source is too strategy-specific for the current reporting slice

## Required Matrix Rows For This Slice

The first cross-reference matrix should contain at least these rows.

### 1. Adjusted-price truth

- math object:
  - corporate-action-aware return measurement
- likely source shelves:
  - `trading`
  - `math`
  - `computer`
- repo targets:
  - `app/market_data/inspection.py`
  - `app/market_data/history_slices.py`
  - `app/duckdb_support/reports.py`
  - `docs/20_contracts/canonical_bars.md`
- test/report targets:
  - adjusted-price status report
  - blocker note if current parent is raw-price only

### 2. Trading-calendar and coverage math

- math object:
  - expected trading-day spine
  - coverage ratio
  - incident-day threshold
- canonical thresholds already chosen in the wiki:
  - symbol coverage `>= 95%`
  - incident day if fewer than `90%` of prior-day eligible symbols have bars
- repo targets:
  - `app/market_data/inspection.py`
  - `app/duckdb_support/reports.py`
  - `tests/market_data/test_inspection.py`

### 3. Liquid-core universe math

- math object:
  - `close >= 5.00`
  - trailing `60`-day median dollar volume `>= 10,000,000`
  - at least `252` prior daily bars
  - trailing coverage `>= 95%`
  - anomaly cooldown over trailing `20` trading days
- repo targets:
  - `app/market_data/history_slices.py`
  - `app/market_data/inspection.py`
  - `app/duckdb_support/reports.py`
  - `tests/market_data/test_market_history_slice.py`

### 4. OHLCV anomaly math

- math object:
  - finite prices
  - bar inequality checks
  - non-negative volume
  - zero-volume anomaly treatment
  - duplicate and conflict semantics
- repo targets:
  - `app/market_data/inspection.py`
  - `app/duckdb_support/reports.py`
  - `tests/market_data/test_inspection.py`

### 5. Walk-forward manifest semantics

- math object:
  - latest-holdout versus rolling walk-forward
  - explicit window manifests
  - purge and embargo only if the slice truly needs them
- repo targets:
  - `app/market_data/history_slices.py`
  - `app/duckdb_support/reports.py`
  - `tests/market_data/test_market_history_slice.py`
  - `tests/test_duckdb_reports.py`

### 6. Cost-report scaffold math

- math object:
  - `ADV`
  - realized volatility
  - participation-rate scaling
  - half-spread or fee floor
  - cost-sensitivity sweep ranges
- repo targets:
  - `app/duckdb_support/reports.py`
  - `app/cli/commands.py`
  - `tests/test_duckdb_reports.py`

The cost math should be framed as a reporting scaffold for later strategy slices, not as final strategy implementation.

## Query Bundles Librarian Dex Should Reuse

Use narrow queries instead of long natural-language prompts.

### Adjusted-price truth

- `adjusted close split dividend total return daily equities`
- `corporate actions backtest adjusted prices daily bars`

### Trading-calendar and coverage

- `NYSE trading calendar missing bars coverage daily equities`
- `daily stock data coverage incident threshold backtest`

### Liquid-core universe

- `median dollar volume liquidity filter common stocks`
- `point in time equity universe eligibility daily backtest`

### OHLCV anomaly handling

- `OHLCV sanity checks daily bars duplicate conflict`
- `equity daily bar validation open high low close volume`

### Walk-forward semantics

- `rolling walk forward backtest window manifest`
- `latest holdout versus walk forward time series evaluation`

### Cost scaffold

- `transaction cost model ADV volatility participation daily equities`
- `implementation shortfall daily bar backtest cost proxy`

### OSS code-shape references

- `nautilustrader reporting cost universe walk forward`
- `LEAN universe selection reporting backtest metrics`
- `backtrader commission slippage analyzer universe`

## Mapping Rules

When mapping source material into code expectations:

- math goes first
- repo semantics go second
- OSS examples go third

Never invert that order.

An OSS project may show how to package a report surface, but it does not outrank the chosen repo semantics or the chosen wiki thresholds.

## Exclusions

For this slice, `Librarian Dex` should exclude:

- tick-level microstructure math
- intraday execution models
- options, futures, or leveraged ETF universe methods
- factor-neutral or industry-neutral portfolio construction details
- strategy-alpha papers that do not affect data trust or reporting semantics

Those matter later, but they are not part of the first reporting slice.

## Acceptance Signs

The cross-reference pass is good enough when:

- every required matrix row names at least one math source and one repo code owner
- Builder Dex can see where each threshold or formula came from
- adjusted-price uncertainty is explicit rather than implied away
- the plan distinguishes current repo reality from future strategy ambitions
- the resulting source pack is small enough to read in one sitting

## Failure Signs

The cross-reference pass is failing when:

- sources are listed without code ownership
- code files are listed without source justification
- adjusted-price and raw-price semantics are mixed casually
- one “backtesting” source dump tries to answer every future strategy question at once
- the matrix does not tell Builder Dex which tests should be written

## Control Rule

If a proposed cross-reference packet:

- widens beyond `data_validation_and_reporting`
- starts choosing strategy rules instead of trust/reporting rules
- treats unverified library retrieval as authoritative
- or cannot connect a math concept to a concrete repo owner

stop and return a blocker note instead of pretending the packet is ready.
