- status: active
- canonical_for: backtesting_data_validation_and_reporting_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-12
- owner: shared

# Task: Backtesting - Data Validation And Reporting

## Objective

Create the first planning-ready Builder packet for the `Massive` daily-bar backtesting program.

The bounded implementation outcome for the future Builder slice is:

- one truthful trusted-parent selection path for backtesting inputs
- one daily universe-eligibility and exclusion-reason reporting surface
- one explicit data-trust battery surface aligned to the wiki trust gates
- one walk-forward window-manifest reporting surface that does not overclaim beyond repo reality
- one reusable cost-report scaffold for later rule-based and ML strategy slices

This packet does not activate the slice by itself.

It defines the exact first code-bearing backtesting slice so Builder Dex can implement without inventing trust rules ad hoc.

## Why This Task Exists

The backtesting program packet and wiki lane already locked the downstream order:

1. `data_validation_and_reporting`
2. `rule_based_baseline_backtests`
3. `ml_strategy_backtests_on_same_harness`

What is still missing inside the repo is the first Builder packet for slice 1.

That gap matters because current repo reality is still weaker than the research canon in four important ways:

- adjusted-price fidelity is not yet proven
- daily universe-eligibility reporting is not yet implemented
- `duckdb-report` does not yet expose universe, cost, or walk-forward reports
- current split readiness is a `latest_holdout` helper, not a general walk-forward reporting surface

This packet exists to keep strategy implementation from starting on top of unverified data assumptions or incomplete report surfaces.

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- active review: [../../60_reviews/active/review_post_phase_hardening_single_machine_ml_workflow.md](../../60_reviews/active/review_post_phase_hardening_single_machine_ml_workflow.md)
- related program packet: [task_post_phase_hardening_massive_backtesting_program_v1.md](task_post_phase_hardening_massive_backtesting_program_v1.md)
- matching review: [../../60_reviews/active/review_backtesting_data_validation_and_reporting.md](../../60_reviews/active/review_backtesting_data_validation_and_reporting.md)
- related question packet: none

## Task Class

- dominant class: docs-only control-packet drafting
- intended downstream slice class: code-bearing
- allowed secondary work in this packet: repo control-doc synchronization only

## Designated Owner

- primary owner: `Builder Dex`
- supporting role: `Planner Dex`

## Required Handoff Artifacts

- one repo-side `Task Brief`
- one repo-side live `Review`
- future Builder output: `Implementation Result`

No `Curated Source Pack` or `Librarian Improvement Log` is required in this packet because the canonical research lane already exists in the wiki.

## Scope

### In Scope

1. define the exact first code-bearing backtesting slice for `data_validation_and_reporting`
2. lock the required truthfulness checks for:
   - adjusted-price availability
   - trusted parent selection
   - daily universe eligibility
   - cost-report surfaces
   - walk-forward report surfaces
3. name the concrete repo files and tests the future Builder slice should touch first
4. document the stop conditions that must block strategy implementation if trust gates fail
5. synchronize repo discovery docs so this packet is no longer only a roadmap naming target

### Out Of Scope

- implementing the reporting slice itself under `app/` or `tests/`
- rule-based strategy calculators or baseline backtests
- ML strategy backtests
- new `strategy_spec` or second backtest-engine design
- live execution, scanner, or journaling expansion
- duplicating the wiki dossiers into repo docs

## Canonical Inputs

- [../../../current_phase.md](../../../current_phase.md)
- [../../doc_index.md](../../doc_index.md)
- [../../10_architecture/repo_skeleton_roadmap_view.md](../../10_architecture/repo_skeleton_roadmap_view.md)
- [../../10_architecture/project_shape_doctrine.md](../../10_architecture/project_shape_doctrine.md)
- [../../10_architecture/strategy_calculator_blueprint.md](../../10_architecture/strategy_calculator_blueprint.md)
- [../../10_architecture/backtesting_library_cross_reference_plan.md](../../10_architecture/backtesting_library_cross_reference_plan.md)
- [task_post_phase_hardening_massive_backtesting_program_v1.md](task_post_phase_hardening_massive_backtesting_program_v1.md)
- [../../60_reviews/active/review_post_phase_hardening_massive_backtesting_program_v1.md](../../60_reviews/active/review_post_phase_hardening_massive_backtesting_program_v1.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../20_contracts/market_history_slice.md](../../20_contracts/market_history_slice.md)
- [../../20_contracts/market_data_invariants.md](../../20_contracts/market_data_invariants.md)
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
- wiki lane root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1`
- wiki implementation playbook: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/implementation_playbook.md`
- wiki strategy calculator blueprint: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/strategy_calculator_blueprint.md`
- wiki methodology and promotion gates: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/methodology_and_promotion_gates.md`
- wiki data validation and universe rules: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/data_validation_and_universe_rules.md`

## Repo-Reality Findings That This Packet Must Respect

### Adjusted-price truth

Current repo reality is not adjusted-price ready by default:

- `CanonicalBarSpec.payload` currently contains only `source` and `timeframe`
- canonical-bar artifact manifests are currently materialized with `price_basis = raw`
- default feature and label specs both require `price_basis = raw`

Therefore the future Builder slice must:

- prove adjusted-price availability explicitly before any literature-fidelity claim
- or emit a blocker/report that says the backtesting lane is still raw-price only
- and must not silently relabel raw-price backtests as adjusted-price research

### Universe and eligibility truth

Current repo reality already has:

- `build_ml_readiness_report()` with eligible-row counts
- `latest_holdout` readiness logic on top of `market_history_slice`

Current repo reality does not yet have:

- daily eligible-universe counts for backtesting
- daily exclusion-reason counts
- incident-day coverage reports aligned to the wiki trust battery

### Reporting truth

Current `duckdb-report` surfaces are limited to:

- `import_quality`
- `feature_label_coverage`
- `prediction_coverage`
- `simulation_summary`
- `artifact_feature_manifests`
- `artifact_prediction_rows`
- `artifact_simulation_fills`

There is no current report preset for:

- daily universe membership
- exclusion reasons
- incident days
- walk-forward window manifests
- cost sensitivity
- turnover

### Walk-forward truth

Current repo reality supports a truthful `latest_holdout` helper.

That is not the same thing as a general rolling walk-forward framework.

The future Builder slice must either:

- implement a truthful window-manifest surface that states exactly what window family exists
- or stop and escalate with a blocker packet

It must not call a single latest-holdout split a walk-forward battery.

## Semantic-Entry Versus Materialization-Provenance Impact

### Semantic-entry surfaces touched

- none intended in this packet

### Materialization-provenance surfaces touched

- this task brief
- the matching live review
- doc-discovery references that make this packet discoverable

### Rule

This packet is allowed to package the next implementation slice.

It is not allowed to smuggle new artifact semantics, pricing semantics, or simulation meanings into the repo without explicit contract updates.

## Contracts Touched

- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
  - rely only
- [../../20_contracts/market_history_slice.md](../../20_contracts/market_history_slice.md)
  - rely only
- [../../20_contracts/market_data_invariants.md](../../20_contracts/market_data_invariants.md)
  - rely only
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
  - rely only

## Architecture Touched

- [../../10_architecture/repo_skeleton_roadmap_view.md](../../10_architecture/repo_skeleton_roadmap_view.md)
  - clarify planning state only
- [../../10_architecture/project_shape_doctrine.md](../../10_architecture/project_shape_doctrine.md)
  - rely only
- [../../10_architecture/strategy_calculator_blueprint.md](../../10_architecture/strategy_calculator_blueprint.md)
  - rely only

## Files Expected To Change

For this packet-drafting slice:

- this task brief
- [../../60_reviews/active/review_backtesting_data_validation_and_reporting.md](../../60_reviews/active/review_backtesting_data_validation_and_reporting.md)
- [../../doc_index.md](../../doc_index.md)
- [../../10_architecture/repo_skeleton_roadmap_view.md](../../10_architecture/repo_skeleton_roadmap_view.md)

For the future Builder implementation slice:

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

## Files Not Expected To Change

- `current_phase.md`
- `app/backtesting/`
- `app/simulation/`
- `app/predictions/`
- strategy dossiers in the repo
- contract docs under `docs/20_contracts/`

## Constraints

- keep `post-phase hardening: single-machine ml data prep` as the active implementation slice
- treat the wiki lane as the research canon and this repo packet as control only
- extend `duckdb-report` before introducing any disconnected reporting mechanism
- keep universe eligibility daily and point-in-time safe
- block literature-fidelity claims unless adjusted-price availability is actually proven
- do not label `latest_holdout` as walk-forward unless the implementation surface truly supports that meaning
- do not start strategy implementation while trust gates remain unresolved

## Validation Required

For this packet-drafting slice:

- verify the repo task brief and matching review both exist
- verify the packet is discoverable from `doc_index.md`
- verify roadmap wording no longer treats this exact filename as merely hypothetical
- run `python scripts/validate_docs.py`

For the future Builder implementation slice:

- targeted pytest for `tests/test_duckdb_reports.py`
- targeted pytest for `tests/test_main.py`
- targeted pytest for `tests/market_data/test_market_history_slice.py`
- targeted pytest for `tests/market_data/test_inspection.py`
- one fixture-backed proof that `list_duckdb_reports()` includes the new universe, cost, and window-manifest presets
- one fixture-backed proof that adjusted-price status is reported truthfully as proven or blocked

## Risks

- strategy work starting from raw-price data while implicitly claiming adjusted-price fidelity
- static-universe shortcuts replacing daily point-in-time eligibility truth
- a new reporting lane forking away from `duckdb-report`
- latest-holdout logic being mislabeled as a full walk-forward battery
- cost-report surfaces being postponed until after strategy logic, which would contaminate baseline comparisons

## Deliverables

1. one repo-side Builder packet for `data_validation_and_reporting`
2. one matching live review
3. one updated roadmap/index path that makes the packet discoverable
4. one explicit statement of repo-reality truth gates before strategy implementation

## Done Means

This packet is done only when:

- the repo contains this task brief and the matching review
- the packet cites the controlling wiki lane and repo blueprint docs explicitly
- adjusted-price, universe-reporting, cost-report, and walk-forward truth gates are stated concretely
- the packet names the future Builder file-touch and validation surfaces precisely enough to code from
- the repo still makes clear that single-machine ML data prep remains the active implementation slice

## Handoff Output

The next recommended move after this packet is:

- execute `task_backtesting_data_validation_and_reporting.md` as the first code-bearing backtesting slice

If Builder Dex finds that adjusted-price truth or walk-forward truth cannot be implemented honestly from current repo surfaces, Builder Dex must return a blocker packet before any strategy family work begins.

## Cleanup Required

- update `doc_index.md`
- update `repo_skeleton_roadmap_view.md`
- do not touch `current_phase.md`

## Control Rule

If a proposed change for the future Builder slice:

- hides raw-price reality behind adjusted-price wording
- invents a second reporting stack instead of extending `duckdb-report`
- treats static membership as a substitute for daily eligibility truth
- relabels latest-holdout as walk-forward without implementing the actual boundary
- or widens into strategy logic before trust/report surfaces are complete

stop and escalate with a blocker packet instead of continuing.
