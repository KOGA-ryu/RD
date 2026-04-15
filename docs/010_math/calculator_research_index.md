- status: active
- canonical_for: calculator_research_index
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Calculator Research Index

## Purpose

This directory is the repo-side research lane for calculator math.

It holds advisory source material, formula surveys, implementation references,
and open questions for calculator packs. It does not override task briefs,
architecture docs, contract docs, code, or tests.

## Authority Boundary

- Research and source material live here.
- Active implementation scope lives in `docs/40_task_briefs/active/`.
- Architecture and reuse doctrine live in `docs/10_architecture/`.
- Durable artifact semantics live in `docs/20_contracts/`.
- Code truth lives in `app/` and tests once implemented.

If a research note conflicts with a task brief, contract, or implementation
test, treat the research note as advisory until reconciled.

## Current Research Materials

- [calculator_math_research_overview.md](calculator_math_research_overview.md)
- [pack_01_market_state_calculators.md](pack_01_market_state_calculators.md)
- [pack_02_signal_quality_calculators.md](pack_02_signal_quality_calculators.md)

## Calculator Pack Roadmap

### Pack 1: Market-State Calculators

Status: implemented and in Pack 1 closure review.

Current implementation task:
[../40_task_briefs/active/task_market_state_calculators_pack_1.md](../40_task_briefs/active/task_market_state_calculators_pack_1.md)

Current research note:
[pack_01_market_state_calculators.md](pack_01_market_state_calculators.md)

Research focus:

- price basis and adjustment consistency
- return conventions
- volatility and range estimators
- covariance, correlation, and beta
- liquidity primitives
- market-data health primitives

### Pack 2: Signal-Quality Calculators

Status: active planning slice.

Current implementation task:
[../40_task_briefs/active/task_signal_quality_calculators_pack_2.md](../40_task_briefs/active/task_signal_quality_calculators_pack_2.md)

Current research note:
[pack_02_signal_quality_calculators.md](pack_02_signal_quality_calculators.md)

Research focus:

- signal stability
- rank persistence
- information coefficient
- hit rate and base-rate diagnostics
- leakage and lookahead checks
- signal decay

### Pack 3: Portfolio And Risk Calculators

Status: planned.

Research focus:

- portfolio variance
- factor and benchmark exposure
- concentration
- volatility targeting
- drawdown and tail-risk measures
- scenario and stress metrics

### Pack 4: Backtest Statistics Calculators

Status: planned.

Research focus:

- return attribution
- Sharpe and finite-sample uncertainty
- multiple-testing controls
- bootstrap and walk-forward diagnostics
- benchmark-relative evaluation
- robustness gates

### Pack 5: Execution-Quality Calculators

Status: planned.

Research focus:

- slippage
- implementation shortfall
- fill quality
- participation
- market impact proxies
- broker/paper truth warnings

### Pack 6: Monitoring And Operability Calculators

Status: planned.

Research focus:

- data freshness
- completeness and gap tracking
- model/output drift
- runtime health
- alert thresholds
- reconciliation and audit summaries

## Rules For Future Research Notes

- Create one file per calculator pack or tightly bounded topic.
- Keep formulas and assumptions explicit.
- Separate finance definitions from repo implementation law.
- Record whether a source is primary, vendor documentation, practical guidance,
  or advisory interpretation.
- Do not turn research notes into hidden implementation contracts.
