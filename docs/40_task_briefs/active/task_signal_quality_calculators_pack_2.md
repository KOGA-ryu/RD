- status: active
- canonical_for: signal_quality_calculators_pack_2
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Task Brief: Signal-Quality Calculators Pack 2

## Objective

Define and then build the second reusable calculator layer for `rudedude`:
Signal-Quality Calculators.

This pack measures whether a signal is stable, causal, predictive, and
inspectable. It does not select portfolios or decide whether a strategy is
promotion-ready.

## Scope

Pack 2 owns pure signal-quality primitives for:

- rank persistence
- rank turnover
- signal autocorrelation
- cross-sectional signal dispersion
- information coefficient
- rank information coefficient
- rolling information coefficient
- hit rate versus later outcome sign
- top-minus-bottom outcome spread
- quantile monotonicity
- signal decay
- null and non-finite signal rate
- duplicate signal-key diagnostics
- leakage and non-causal window diagnostics

The first implementation slice should start with a smaller subset only after
this task brief is reviewed.

## Non-Goals

This pack does not add:

- strategy selection logic
- ranking-to-portfolio conversion
- sizing calculators
- cost calculators
- execution-quality calculators
- durable artifact schemas
- feature-store, backtest, prediction, execution, or promotion integration
- pandas frame adapters before kernel semantics are stable

## Required Laws

- Signal timestamp, outcome timestamp, and horizon must be explicit.
- Rank direction must be explicit.
- Calculators must not compute forward outcomes unless a separate outcome
  contract authorizes that input shape.
- Missing outcomes must be dropped or flagged explicitly.
- Leakage diagnostics must not be softened into successful quality metrics.
- Pack 2 must not import from `app.market_state.frames`.
- Durable output artifacts require a later review.

## Implementation Shape

The eventual code-bearing slice should follow Pack 1:

- pure NumPy kernels first
- typed output envelope reuse where appropriate
- registry entries with explicit use class
- tests for formula behavior, invalid inputs, and causal alignment
- optional pandas adapter only after kernel semantics are reviewed

The first code slice should live under a new namespaced package rather than
mixing signal-quality logic into `app.market_state`.

## Acceptance Checks For The First Code Slice

- Unit tests cover every implemented calculator.
- Tests prove signal and outcome timestamps are aligned causally.
- Tests prove missing outcomes are handled by the documented policy.
- Tests prove rank direction changes output as expected.
- Tests prove leakage diagnostics fail or flag deterministically.
- No downstream integration occurs in the same slice.
- `compileall`, docs validation, `pip check`, and full repo tests pass.

## Follow-Up Work

- Choose the first concrete calculator subset after research review.
- Decide whether Pack 2 should consume existing label outputs or a separate
  forward-outcome input contract.
- Add a review packet before any downstream adoption.
