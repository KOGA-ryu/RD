- status: active
- canonical_for: post_phase_hardening_massive_backtesting_program_v1_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-12
- owner: shared

# Task: Post-Phase Hardening - Massive Backtesting Program V1

## Objective

Create the decision-complete research and execution packet for the first `Massive` daily-bar backtesting program.

The bounded outcome is:

- one repo-side task brief and one live review packet for the program
- one canonical wiki lane holding the source pack, methodology, universe rules, comparison note, strategy dossiers, implementation playbook, and librarian-improvement record
- one locked three-slice downstream build sequence:
  - `data_validation_and_reporting`
  - `rule_based_baseline_backtests`
  - `ml_strategy_backtests_on_same_harness`

## Why This Task Exists

The repo already has a working ingest lane, a real artifact graph, and a bounded simulation layer.

What is still weak is the research operating packet that turns those primitives into:

- trustworthy backtest inputs
- explicit strategy definitions
- repeatable robustness checks
- clean storage in the wiki instead of scattered chat or ad hoc notes

This task exists to make the next backtesting work implementable from documents instead of from memory.

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- active review: [../../60_reviews/active/review_post_phase_hardening_massive_backtesting_program_v1.md](../../60_reviews/active/review_post_phase_hardening_massive_backtesting_program_v1.md)
- related question packet: none

## Task Class

- dominant class: docs-only
- allowed secondary work: external wiki-lane creation and librarian-system packaging work only

## Designated Owner

- primary owner: `Librarian Dex`
- supporting role: `Planner Dex`

## Required Handoff Artifacts

- `Curated Source Pack`
- `Librarian Improvement Log`
- one repo-side `Task Brief`
- one repo-side live `Review`

`Implementation Result` is not required in this slice because no code-bearing Builder work is executed here.

## Scope

### In Scope

1. create one canonical wiki lane for `Massive` daily-bar backtesting research
2. publish one curated source pack using:
   - the stock-trading wiki
   - the `NautilusTrader`, `Backtrader`, and `LEAN` teardown lanes
   - the existing computer-science and math source shelves
   - repo-native `rudedude` architecture and contract docs
3. define one shared methodology and promotion-gates page that every strategy dossier must follow
4. define one data-validation and liquid-core-universe rules page before any strategy promotion
5. publish three code-ready starter strategy dossiers:
   - momentum
   - mean reversion
   - breakout / trend
6. publish one implementation playbook that locks the downstream Builder sequence
7. record one librarian-improvement log for friction observed while assembling the lane

### Out Of Scope

- code changes under `app/`, `tests/`, or `scripts/`
- creating a new first-class `strategy_spec` contract
- widening v1 from daily bars to tick-first research
- turning the repo into the canonical home for research dossiers
- live execution or broker workflow design

## Canonical Inputs

- [../../../current_phase.md](../../../current_phase.md)
- [../../doc_index.md](../../doc_index.md)
- [../../10_architecture/planner_bootstrap_packet.md](../../10_architecture/planner_bootstrap_packet.md)
- [../../10_architecture/three_dex_operating_model.md](../../10_architecture/three_dex_operating_model.md)
- [../../10_architecture/quant_research_doctrine.md](../../10_architecture/quant_research_doctrine.md)
- [../../10_architecture/hot_paths_vs_orchestration.md](../../10_architecture/hot_paths_vs_orchestration.md)
- [../../20_contracts/market_data_invariants.md](../../20_contracts/market_data_invariants.md)
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)
- [../../60_reviews/active/review_post_phase_hardening_single_machine_ml_workflow.md](../../60_reviews/active/review_post_phase_hardening_single_machine_ml_workflow.md)

## Canonical Wiki Lane

The canonical research store for this task is the stock-trading wiki lane at these exact paths:

- lane root: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1`
- index: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/index.md`
- curated source pack: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/curated_source_pack.md`
- methodology and promotion gates: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/methodology_and_promotion_gates.md`
- data validation and universe rules: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/data_validation_and_universe_rules.md`
- NautilusTrader comparison note: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/nautilustrader_comparison_note.md`
- momentum dossier: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/strategy_dossier_momentum.md`
- mean-reversion dossier: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/strategy_dossier_mean_reversion.md`
- breakout dossier: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/strategy_dossier_breakout.md`
- implementation playbook: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/implementation_playbook.md`
- librarian improvement log: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/librarian_improvement_log.md`

## Semantic-Entry Versus Materialization-Provenance Impact

### Semantic-entry surfaces touched

- none intended

### Materialization-provenance surfaces touched

- this task brief
- the matching live review
- the external wiki lane pages listed above

### Rule

This slice must not silently redefine any artifact, typed-ID, or contract semantics.

It may only package build-facing research and execution guidance on top of the current repo truth.

## Contracts Touched

- [../../20_contracts/market_data_invariants.md](../../20_contracts/market_data_invariants.md)
  - rely only
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
  - rely only
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)
  - rely only

## Architecture Touched

- [../../10_architecture/planner_bootstrap_packet.md](../../10_architecture/planner_bootstrap_packet.md)
  - rely only
- [../../10_architecture/three_dex_operating_model.md](../../10_architecture/three_dex_operating_model.md)
  - rely only
- [../../10_architecture/quant_research_doctrine.md](../../10_architecture/quant_research_doctrine.md)
  - rely only
- [../../10_architecture/hot_paths_vs_orchestration.md](../../10_architecture/hot_paths_vs_orchestration.md)
  - rely only

## Files Expected To Change

- this task brief
- [../../60_reviews/active/review_post_phase_hardening_massive_backtesting_program_v1.md](../../60_reviews/active/review_post_phase_hardening_massive_backtesting_program_v1.md)
- the exact wiki pages listed in `Canonical Wiki Lane`

## Files Not Expected To Change

- `app/`
- `tests/`
- `scripts/`
- `current_phase.md`
- contract docs under `docs/20_contracts/`

## Constraints

- daily bars are the canonical v1 research lane
- the default research universe is liquid-core U.S. common stocks plus a benchmark ETF bucket
- rule-based baselines must come before ML strategy packets
- no new `strategy_spec` contract in this slice
- no duplicate copy of full strategy dossiers inside the repo
- the repo must store exact wiki paths, not vague references
- repo-relative links only for repo-local docs

## Validation Required

- verify that the repo task brief and matching review both exist
- verify that every wiki page listed in `Canonical Wiki Lane` exists
- verify that the wiki `index.md` links back to the controlling repo task brief and review
- run `python scripts/validate_docs.py`

## Risks

- duplicating wiki research content into repo docs until the repo becomes the wrong source of truth
- leaving strategy behavior under-specified so Builder Dex still has to invent rules
- mixing data-trust validation with strategy-promotion decisions
- documenting a wiki lane vaguely enough that the next thread still has to rediscover it

## Deliverables

1. one repo-side control packet for the backtesting program
2. one canonical wiki lane with the full page set
3. one curated source pack
4. one methodology and promotion-gates page
5. one data-validation and universe-rules page
6. three code-ready strategy dossiers
7. one implementation playbook
8. one librarian-improvement log

## Done Means

This task is done only when:

- the repo contains this task brief and the matching live review
- the wiki lane exists at the exact path listed above
- the required wiki page set exists and is internally linked
- the repo packet names the downstream Builder sequence explicitly
- the strategy dossiers are decision-complete enough that Builder Dex can implement without choosing signal, universe, timing, cost, or promotion rules ad hoc
