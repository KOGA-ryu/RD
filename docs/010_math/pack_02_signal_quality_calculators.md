- status: active
- canonical_for: signal_quality_calculators_research_pack_2
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Pack 2 Research: Signal-Quality Calculators

## Purpose

This note opens the research lane for Signal-Quality Calculators.

Pack 2 measures whether a signal is stable, causal, predictive, and usable. It
does not decide what to trade, size positions, run portfolios, execute orders,
or promote strategies.

This note is advisory. The active implementation boundary lives in
[../40_task_briefs/active/task_signal_quality_calculators_pack_2.md](../40_task_briefs/active/task_signal_quality_calculators_pack_2.md).

## Core Build Claim

Signal quality is not one score.

The pack should expose small calculators that answer separate questions:

- does the signal rank persist?
- does the signal line up with later returns?
- does it beat a base rate?
- does its effect decay quickly?
- does it accidentally use future information?
- does it behave consistently across assets and time?

Each calculator should be causal, window-explicit, and independent from
portfolio construction.

## Candidate Calculator Families

### Rank And Stability

Candidate calculators:

- rank persistence
- rank turnover
- signal autocorrelation
- cross-sectional dispersion

Rules:

- compute on explicit per-timestamp signal panels
- keep rank direction explicit
- do not infer trade selection from rank quality

### Predictive Alignment

Candidate calculators:

- information coefficient
- rank information coefficient
- rolling information coefficient
- hit rate against forward-return sign

Rules:

- require caller-supplied forward outcome series
- align signal timestamp to later outcome timestamp explicitly
- never compute outcomes inside the signal-quality calculator unless that
  outcome contract already exists elsewhere

### Base-Rate And Decay

Candidate calculators:

- conditional mean outcome by signal bucket
- top-minus-bottom spread
- quantile monotonicity
- signal decay curve

Rules:

- bucket definitions must be explicit
- horizon definitions must be explicit
- missing outcomes must be dropped or flagged, never filled silently

### Leakage And Validity Diagnostics

Candidate calculators:

- future-overlap check
- duplicate timestamp/key check
- non-causal window check
- null/inf signal rate

Rules:

- diagnostics may return observability outputs rather than numeric alpha
  metrics
- failures should be explicit and inspectable

## Implementation Direction

Start with pure kernels and small typed outputs, following Pack 1.

Do not start with a pandas frame adapter unless the kernel contract is stable.
Do not add durable artifacts unless a downstream consumer requires persistence
and a separate review authorizes it.

## Open Questions

- Which forward outcome contract should Pack 2 consume first?
- Should the first implementation target cross-sectional daily panels only?
- Which signal direction conventions are already encoded in existing strategy
  outputs?
- Should leakage diagnostics fail hard or emit observability flags in v1?
