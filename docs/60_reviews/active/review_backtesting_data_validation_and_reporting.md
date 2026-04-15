- status: active
- canonical_for: backtesting_data_validation_and_reporting_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-12
- owner: shared

# Review: Backtesting - Data Validation And Reporting

## Review Metadata

- review_id: `review_backtesting_data_validation_and_reporting`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_phase_doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- related_task_brief: [../../40_task_briefs/active/task_backtesting_data_validation_and_reporting.md](../../40_task_briefs/active/task_backtesting_data_validation_and_reporting.md)
- related_program_packet: [../../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)
- reviewed_on: `2026-04-12`
- reviewer: `Codex`
- change_window: `completion of slice-1 truthful reporting for parent truth, universe eligibility, trust battery, snapshot status, and provisional cost scaffold`

## Review Status

This review is `active`.

That means the bounded code-bearing scope for backtesting `data_validation_and_reporting` is mergeable, but still open for one tightening pass on semantics and reporting truth.

## Reviewed Slice

Implement the first truthful reporting and inspection surfaces for `data_validation_and_reporting` without widening into strategy logic.

The currently reviewed boundary is:

- extend current parent inspection and readiness helpers
- add truthful report presets under the existing `duckdb-report` surface
- add targeted tests for the new reports and helpers
- keep strategy implementation out of scope

## Phase And Task Alignment

- current phase control remains [../../../current_phase.md](../../../current_phase.md)
- active implementation slice remains `post-phase hardening: single-machine ml data prep`
- this reviewed slice belongs to the planning-ready branch created by [../../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)

The review does not widen current phase control by itself.

It records the bounded code-bearing work now executed under the existing backtesting slice packet.

## Review Class

- dominant class: code-bearing
- allowed secondary work: matching review synchronization only

## Claimed Change

Add truthful repo surfaces for two of the four required truth gates before any strategy implementation:

- adjusted-price availability
- walk-forward report surfaces

The implemented scope across the current slice is:

- parent truth inspection, including raw-price status and OHLCV counts
- latest-holdout window-manifest reporting
- daily universe eligibility with deterministic exclusion reasons
- coverage-incident and trust-battery reporting
- market-snapshot status reporting
- provisional cost-scenario scaffolding
- report-preset exposure through `duckdb-report`

## What Actually Changed

### Canonical docs changed

- this review

### Materialization-provenance docs changed

- none beyond this review synchronization

### Implementation files changed

- `app/market_data/inspection.py`
- `app/market_data/history_slices.py`
- `app/market_data/backtesting_policy.py`
- `app/market_data/snapshots.py`
- `app/market_data/__init__.py`
- `app/duckdb_support/reports.py`
- `tests/market_data/test_inspection.py`
- `tests/market_data/test_market_history_slice.py`
- `tests/test_duckdb_reports.py`

## What The Implementation Now Proves

### 1. Adjusted-price fidelity is not yet proven

The implementation now exposes that current repo reality is still raw-price oriented:

- `CanonicalBarSpec.payload` currently contains only `source` and `timeframe`
- canonical-bar manifests are materialized with `price_basis = raw`
- default feature and label specs require `price_basis = raw`

The new parent-truth reporting surfaces this as `raw_only_blocked` rather than implying adjusted-price readiness.

### 2. Walk-forward truth remains latest-holdout only

The implementation now exposes a truthful window-manifest surface that reports:

- `supported_window_family = runtime_latest_holdout_only`
- explicit fold windows when latest holdout is realizable
- blocked status and reason when it is not

It does not relabel the current repo as supporting a broader rolling walk-forward battery.

### 3. `duckdb-report` now carries truthful backtesting slice-1 report presets

The report catalog now includes:

- `market_data_daily_universe_eligibility`
- `market_data_coverage_incidents`
- `market_data_snapshot_status`
- `market_data_cost_scaffold`
- `market_data_parent_truth`
- `market_data_parent_window_manifests`

These are additive and stay inside the existing generic report surface.

### 4. Daily universe and exclusion truth are now explicit, but not fully production-honest yet

The implementation now exposes one point-in-time-safe daily eligibility surface with deterministic exclusion reasons.

The current exclusion lane includes:

- explicit instrument-class exclusions from a repo-managed overlay
- `classification_unresolved`
- `missing_current_bar`
- `close_below_5`
- `insufficient_prior_bars`
- `insufficient_trailing_median_dollar_volume`
- `insufficient_trailing_coverage`
- `anomaly_cooldown_active`

This keeps liquid-core claims out of strategy work until the symbol-classification lane is actually populated.

The remaining open truth is that the default classification overlay is still effectively blocking real liquid-core eligibility unless repo-managed classifications or explicit overrides are supplied.

### 5. Trust battery and snapshot freshness are now explicit

The implementation now exposes:

- coverage incidents relative to the prior-day eligible universe
- a `market_snapshot_status` surface that reports `missing`, `verified_current`, `verified_stale`, or `verification_failed`

That gives the repo one truthful inspection lane for data readiness without widening into strategy code.

### 6. Cost scaffolding exists, but is still diagnostic only

The implementation now exposes one reusable provisional cost-scenario scaffold.

It is intentionally:

- report-only
- not wired into `app/simulation`
- not a claim that realistic trading costs are fully implemented

## Review Check

The implementation stays inside the backtesting/calculator blueprint lane and protects the active-slice boundary.

It does not:

- change contracts
- widen into strategy implementation
- misstate the current repo as adjusted-price ready
- misstate latest holdout as a broader walk-forward battery

## Validation Checked

- `./.venv/bin/pytest -q tests/market_data/test_inspection.py tests/market_data/test_market_history_slice.py tests/test_duckdb_reports.py`
- `./.venv/bin/pytest -q tests/test_main.py`
- `./.venv/bin/pytest -q tests/test_market_snapshots.py`

## Missing Tests Or Validation

- no adjusted-price backtesting parent has been proven yet
- no rolling walk-forward battery exists beyond `runtime_latest_holdout_only`
- the provisional cost scaffold is not yet applied by simulation
- the default classification overlay remains unpopulated unless explicit overrides are supplied

## Risks Still Worth Watching

- a future Builder pass could still try to treat raw-price results as literature-faithful adjusted-price research
- later Builder work could overclaim universe or cost truth before those report surfaces exist
- later strategy slices could bypass the required trust/report surfaces in the name of speed

## Current Decision

- active review for the slice-1 reporting boundary
- mergeable continuation, not final signoff

This active review means the repo now has the required reporting boundary to continue later backtesting work without inventing trust rules ad hoc, but still needs one tightening pass to keep the semantics honest.

It does not mean:

- adjusted-price fidelity is proven
- rolling walk-forward is implemented
- strategy calculators or simulation cost application are complete
- the classification layer is truly ready for liquid-core reporting without overrides
