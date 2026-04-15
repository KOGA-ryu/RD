- status: active
- canonical_for: backtesting_rule_based_baseline_backtests_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Backtesting - Rule-Based Baseline Backtests

## Review Metadata

- review_id: `review_backtesting_rule_based_baseline_backtests`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_phase_doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- related_task_brief: [../../40_task_briefs/active/task_backtesting_rule_based_baseline_backtests.md](../../40_task_briefs/active/task_backtesting_rule_based_baseline_backtests.md)
- related_program_packet: [../../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)
- prerequisite_slice_1_review: [review_backtesting_data_validation_and_reporting.md](review_backtesting_data_validation_and_reporting.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `promotion hardening, shared regime gate, hysteresis turnover control, and research-adoption contract hardening on the existing prediction_artifact -> simulation_run bridge`

## Review Status

This review is `active`.

That means the rule-strategy lane is no longer only a provisional single-stream baseline replay. The repo now has:

- a repo-native classification registry with provenance
- a rule-strategy prediction path with explicit rule-score semantics
- a ranked-basket simulation path that enforces those semantics at read time
- a `promotion_walk_forward` evaluation mode on the market-calendar month-end spine
- a conditional split-adjusted parent lane with explicit semantic blockers
- a shared benchmark-trend regime calculator carried through manifests, simulation checks, and reports
- a second strategy variant that gates the monthly momentum basket to cash when the benchmark trend filter is off

The review remains open because promotion truth is still conditional, not universal:

- promotion mode hard-blocks unless the market-data parent is `split_adjusted_verified`
- the repo classification registry is operationally useful, not historically perfect
- realistic simulation-time cost application is still not solved beyond the current reporting overlay
- the exact external momentum/methodology canon was not source-verified from the canonical wiki lane in this environment
- explicit research provenance is now carried through current rule-strategy outputs, but older known artifacts may still resolve as `normalized_legacy`

## Reviewed Slice

Harden the fixed monthly momentum baseline and add one bounded second strategy variant without widening into a new architecture.

The reviewed boundary is:

- keep the first baseline posture fixed
- replace the empty classification overlay with a tracked registry
- add split-adjusted parent support only when source semantics prove true split-adjusted meaning
- add real rolling walk-forward evaluation on the existing harness
- add one shared regime gate and one cash-gated momentum variant on the same harness
- keep operator surfaces and artifacts narrow instead of inventing a second architecture

The reviewed baseline posture remains:

- `long_only`
- `equal_weight`
- `monthly`
- `Top 20`
- benchmarked to `SPY`
- month-end close decision clock
- `next_bar_open` first actionability
- `rank__momentum_score`
- `score_semantics = ordinal_rank_long_only`

The reviewed second variant is:

- `momentum_regime_gated_spy_10m_sma_cash_v1`
- same monthly `Top 20` momentum basket when the gate is on
- full cash when the gate is off
- gate rule: `SPY` month-end close `>` 10-month SMA including the current month-end close
- equality is gate-off
- decision rows still materialize on gate-off months

## Phase And Task Alignment

- current phase control remains [../../../current_phase.md](../../../current_phase.md)
- active implementation slice remains `post-phase hardening: single-machine ml data prep`
- this reviewed slice belongs to the planning-ready backtesting branch created by [../../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)

The review does not widen current phase control by itself.

It records a real hardening pass on the existing rule-strategy bridge plus one bounded second strategy variant.

## Review Class

- dominant class: code-bearing backtesting baseline hardening
- allowed secondary work: narrow contract widening, import/canonical-bar truth work, CLI wiring, report additions, and review sync

## Claimed Change

Harden the monthly momentum rule baseline so the repo can distinguish between:

- provisional raw-price full-history replay
- promotion-intended walk-forward replay on verified split-adjusted parents

without changing the baseline posture itself.

## What Actually Changed

### Canonical docs changed

- [../../40_task_briefs/active/task_backtesting_rule_based_baseline_backtests.md](../../40_task_briefs/active/task_backtesting_rule_based_baseline_backtests.md)
- [../../10_architecture/research_adoption_matrix.md](../../10_architecture/research_adoption_matrix.md)
- [../../40_task_briefs/completed/task_backtesting_rule_strategy_promotion_hardening.md](../../40_task_briefs/completed/task_backtesting_rule_strategy_promotion_hardening.md)
- this review

### Implementation files changed

- `app/backtesting/rule_baseline.py`
- `app/cli/commands.py`
- `app/cli/parser.py`
- `app/duckdb_support/reports.py`
- `app/market_data/artifact_models.py`
- `app/market_data/artifacts.py`
- `app/market_data/backtesting_policy.py`
- `app/market_data/canonical_bar_spec.py`
- `app/market_data/classification_registry.py`
- `app/market_data/classification_registry.json`
- `app/market_data/history_slices.py`
- `app/market_data/import_runner.py`
- `app/market_data/ingest/normalize.py`
- `app/market_data/ingest/validate.py`
- `app/market_data/inspection.py`
- `app/market_data/universe_reporting.py`
- `app/models/price_bar.py`
- `app/predictions/artifact_models.py`
- `app/predictions/artifacts.py`
- `app/predictions/materialize.py`
- `app/predictions/prediction_spec.py`
- `app/predictions/verification.py`
- `app/rule_strategy_registry.py`
- `app/simulation/artifact_models.py`
- `app/simulation/artifacts.py`
- `app/simulation/materialize.py`
- `app/simulation/simulation_spec.py`
- `app/simulation/verification.py`
- `tests/backtesting/test_rule_baseline.py`
- `tests/market_data/test_inspection.py`
- `tests/market_data/test_market_history_slice.py`
- `tests/test_duckdb_reports.py`
- `tests/test_main.py`
- `tests/test_market_snapshots.py`
- `tests/predictions/test_predictions_phase_06.py`
- `tests/simulation/test_simulation_phase_07.py`
- `tests/test_rule_strategy_registry.py`
- `tests/lineage/test_phase_08_lineage_and_registry.py`

## What The Implementation Now Proves

### 1. Classification truth is now repo-native and traceable

The repo now has a tracked classification registry with explicit provenance fields:

- `classification_registry_version`
- `classification_registry_mode = ticker_keyed_v1`
- `classification_registry_hash`

That registry is now the default source for daily-universe and rule-baseline runs.

The current posture is honest:

- ticker-keyed v1 is operationally useful
- it is not historically perfect
- unresolved symbols remain excluded
- `unresolved_symbol_count` stays scoped to the active candidate universe only

`SPY` is now handled explicitly as `benchmark_etf`:

- resolved for benchmark replay
- never basket-eligible

### 2. Adjusted-price support is conditional and semantically guarded

The canonical bar path now supports optional `adj_close`, but promotion-eligible adjusted output is allowed only when the source semantics are explicit.

The parent/canonical-bar truth now carries:

- `canonical_price_basis = raw | split_adjusted`
- `adjustment_input_field = none | adj_close`
- `adjustment_source_semantics = none_raw | vendor_declared_split_adjusted | vendor_declared_dividend_adjusted_blocked | vendor_declared_total_return_blocked | unknown_blocked`
- `volume_adjustment_rule = none | inverse_price_adjustment_ratio`

The adjusted lane is intentionally strict:

- adjusted `open/high/low/close = raw * adjustment_ratio`
- adjusted `volume = raw_volume / adjustment_ratio`
- only `vendor_declared_split_adjusted` can produce:
  - `adjusted_price_status = adjusted_ready`
  - `price_basis_truth = split_adjusted_verified`

If source semantics are ambiguous, the parent is blocked instead of being promoted with fiction.

### 3. The rule baseline now has two explicit evaluation modes

The runner now distinguishes between:

- `provisional_full_history`
- `promotion_walk_forward`

The provisional mode remains the current full-history single stream.

The promotion mode is explicit and hard-fails when its preconditions are not met.

The promotion walk-forward geometry is fixed:

- rolling walk-forward
- `36` months train
- `12` months test
- `1` month step
- market-calendar month-end decision clock
- `next_bar_open` first actionability
- benchmark anchored the same way

Fold membership is assigned from `decision_ts`, not symbol presence.

Simulation in promotion mode uses:

- `test` memberships only
- `fold_handling_mode = independent_by_fold`
- `capital_reset_policy = reset_each_fold`

There is no silent downgrade back to full-history mode.

### 4. Research-backed semantics now travel as explicit repo truth

Current rule-strategy variants now resolve through one central registry instead of duplicated string mappings across writers, readers, and reports.

The repo now carries explicit research-backed fields for current rule-strategy outputs:

- `momentum_formula_family`
- `gate_formula_family`
- `cost_application_truth`

Current frozen values are:

- `momentum_formula_family = 12_1_skip_1m`
- `gate_formula_family = none | spy_close_gt_sma10_month_sma`
- `cost_application_truth = diagnostic_post_simulation_overlay_only`

Rule-strategy reports now also expose:

- `provenance_resolution = explicit | normalized_legacy | unresolved`

That keeps compatibility honest:

- newly written rule-strategy artifacts carry explicit provenance fields
- older known variants may still summarize as `normalized_legacy`
- unknown or partial provenance remains `unresolved` and fails strict compatibility where formula-family truth is required
### 5. The bridge now enforces rule-strategy semantics instead of assuming them

The rule-strategy prediction path still reuses `prediction_artifact`, but the semantics are now explicit and enforced.

Prediction outputs now carry:

- `prediction_source_family = rule_strategy`
- `score_semantics = ordinal_rank_long_only`
- `decision_ts`
- `decision_clock = market_calendar_month_end_close`
- `rule_strategy_variant`

For the gated variant, prediction outputs also carry:

- `regime__benchmark_trend_gate`
- `regime_gate_semantics = benchmark_trend_binary_long_only`
- `gate_benchmark_symbol = SPY`
- `gate_rule = month_end_close_gt_10m_sma`

Simulation read-time compatibility checks now require:

- `prediction_source_family = rule_strategy` or legacy `rule_baseline`
- `score_semantics = ordinal_rank_long_only`
- matching `rule_strategy_variant`
- `rank__momentum_score`
- for gated artifacts, matching regime-gate semantics plus internally consistent gate values within each `decision_ts`
- matching price-basis truth
- matching temporal-evaluation truth

That keeps both strategy variants from being misread as a regression path.

### 5. Provisional and promotion truth now travel with artifacts and reports

The repo now stamps truth tags through prediction artifacts, simulation runs, and report rows.

Relevant tags now include:

- `price_basis_truth = raw_only_provisional | split_adjusted_verified`
- `temporal_evaluation_mode = full_history_single_stream_non_walk_forward | rolling_walk_forward_36m_train_12m_test_1m`
- `decision_clock = market_calendar_month_end_close`
- classification registry provenance fields

That means the ugly truths are attached to outputs, not just buried in docs.

### 6. Promotion-mode reporting and regime reporting exist without pretending costs are solved

The repo now exposes fold-aware reporting surfaces:

- `rule_strategy_walk_forward_summary`
- `rule_strategy_fold_metrics`
- `rule_strategy_promotion_summary`
- `rule_strategy_regime_summary`

The existing strategy reports were widened to emit variant-aware rows where appropriate:

- `rule_strategy_rebalance_summary`
- `rule_strategy_turnover_summary`
- `rule_strategy_benchmark_comparison`
- `rule_strategy_cost_sensitivity`

Legacy baseline report names remain as compatibility aliases filtered to `momentum_baseline_v1`.

The regime report now makes gate transitions explicit instead of reconstructing them later:

- `prior_regime__benchmark_trend_gate`
- `regime_transition`
- `cash_only_state`
- benchmark and strategy price-basis truth carried side by side

Cost posture remains explicit:

- cost sensitivity is still a reporting overlay
- it is not proof that realistic simulation-time cost application is solved

## Review Check

This slice stays inside the backtesting/calculator blueprint lane and keeps the major truth gates visible.

It does not:

- widen into regime gating, reversal, or pairs work
- invent a second artifact family for rule baselines
- claim that ambiguous vendor `adj_close` semantics are promotion-ready
- silently downgrade promotion requests into provisional runs
- claim that ticker-keyed registry v1 is historically perfect
- claim that reporting overlays mean simulation cost realism is complete

## Validation Checked

- `python3 -m compileall app tests`
- `./.venv/bin/pytest -q tests/backtesting/test_rule_baseline.py`
- `./.venv/bin/pytest -q tests/predictions/test_predictions_phase_06.py`
- `./.venv/bin/pytest -q tests/simulation/test_simulation_phase_07.py`
- `./.venv/bin/pytest -q tests/lineage/test_phase_08_lineage_and_registry.py`
- `./.venv/bin/pytest -q tests/test_duckdb_reports.py`
- `./.venv/bin/pytest -q tests/test_main.py`
- `./.venv/bin/pytest -q tests/test_market_snapshots.py`
- `./.venv/bin/pytest -q tests/market_data/test_inspection.py tests/market_data/test_market_history_slice.py`

## Missing Tests Or Validation

- the canonical wiki momentum, methodology, and implementation-playbook pages were not readable from this environment during planning
- exact external source verification for the momentum recipe and promotion canon is therefore still blocked here

## Risks Still Worth Watching

- ticker-keyed registry v1 is useful but not historical-identity perfect, so symbol lifecycle edge cases remain a future hardening area
- promotion mode is intentionally unavailable on raw-only or semantically ambiguous adjusted parents
- the cost layer is still diagnostic/reporting-oriented, not a mature fill-time execution-cost engine
- upstream liquid-core truth still depends on the quality of the registry and the underlying market-data parent

## Current Decision

- active review for the hardened monthly momentum rule baseline
- implementation is real and test-backed
- review remains open because promotion truth is conditional and external canon verification is still blocked from this environment

This active review means:

- the baseline now has registry-backed universe provenance
- the baseline now has a real walk-forward promotion mode
- adjusted-price support is semantically gated instead of hand-waved
- truth tags now travel with artifacts, simulations, and reports

It does not mean:

- every market-data parent is promotion-eligible
- the ticker-keyed registry is historically perfect
- the exact external momentum canon has been source-verified here
- realistic simulation-time cost application is already solved
