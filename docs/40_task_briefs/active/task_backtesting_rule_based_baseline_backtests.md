- status: active
- canonical_for: backtesting_rule_based_baseline_backtests_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task: Backtesting - Rule-Based Baseline Backtests

## Objective

Create the decision-complete Builder packet for the first rule-based backtesting slice on the existing `rudedude` evaluation harness.

The bounded future implementation outcome is:

- one first rule-based baseline family under `app/backtesting/`
- one honest bridge into the current prediction/simulation harness
- one first long-only monthly equal-weight baseline evaluated against `SPY`
- one first reporting surface for turnover and cost sensitivity through `duckdb-report`

This packet does not activate code by itself.

It defines the exact first code-bearing baseline slice so Builder Dex can implement without inventing bridge semantics, benchmark semantics, or rebalance behavior ad hoc.

## Why This Task Exists

The repo now has the first truthful reporting boundary for backtesting inputs:

- parent-truth reporting
- latest-holdout window-manifest reporting
- daily universe eligibility and exclusion reporting
- coverage-incident reporting
- snapshot status reporting
- provisional cost scaffolding

What is still missing is the next control packet that turns those trust surfaces into one explicit first baseline.

That gap matters because current repo reality still has three places where silent invention would be dangerous:

- `app/backtesting/runner.py` is still the generic ML-style import -> feature -> label -> dataset -> train -> predict -> simulate path
- current prediction and simulation contracts are written around scored-row artifacts and explicit replay semantics, not an independent rule-engine artifact family
- the canonical wiki momentum lane is not readable from this environment right now, so exact recipe details must be blocked explicitly rather than improvised from memory

This packet exists to stop the first rule-based baseline from becoming “figure it out later” with nicer wording.

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- active review: [../../60_reviews/active/review_post_phase_hardening_single_machine_ml_workflow.md](../../60_reviews/active/review_post_phase_hardening_single_machine_ml_workflow.md)
- related program packet: [task_post_phase_hardening_massive_backtesting_program_v1.md](task_post_phase_hardening_massive_backtesting_program_v1.md)
- prerequisite slice-1 task brief: [task_backtesting_data_validation_and_reporting.md](task_backtesting_data_validation_and_reporting.md)
- prerequisite slice-1 review: [../../60_reviews/active/review_backtesting_data_validation_and_reporting.md](../../60_reviews/active/review_backtesting_data_validation_and_reporting.md)
- matching review: [../../60_reviews/active/review_backtesting_rule_based_baseline_backtests.md](../../60_reviews/active/review_backtesting_rule_based_baseline_backtests.md)
- related question packet: none

## Task Class

- dominant class: docs-only control-packet drafting
- intended downstream slice class: code-bearing
- allowed secondary work in this packet: repo discovery-doc synchronization only

## Designated Owner

- primary owner: `Builder Dex`
- supporting role: `Planner Dex`

## Required Handoff Artifacts

- one repo-side `Task Brief`
- one repo-side live `Review`
- future Builder output: `Implementation Result`

No `Curated Source Pack` or `Librarian Improvement Log` is required in this packet.

## Scope

### In Scope

1. define the exact first rule-based baseline posture on the current repo harness
2. lock the bridge semantics from rule scores into the current prediction/simulation boundary
3. lock the first baseline timing, basket-underfill behavior, and benchmark semantics
4. name the exact minimal contract-pressure blockers instead of leaving them implicit
5. name the concrete repo files and tests the future Builder slice should touch first
6. synchronize repo discovery docs so this packet and review are real repo paths instead of placeholder names

### Out Of Scope

- implementing the baseline under `app/` or `tests/`
- regime-gated momentum, reversal, or pairs strategies
- ML strategy backtests
- a new first-class `strategy_spec`
- a second opaque rule-engine artifact family
- changing current phase control in `current_phase.md`
- pretending exact momentum formula details are source-verified when the canonical wiki lane is unreadable here

## Canonical Inputs

- [../../../current_phase.md](../../../current_phase.md)
- [../../doc_index.md](../../doc_index.md)
- [../../10_architecture/repo_skeleton_roadmap_view.md](../../10_architecture/repo_skeleton_roadmap_view.md)
- [../../10_architecture/project_shape_doctrine.md](../../10_architecture/project_shape_doctrine.md)
- [../../10_architecture/strategy_calculator_blueprint.md](../../10_architecture/strategy_calculator_blueprint.md)
- [task_post_phase_hardening_massive_backtesting_program_v1.md](task_post_phase_hardening_massive_backtesting_program_v1.md)
- [task_backtesting_data_validation_and_reporting.md](task_backtesting_data_validation_and_reporting.md)
- [../../60_reviews/active/review_backtesting_data_validation_and_reporting.md](../../60_reviews/active/review_backtesting_data_validation_and_reporting.md)
- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)
- `app/backtesting/runner.py`
- `app/simulation/simulation_spec.py`
- `app/simulation/materialize.py`
- canonical wiki momentum dossier path: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/strategy_dossier_momentum.md`
- canonical wiki methodology path: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/methodology_and_promotion_gates.md`
- canonical wiki implementation playbook path: `/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/implementation_playbook.md`

## First Baseline Posture

The first baseline is locked as:

- strategy family: `intermediate-horizon cross-sectional momentum`
- side posture: `long_only`
- sizing posture: `equal_weight`
- rebalance posture: `monthly`
- benchmark: `SPY`

The first baseline is not allowed to expand in this slice into:

- long-short posture
- rank-weighting
- weekly rebalance
- regime overlay
- second family comparison inside the same implementation slice

### Basket Underfill Rule

If the configured basket target has fewer eligible names than the target count on a rebalance date:

- equal-weight the eligible names that are actually available
- do not fail the rebalance
- do not carry stale prior names merely to preserve basket size
- if the eligible count is zero, hold cash until the next scheduled rebalance/actionability point

Equal-weight means the full investable sleeve for the baseline is distributed across the available eligible names on that rebalance date.

## Repo-Reality Findings This Packet Must Respect

### Slice-1 trust boundary remains the gate

The future baseline slice must use the slice-1 reporting boundary as its trusted input gate:

- adjusted-price truth is still explicit
- walk-forward truth is still explicit
- daily universe eligibility is now explicit
- current cost surfaces are still diagnostic/reporting-first

The future baseline slice must not bypass those surfaces.

### Current timing truth is concrete

Current repo replay semantics are not vague:

- `prediction_available_ts = as_of_ts`
- the default simulation path is `next_bar_open`
- current fill behavior uses `market_next_bar_open` and `full_fill_next_bar_open`
- current position marking uses `close`

Therefore the first baseline packet must state timing honestly:

- signal snapshot is taken from the final trading day close of each calendar month
- first actionability is the next repo-supported actionability surface
- in current repo truth, that means the next bar open

The packet must not promise next-close execution or any unsupported fill convention.

### Benchmark semantics must match actionability semantics

The first baseline comparison benchmark is `SPY`, but the comparison must use the same actionability convention as the strategy baseline.

That means:

- no close-to-close benchmark comparison against a next-bar-open strategy baseline
- the `SPY` baseline comparison must anchor from the same first actionable next-bar-open point
- benchmark reporting must use the same valuation convention as the strategy comparison surface

### Current bridge is not already solved

Current contracts and code are built around:

- `prediction_artifact` as a scored-row output
- `simulation_run` as a replay consumer of scored prediction rows

The future baseline slice may reuse that bridge, but it must not pretend rule scores already mean the same thing as `pred__forward_return_5`.

## Bridge Semantics The Future Builder Slice Must Use

The future rule-based slice must emit one explicit ranking-score column:

- `rank__momentum_score`

That score must mean:

- higher value = stronger long-only cross-sectional desirability at the rebalance decision point

It must explicitly not mean:

- expected return
- signed directional regression output
- target weight
- execution instruction by itself

The bridge must also carry one explicit semantic tag:

- `score_semantics = ordinal_rank_long_only`

That tag must live in the governing spec or artifact-manifest layer so downstream consumers cannot reasonably mistake `rank__momentum_score` for regression-style meaning.

## Exact Minimal Contract-Pressure Blockers

The packet must not hand-wave contract pressure.

Only these minimal blockers are allowed:

### Blocker A

Extend `prediction_spec` and the prediction-artifact manifest surface to carry an explicit score-semantics field such as:

- `score_semantics = ordinal_rank_long_only`

for ranking-score outputs like:

- `rank__momentum_score`

### Blocker B

Extend `simulation_spec` to permit one ranked-basket decision-rule family for the first baseline, equivalent in meaning to:

- monthly top-N long-only basket construction
- equal-weight sizing across selected names
- next-bar-open replay under current repo truth

Anything broader than those two touches is out of scope for the first baseline slice.

## Wiki-Blocked Versus Repo-Truth Sections

This packet must distinguish clearly between what is decision-complete from repo truth and what is blocked on canonical source verification.

### Repo-truth sections that must be complete even if the wiki lane is unavailable

- first baseline posture
- basket-underfill rule
- timing truth
- benchmark semantics
- bridge semantics
- semantic tag requirement
- exact minimal contract-pressure blockers
- file-touch areas
- required tests and acceptance checks

### Canonical-source sections that are blocked if the wiki lane is unavailable

- exact momentum formula details
- exact momentum lookback and skip definition
- exact basket target count if canon governs it
- exact promotion and robustness thresholds from methodology canon

If those wiki files are unreadable during implementation planning, Builder must still be able to proceed on repo-truth sections while recording the blocked canon details explicitly.

## Semantic-Entry Versus Materialization-Provenance Impact

### Semantic-entry surfaces touched

- none intended in this packet

### Materialization-provenance surfaces touched

- this task brief
- the matching live review
- repo discovery-doc references that make this packet discoverable

### Rule

This packet may define the next implementation slice.

It is not allowed to smuggle new artifact semantics, new simulation meanings, or new source-of-truth docs into the repo without explicit contract changes in the downstream Builder slice.

## Contracts Touched

- [../../20_contracts/prediction_spec.md](../../20_contracts/prediction_spec.md)
  - rely only in this packet
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
  - rely only in this packet
- [../../20_contracts/simulation_spec.md](../../20_contracts/simulation_spec.md)
  - rely only in this packet
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)
  - rely only in this packet

The future Builder slice may touch those contracts only if Blocker A or Blocker B is triggered.

## Architecture Touched

- [../../10_architecture/repo_skeleton_roadmap_view.md](../../10_architecture/repo_skeleton_roadmap_view.md)
  - clarify planning state and canonical filenames only
- [../../10_architecture/project_shape_doctrine.md](../../10_architecture/project_shape_doctrine.md)
  - rely only
- [../../10_architecture/strategy_calculator_blueprint.md](../../10_architecture/strategy_calculator_blueprint.md)
  - rely only

## Files Expected To Change

For this packet-drafting slice:

- this task brief
- [../../60_reviews/active/review_backtesting_rule_based_baseline_backtests.md](../../60_reviews/active/review_backtesting_rule_based_baseline_backtests.md)
- [../../10_architecture/repo_skeleton_roadmap_view.md](../../10_architecture/repo_skeleton_roadmap_view.md)
- [../../doc_index.md](../../doc_index.md)

For the future Builder implementation slice:

- `app/backtesting/`
- `app/predictions/` only if the rule-score bridge needs a new prediction-spec path
- `app/simulation/`
- `app/duckdb_support/`
- `app/cli/`
- `tests/backtesting/`
- `tests/simulation/`
- `tests/test_duckdb_reports.py`
- `tests/test_main.py`

## Files Not Expected To Change

For this packet-drafting slice:

- `app/`
- `tests/`
- `scripts/`
- `current_phase.md`
- contract docs under `docs/20_contracts/`

## Constraints

- keep `post-phase hardening: single-machine ml data prep` as the active implementation slice
- no new `strategy_spec` in this slice
- no second opaque rule-engine artifact family in this slice
- no duplicate copy of the wiki momentum dossier inside the repo
- repo-relative links only for repo-local docs
- turnover and cost-sensitivity surfaces named in this packet are reporting surfaces, not proof that realistic cost application in simulation is fully solved beyond current repo truth
- the packet must keep humility visible about:
  - adjusted-price fidelity still possibly being `raw_only_blocked`
  - walk-forward still being `runtime_latest_holdout_only`
  - default classification overlay still not being truly liquid-core-ready without metadata or overrides

## Validation Required

- verify that the repo task brief and matching review both exist
- verify that `repo_skeleton_roadmap_view.md` points to the canonical slice-2 task and review filenames
- verify that `doc_index.md` points to the new slice-2 task brief
- verify that the new task brief explicitly names:
  - `long_only`
  - `equal_weight`
  - `monthly`
  - `SPY`
  - basket underfill = weight available
  - `next_bar_open`
  - `rank__momentum_score`
  - `score_semantics = ordinal_rank_long_only`
  - Blocker A
  - Blocker B
- run `python scripts/validate_docs.py`

## Risks

- leaving the first baseline broad enough that Builder still has to choose posture and benchmark ad hoc
- allowing the bridge to reuse `prediction_artifact` without explicit score semantics
- quietly comparing a next-bar-open baseline to a mismatched close-based benchmark
- overclaiming turnover or cost reporting as proof that realistic cost application is already solved
- pretending exact momentum recipe details are source-verified when the canonical wiki lane is unavailable

## Deliverables

1. one repo-side control packet for `rule_based_baseline_backtests`
2. one matching live review for the slice-2 packet
3. one synchronized roadmap view using the canonical task/review filenames
4. one synchronized doc index entry that points to the real slice-2 packet
5. one explicit blocker boundary separating repo-truth decisions from wiki-canon recipe details

## Done Means

This task is done only when:

- the repo contains this task brief and the matching live review
- discovery docs point to real slice-2 packet paths instead of phantom names
- the first baseline posture is explicit enough that Builder does not choose side, weighting, cadence, benchmark, or underfill behavior ad hoc
- the bridge semantics are explicit enough that `rank__momentum_score` cannot be mistaken for regression-style meaning
- exact minimal contract-pressure blockers are named precisely
- the packet still records that exact momentum formula and promotion details remain blocked on canonical wiki source verification if the wiki lane is unreadable
