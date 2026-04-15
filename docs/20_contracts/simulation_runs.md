- status: active
- canonical_for: simulation_runs_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Contract: Simulation Runs

## Purpose

The simulation layer executes deterministic portfolio and execution replay against scored prediction artifacts, applies explicit action, sizing, fill, fee, and valuation rules, and materializes durable evaluation outputs without reusing model code as a decision engine.

Simulation is downstream of prediction generation.

Its job is to answer:

- what decisions would have been taken from these prediction rows
- how those decisions would have translated into orders, fills, positions, cash, and equity
- what resulting performance and risk metrics would have been observed under declared assumptions

## Non-Goals

The simulation layer does not:
- build features
- build labels
- build datasets
- train models
- generate predictions
- refit calibrators, transforms, or models
- infer unstated execution assumptions
- perform live order routing or broker integration
- reinterpret fold membership, split semantics, or deployability semantics outside the declared contracts

## Artifact Name

`simulation_run`

## Artifact Identity And Runtime Boundary

`simulation_run` is an execution-scoped durable run record, not a deterministic data artifact.

Equivalent reruns with the same:
- `prediction_artifact_id`
- `simulation_spec_id`
- selected prediction rows
- resolved replay source
- durable simulation payloads

may reproduce the same durable row payloads and `content_hash` under the declared determinism mode, but they must still receive distinct `simulation_run_id` values.

Runtime audit metadata must not influence `content_hash`.

## Parent Artifacts And Definition Objects

A simulation run is derived from exactly:
- one `prediction_artifact`
- one `simulation_spec`

V1 market replay data is resolved from the upstream lineage of the parent `prediction_artifact`.

That lineage must resolve to exactly one compatible `canonical_bar_set` through the scoring dataset lineage.

The simulation run must persist the resolved `canonical_bar_set_id` in its manifest as denormalized lineage metadata, even though the direct typed parent remains `prediction_artifact_id`.

If the required upstream market-data lineage cannot be resolved deterministically, the run must fail.

## Simulation Spec Responsibilities

`simulation_spec` must declare:
- input row selector
- required prediction columns
- fold-handling mode
- capital reset policy
- action-timing and latency policy
- decision rule family
- ranking and tie-break rules, if applicable
- portfolio construction and sizing policy
- cash, leverage, borrow, and shorting rules
- exposure and risk constraints
- order model
- fill model
- fee, slippage, borrow, and carry models
- mark-to-market price policy
- missing-market-data policy
- forced liquidation and end-of-run close policy
- metric and report set
- determinism mode

The simulation layer executes the spec.

It does not invent missing decision rules, pricing assumptions, accounting conventions, or fold-handling behavior.

## Prediction Consumption Contract

The simulation layer consumes rows from the parent `prediction_artifact` exactly as materialized.

The selected prediction-row identity surface must preserve:
- `observation_id`
- `fold_id`
- `split_name`
- `ticker`
- `timeframe`
- `as_of_ts`
- `prediction_available_ts`

Simulation input selection operates over emitted prediction rows, not over the parent dataset directly.

Prediction-originated decisions may use only:
- prediction output columns declared by `simulation_spec`
- control columns from the prediction artifact
- upstream market data permitted by the actionability rules

The simulation layer must not:
- load or execute raw model code to regenerate predictions
- use label columns as execution inputs
- recompute fold or split membership
- alter prediction rows in place

Rows excluded by the simulation input selector must be counted in run metadata with explicit reasons.

Any selected prediction row that will be used for action replay must have non-null `prediction_available_ts`.

## Fold-Handling Contract

Fold handling is governed by `simulation_spec`.

Supported families may include:
- `independent_by_fold`
- `stitched_chronological`
- `single_fold_only`

In `independent_by_fold` mode:
- portfolio state, cash, and positions are reset per fold as declared by spec
- summary metrics may be reported per fold and optionally aggregated later

In `stitched_chronological` mode:
- selected prediction rows across folds are merged in deterministic event order
- the spec must declare how timestamp collisions and simultaneous candidates are resolved
- capital carry behavior across fold boundaries must be explicit

In `single_fold_only` mode:
- exactly one fold is eligible
- if more than one fold is selected, the run must fail

Fold and split metadata are inherited from the parent prediction artifact and must not be recomputed.

## Market Replay And Actionability Contract

V1 replay prices come from the single upstream `canonical_bar_set` implied by prediction-artifact lineage.

The simulation layer must use only that resolved market-data source for:
- fill evaluation
- mark-to-market valuation
- end-of-run liquidation logic
- any deterministic price-trigger rule declared by the simulation spec

Each selected prediction row has an availability anchor:
- `decision_ts = prediction_available_ts`

The simulation spec must define how to derive:
- `first_actionable_ts`

No order, fill, or position change caused by a prediction-originated decision may use market data earlier than `first_actionable_ts`.

If same-bar action is requested, the simulation spec must require deployability conditions strong enough to prove that the prediction would have been available before the relevant replay price event.

If that cannot be established deterministically from the selected prediction row and declared policy, the run must fail.

Missing replay bars must be handled only according to the declared `missing_market_data_policy`. They must not be silently skipped, synthesized, forward-filled, or backfilled unless the spec explicitly defines that behavior.

## Decision, Order, And Fill Contract

A simulation run must preserve the difference between:
- prediction-originated decisions
- generated orders
- realized fills
- resulting trades, positions, and portfolio state

The layer must not collapse those stages into one opaque output.

### Decision stage

A decision record represents the outcome of applying the simulation decision rule to an eligible prediction row or to an explicit lifecycle rule.

Each decision record must declare:
- origin type
- origin reference
- `observation_id`, `fold_id`, and `split_name` for prediction-originated decisions
- `decision_ts`
- `first_actionable_ts`
- intended side or action
- intended size or target exposure
- rejection or suppression reason, if no order is emitted

Prediction-originated decisions must reference the scored prediction-row key:

`(observation_id, fold_id, split_name)`

Lifecycle decisions not triggered by a new prediction row, such as forced liquidation or end-of-run close, must use an explicit non-prediction origin type.

### Order stage

An order record represents an actionable portfolio instruction emitted by the simulation policy.

Order emission must respect:
- capital rules
- leverage rules
- exposure limits
- tradability constraints
- deterministic ranking and tie-break rules

Orders rejected by constraints must be logged explicitly. They must not disappear silently.

### Fill stage

A fill record represents an executed order outcome under the declared fill model and replay prices.

Fill logic must be deterministic under the declared determinism mode.

If the chosen fill model cannot be resolved from declared replay data and simulation policy, the run must fail rather than invent behavior.

## Required Outputs

### Simulation Run Record

A `simulation_run` must materialize:
- run metadata
- summary metrics
- references to durable payload components

### Durable Payload Components

A simulation run must materialize durable payload components sufficient to audit and recompute summary outcomes, including:

- `decision_log`
- `order_log`
- `fill_log`
- `trade_ledger`
- `position_timeseries`
- `portfolio_timeseries`
- `summary_metrics`

These payload components are part of the simulation-run payload and do not receive separate top-level typed IDs in V1.

## Required Semantic Manifest Fields

The execution-scoped semantic manifest for `simulation_run` must include:
- `simulation_run_id`
- `prediction_artifact_id`
- `prediction_run_id`
- `model_artifact_id`
- `training_run_id`
- `dataset_build_id`
- `simulation_spec_id`
- `simulation_spec_version`
- `canonical_bar_set_id`
- `input_row_selector`
- `fold_handling_mode`
- `capital_reset_policy`
- `prediction_column_list`
- `action_timing_policy`
- `decision_rule_family`
- `sizing_policy`
- `order_model`
- `fill_model`
- `fee_model`
- `slippage_model`
- `mark_price_policy`
- `missing_market_data_policy`
- `determinism_mode`
- `portfolio_base_currency`
- `initial_capital`
- `leverage_policy`
- `shorting_policy`
- `row_count_input`
- `row_count_selected`
- `row_count_selected_by_fold_and_split`
- `excluded_row_count_total`
- `excluded_row_count_by_reason`
- `decision_count_total`
- `order_count_total`
- `rejected_order_count_total`
- `fill_count_total`
- `trade_count_total`
- `portfolio_start_ts`
- `portfolio_end_ts`
- `content_hash`

For current `rule_strategy` runs, the manifest must also preserve:

- `momentum_formula_family`
- `gate_formula_family`
- `cost_application_truth`

Reports and read-time summaries must surface whether those semantics were:

- `explicit`
- `normalized_legacy`
- `unresolved`

Legacy normalization is allowed only for known registry-backed current variants and only when the whole required research field set is absent. Partial or unknown provenance remains unresolved and must fail strict compatibility where formula-family truth is required.

`content_hash` must be computed from a deterministic canonical serialization of durable payload components plus deterministic manifest inputs.

## Optional Runtime Audit Metadata

If stored, the following are runtime audit fields and are non-canonical:
- `code_version`
- `environment_reference`
- `run_started_at`
- `run_completed_at`
- materialization paths or storage references

These fields support traceability but must not change `content_hash`.

## Metric Contract

Summary metrics must be derived from durable simulation payloads, not from ad hoc side calculations.

At minimum, metric storage must support:
- total return
- drawdown-related metrics
- trade-level metrics
- exposure-related metrics
- turnover or activity metrics
- any additional metrics declared by `simulation_spec`

Metrics segmented by fold or split must be inherited from the parent prediction artifact and the selected fold-handling mode rather than recomputed by ad hoc grouping logic.

## Ordering And Determinism Rules

Within a simulation run, event processing order must be deterministic.

Where multiple eligible prediction rows compete at the same decision timestamp, the simulation spec must define deterministic ranking and tie-break behavior.

Where multiple orders interact with constrained capital or exposure at the same timestamp, processing order must be deterministic and auditable.

If event ordering depends on prediction-row timing, `prediction_available_ts` is the governing prediction-side timestamp, not `as_of_ts`.

If `determinism_mode = strict`, reruns with the same parents, selected prediction rows, spec, replay source, and code version must reproduce the same durable payloads and `content_hash`, subject to exact serialization stability, even though `simulation_run_id` differs across reruns.

If `determinism_mode = best_effort`, full lineage and explicit assumptions are still required, but exact bitwise equality is not guaranteed.

## Invariants

- simulation consumes `prediction_artifact`, not model code
- upstream replay prices come only from the resolved `canonical_bar_set_id`
- no selected prediction row with null `prediction_available_ts` is acted upon
- no prediction-originated action uses market data earlier than `first_actionable_ts`
- fold and split metadata are inherited, not recomputed
- label columns are not used as execution inputs
- every prediction-originated decision remains traceable to `(observation_id, fold_id, split_name)`
- every emitted order and fill is traceable to an explicit decision origin
- capital, cash, position, and equity updates follow declared accounting rules only
- rejected or suppressed decisions are logged explicitly
- missing replay data is handled only by the declared policy
- summary metrics are reproducible from durable logs and timeseries
- run outputs are queryable without loading model binaries
- the same parents, selected prediction rows, spec, and replay source reproduce the same durable payloads and `content_hash` under the declared determinism mode, even though `simulation_run_id` differs across reruns

## Failure Conditions

The run must fail, not silently coerce, when:
- required prediction columns are missing
- required input control columns are missing
- selected rows are incompatible with the declared fold-handling mode
- any selected prediction row needed for action replay has null `prediction_available_ts`
- the parent prediction artifact lineage cannot resolve a unique compatible `canonical_bar_set`
- the simulation spec is incomplete or ambiguous
- same-bar action is requested without enforceable deployability conditions
- required replay bars are missing and policy is `fail`
- ranking, sizing, or fill behavior cannot be resolved deterministically
- the semantic manifest cannot be generated deterministically

Constraint-triggered non-fills or order suppressions are not run failures if they are explicitly declared behaviors and recorded in the logs.

## Retrieval Expectations

- retrieval is keyed by `simulation_run_id`
- summary metrics are retrievable without scanning all payload rows
- `decision_log`, `order_log`, `fill_log`, `trade_ledger`, `position_timeseries`, and `portfolio_timeseries` are retrievable independently
- decision and fill records are joinable back to prediction lineage through `(observation_id, fold_id, split_name)` or explicit origin references
- upstream market-data lineage is visible through denormalized metadata without requiring a full graph walk
- no payload retrieval requires loading model binaries

## Test Targets

- lineage to `prediction_artifact`, `training_run`, and resolved `canonical_bar_set`
- input row selector correctness against emitted prediction rows
- `prediction_available_ts` enforcement
- fold-handling mode enforcement
- first-actionable-timestamp enforcement
- ranking and tie-break determinism under constrained capital
- fill-model correctness on fixed fixtures
- fee, slippage, borrow, and carry application correctness
- missing-market-data policy behavior
- cash, position, and equity accounting consistency
- deterministic summary-metric reproduction from durable payloads
- absence of direct model-code dependency during simulation

## Open Dependencies

This contract depends on final definitions from:
- `docs/20_contracts/prediction_artifacts.md`
- `docs/20_contracts/simulation_spec.md`
- `docs/20_contracts/canonical_bars.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
