- status: active
- canonical_for: strategy_calculator_blueprint
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Strategy Calculator Blueprint

## Purpose

This file turns the current backtesting research direction into a repo-facing implementation blueprint.

It exists to answer four questions:

- how calculator-first strategy research should be shaped inside `rudedude`
- which strategy layers must stay separate so scanner, backtesting, execution, and journaling can reuse them
- which strategy families are core versus secondary for the current build direction
- how research-facing formulas should map into current repo surfaces without inventing a second engine

Use:

- [current_control_state.md](current_control_state.md) for what is active now
- [program_map.md](program_map.md) for the live forward roadmap
- [system_overview.md](system_overview.md) for the artifact-centered platform meaning
- [project_shape_doctrine.md](project_shape_doctrine.md) for the cross-domain reuse doctrine
- [repo_skeleton_roadmap_view.md](repo_skeleton_roadmap_view.md) for the current and planned repo shape
- [../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md) for the active backtesting program packet

The detailed research canon for this blueprint lives in the wiki lane at:

- `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/strategy_calculator_blueprint.md`

## Control Truth

Current execution is governed by [current_control_state.md](current_control_state.md), not by this blueprint.

This file does not activate new coding work by itself.

It defines the intended next build shape so future Builder slices can implement strategy research without rediscovering the architecture.

## Operating Objective

The current strategy-research posture is:

- calculator first
- daily-bar first
- bounded-memory first
- modest-compute first
- external-ML later, not local-ML first

That means the local repo should optimize for:

- deterministic calculators
- trusted market-data parents
- reusable ranking, sizing, and cost engines
- one explicit simulation boundary
- honest reporting under realistic turnover and cost assumptions

It should not optimize for:

- heavyweight local ML training as the primary lane
- a second opaque backtest engine
- domain-specific copies of the same strategy math

## Calculator Separation Rule

Every strategy family must stay split across five independent layers:

1. signal math
2. ranking and candidate generation
3. sizing and portfolio shaping
4. cost and slippage
5. robustness and promotion testing

This is non-negotiable.

If one layer is changed, the others must remain inspectable.

That is the only honest way to compare:

- strategy families
- parameter neighborhoods
- universe variants
- scanner versus backtest behavior
- future execution or journaling consumers

## Calculator Contract

Every reusable strategy calculator should answer these questions explicitly:

- what trusted parent data it reads
- what timing boundary it assumes
- what deterministic payload it emits
- whether it is a signal calculator, a ranking calculator, a sizing calculator, a turnover-control calculator, or a cost calculator
- which downstream surface consumes it

## Shared Input Rules

All strategy calculators should assume:

- one trusted daily-bar parent built from `Massive`
- one explicit eligible universe per date
- signal computed using information available at the close of `t`
- first actionability at the next session, normally `t+1` open
- no same-bar clairvoyance

Research-preferred formulas may assume adjusted closes.

Current repo reality does not yet guarantee a new adjusted-price lane for every study.

Therefore:

- research-facing docs may name adjusted-price formulas when that is what the literature uses
- Builder slices must either prove equivalent adjusted inputs exist or explicitly declare the deviation before claiming literature fidelity

## Shared V1 Calculator Families

The current v1 strategy layer should standardize these reusable calculators first.

### 1. Robust ranking calculator

For any raw score `s(i,t)`, the reusable default should be:

- robust cross-sectional centering
- robust scaling
- deterministic clipping

In research terms, the default rank calculator is a robust standardized score with median and `MAD` scaling plus clipping.

This belongs in a shared layer, not inside any one strategy family.

### 2. Regime calculator

At least one market-regime gate should be shared across strategy families.

The starter regime calculator is:

- benchmark trend gate driven by a long moving average

This gate is attractive because the same output can feed:

- scanner throttling
- long-only exposure control
- backtest regime segmentation
- journaling and post-trade annotation

### 3. Volatility calculator

The repo should expose one shared realized-volatility estimator for:

- inverse-volatility sizing
- volatility-managed exposure overlays
- cost scaling

This is sizing infrastructure, not signal logic.

### 4. Sizing calculator

Candidate generation and sizing must remain separate.

The default sizing engine should support:

- equal-weight targets
- inverse-volatility scaling
- long-only and long-short normalization rules
- later leverage multipliers from regime or volatility overlays

### 5. Turnover-control calculator

Turnover must be a first-class shared module.

The default shared tools should include:

- no-trade buffers
- rebalance smoothing
- rank-entry versus rank-exit hysteresis

These are not cosmetic.

They are part of whether a strategy survives honest costs.

### 6. Cost calculator

The reusable daily-bar cost engine should combine:

- fixed fee or half-spread floor
- participation versus `ADV` scaling
- volatility-sensitive impact scaling

This is the common comparison surface across strategy families.

Do not let each family invent its own friction fairy tale.

### 7. Robustness battery

The shared testing stack should include:

- rolling walk-forward evaluation
- calendar or regime subperiod breakdown
- universe perturbation sweeps
- parameter-neighborhood sweeps
- cost-sensitivity sweeps
- multiple-testing discipline such as `White's Reality Check` and `CSCV/PBO` when the rule family is large enough to justify them

## Family Priority Order

The current research-backed implementation priority is:

1. intermediate-horizon cross-sectional momentum
2. market-regime trend gate plus stock-level momentum ranking
3. short-term reversal after the cost and turnover engines are honest
4. pairs or spread mean reversion as an exploratory lane

### Core v1 family: cross-sectional momentum

This is the strongest first family because it is:

- literature-backed
- daily-bar friendly
- naturally rank-based
- compatible with long-only and long-short evaluation
- straightforward to express through shared sizing and cost layers

Residual momentum is a later refinement, not the first implementation target.

### Core v1 family: regime-gated trend plus momentum

This hybrid is especially reusable because:

- the regime filter is one calculator
- the stock selector is another calculator
- sizing remains a third calculator

That makes it a good cross-domain family for scanner, backtesting, future execution, and journaling.

### Secondary family: short-term reversal

This family should come only after:

- the cost engine is shared
- the turnover engine is shared
- liquidity filters are honest

Its value is not just the edge.

It is also a harsh test of whether the platform respects implementation reality.

### Exploratory family: pairs or spread mean reversion

This belongs in the blueprint now, but not as a core v1 build lane.

It is more operationally fragile because it raises:

- pair-formation questions
- borrow or shorting questions
- corporate-action sensitivity
- sector and event-regime sensitivity

## Repo Mapping

### `app/market_data/`

Owns the trusted parent and supporting inputs for strategy calculators:

- eligible universe inputs
- price and volume retrieval
- history slices
- benchmark series access
- future tradability or exclusion diagnostics

### `app/backtesting/`

Should own the reusable rule-calculator layer for:

- raw strategy scores
- candidate sets
- shared ranking helpers
- regime outputs
- sizing intents before simulation translation

This is where calculator composition belongs.

### `app/predictions/`

Should either host or accept a narrow compatibility surface so rule-based outputs can flow through the same downstream evaluation boundary used by ML predictions.

The rule is:

- rule-based baselines must become prediction-like scored rows or an equivalent compatibility payload
- they must not bypass the explicit downstream evaluation harness

### `app/simulation/`

Owns:

- first actionable timestamps
- orders, fills, trades, positions, and portfolio logs
- cost application
- turnover truth
- benchmark comparison outputs derived from durable run products

Signal code does not belong here.

### `app/duckdb_support/`

Owns the reusable report surfaces needed by every family:

- coverage and anomaly views
- holdings and turnover summaries
- cost-sensitivity views
- walk-forward summaries
- yearly breakdowns
- benchmark comparisons

### `tests/`

Tests should mirror the layer separation:

- raw signal tests
- ranking tests
- sizing tests
- turnover-control tests
- cost-model tests
- simulation-compatibility tests
- report and promotion-battery tests

## Preferred Build Order

When the repo activates this lane, the preferred build order is:

1. trusted universe and supporting data calculators
2. shared ranking, volatility, turnover, and cost calculators
3. cross-sectional momentum baseline
4. regime-gated trend plus momentum hybrid
5. short-term reversal on the same shared harness
6. exploratory spread or pairs lane if the first three remain honest under costs

## Non-Negotiable Implementation Rules

- do not collapse signal, sizing, and cost logic into one parameter knot
- do not let strategy families carry their own private cost engines
- do not promote a strategy on full-sample PnL alone
- do not claim literature fidelity when adjusted-price or factor-neutral prerequisites are missing
- do not build a second direct-PnL shortcut path around `simulation_run`

## References

- [../../endgame.md](../../endgame.md)
- [current_control_state.md](current_control_state.md)
- [program_map.md](program_map.md)
- [system_overview.md](system_overview.md)
- [quant_research_doctrine.md](quant_research_doctrine.md)
- [project_shape_doctrine.md](project_shape_doctrine.md)
- [repo_skeleton_roadmap_view.md](repo_skeleton_roadmap_view.md)
- [../20_contracts/market_data_invariants.md](../20_contracts/market_data_invariants.md)
- [../20_contracts/simulation_spec.md](../20_contracts/simulation_spec.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
- [../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)
