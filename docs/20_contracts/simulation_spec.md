- status: active
- canonical_for: simulation_spec_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Contract: Simulation Spec

## Purpose

`simulation_spec` is the deterministic definition object that governs how a `simulation_run` turns a `prediction_artifact` plus lineage-resolved replay market data into durable evaluation outputs.

It defines the semantics of:

- which prediction rows are eligible for replay
- how prediction outputs become decisions
- when those decisions become actionable
- how orders, fills, costs, positions, cash, and equity are computed
- which metrics and audit outputs must be produced

The spec exists so simulation behavior is a reusable, versioned, reviewable definition rather than an ad hoc block of runtime code.

## Non-Goals

`simulation_spec` does not:

- identify a specific `prediction_artifact`
- identify a specific `canonical_bar_set`
- create or mutate predictions
- fit models, calibrators, or transforms
- define broker integration or live routing behavior
- replace the `simulation_run` execution record
- replace the `simulation_run` payload contract

Those concerns belong to parent artifacts, runtime records, or downstream operational systems.

## Definition Object Name

`simulation_spec`

## Role In Lineage

`simulation_spec` is a deterministic definition/config object.

It is a direct parent of:

- `simulation_run`

Equivalent semantic payloads must reproduce the same `simulation_spec_id` under the typed-ID contract.

## What The Spec Must Declare

A valid `simulation_spec` must declare all behavior needed to run a simulation without inventing silent defaults.

At minimum it must define the following.

### 1. Input selection

- the prediction-row eligibility rule
- the allowed `split_name` values, if restricted
- the fold-handling mode
- whether capital and portfolio state reset across folds

### 2. Prediction interpretation

- required prediction output columns
- the interpretation family for those outputs, such as:
  - threshold-based directional signal
  - top-k or ranked selection
  - target exposure or target weight
  - regression-score mapping
  - other deterministic action rule
- any threshold values or ranking cutoffs
- tie-break rules for equal-ranked candidates

### 3. Action timing

- how `decision_ts` is interpreted
- how `first_actionable_ts` is derived from the prediction row and replay market data
- whether same-bar action is allowed
- any latency, delay, or cooldown policy

### 4. Portfolio construction and sizing

- capital base and currency assumptions
- sizing rule family
- cash usage rules
- leverage rules
- shorting policy
- borrow availability and borrow-cost assumptions, if shorting is allowed
- concentration and exposure limits
- max positions, max gross exposure, max net exposure, or equivalent controls

### 5. Order generation

- order model family
- order validity horizon or expiration rule, if applicable
- order sizing rounding rules
- rejection rules for infeasible orders

### 6. Fill behavior

- fill model family
- allowed replay price sources
- partial-fill policy, if any
- deterministic resolution rule when multiple orders compete at the same timestamp

### 7. Cost and carry behavior

- fee model
- slippage model
- borrow model
- carry or financing model, if applicable

### 8. Valuation and lifecycle behavior

- mark-to-market price policy
- missing-market-data policy
- forced liquidation rules
- end-of-run close policy
- corporate-action handling assumption if the replay source requires one

### 9. Output and evaluation requirements

- required summary metrics
- any segmented reporting requirements, such as by fold or split
- required durable payload components if stricter than the base `simulation_run` contract

### 10. Reproducibility requirements

- `determinism_mode`
- canonical rounding and tie-break rules where numeric ambiguity is possible

## Fold-Handling Contract

`simulation_spec` must declare how folds are handled.

Supported families may include:

- `independent_by_fold`
- `stitched_chronological`
- `single_fold_only`

If a stitched or pooled mode is allowed, the spec must declare:

- which split memberships are eligible to be stitched
- whether capital carries continuously across fold boundaries
- how timestamp collisions across folds are resolved deterministically

If fold behavior is not fully declared, the simulation is invalid.

## Actionability Contract

The spec must make action timing unambiguous.

If it allows same-bar action, it must also declare the deployability condition required to make that valid.

If same-bar action is requested but the deployability condition cannot be enforced deterministically from parent metadata and replay rules, the `simulation_run` must fail.

The spec must never rely on an implicit assumption that predictions are tradable immediately.

## Replay Market Data Contract

`simulation_spec` does not choose an arbitrary replay source.

It must assume that the `simulation_run` will resolve replay prices from the lineage of the parent `prediction_artifact`, typically through the scoring dataset back to one compatible `canonical_bar_set`.

The spec may further restrict:

- which bar fields are valid for fills
- which bar fields are valid for marking positions
- what to do when required replay bars are missing

It must not require data outside the declared replay source unless the architecture later introduces an explicit compatible parent artifact for that purpose.

## Required Canonical Fields

At minimum, the canonical semantic payload for `simulation_spec` must include:

- `simulation_spec_version`
- `input_row_selector`
- `required_prediction_columns`
- `fold_handling_mode`
- `capital_reset_policy`
- `decision_rule_family`
- `decision_rule_parameters`
- `action_timing_policy`
- `same_bar_action_policy`
- `latency_policy`
- `sizing_policy`
- `risk_constraint_set`
- `order_model`
- `fill_model`
- `fee_model`
- `slippage_model`
- `borrow_model` or `none`
- `mark_price_policy`
- `missing_market_data_policy`
- `forced_liquidation_policy`
- `end_of_run_close_policy`
- `metric_list`
- `determinism_mode`

The spec may include additional fields, but it must not leave any material decision behavior to hidden runtime defaults.

## Rule-Strategy Provenance Extension

For current `rule_strategy` simulation specs, research-backed semantics are explicit compatibility surfaces.

The code semantic authority for current variant mappings is `app/rule_strategy_registry.py`.

Current rule-strategy simulation specs must carry:

- `momentum_formula_family`
- `gate_formula_family`
- `cost_application_truth`

Current frozen values are:

- `momentum_formula_family = 12_1_skip_1m`
- `gate_formula_family = none | spy_close_gt_sma10_month_sma`
- `cost_application_truth = diagnostic_post_simulation_overlay_only`

Rule-strategy compatibility must validate these semantics exactly for current known variants. Column presence alone is not sufficient.

## Compatibility Expectations

A `simulation_spec` is compatible with a `prediction_artifact` only if:

- all required prediction columns exist
- the prediction output family expected by the spec matches the artifact’s output semantics
- the artifact preserves the control columns required for replay and audit
- the artifact’s fold and split structure is compatible with the spec’s fold-handling rules
- the lineage can resolve a replay `canonical_bar_set` compatible with the spec’s pricing assumptions

If compatibility cannot be proven deterministically, the `simulation_run` must fail.

## Invariants

- the spec is sufficient to explain how eligible prediction rows become decisions
- the spec is sufficient to explain when those decisions become actionable
- the spec is sufficient to explain how orders, fills, positions, cash, and equity are computed
- no material replay assumption is left implicit
- same-bar action, if allowed, has an explicit deployability rule
- ranking and tie-break behavior are explicit wherever constrained capital or simultaneous candidates can produce ambiguity
- the same canonical semantic payload reproduces the same `simulation_spec_id`
- runtime timestamps, local file paths, or storage locations do not affect semantic identity

## Failure Conditions

A `simulation_spec` is invalid if:

- it does not declare how prediction outputs are interpreted
- it does not declare action timing clearly enough to derive `first_actionable_ts`
- it permits same-bar action without a valid deployability rule
- it uses unconstrained or ambiguous ranking behavior
- it leaves cost, fill, or mark-to-market behavior to hidden defaults
- it does not specify a deterministic missing-market-data policy
- it cannot be canonically serialized for deterministic identity

An invalid spec must not be used to create a `simulation_run`.

## Retrieval Expectations

The system must be able to retrieve a `simulation_spec` by `simulation_spec_id` and inspect, without executing simulation code:

- the decision rule family
- the action-timing policy
- the fold-handling mode
- the cost model choices
- the replay/mark price assumptions
- the determinism mode
- the required prediction-column set

## Test Targets

At minimum, tests should assert:

- canonical serialization stability for equivalent semantic payloads
- ID stability for equivalent specs
- ID change on semantic payload changes
- validation failure when required decision semantics are missing
- validation failure when same-bar action is allowed without deployability rules
- validation failure when required prediction columns are not declared
- deterministic ranking and tie-break behavior at the spec-definition level
- compatibility checking against representative prediction-artifact schemas

## Open Dependencies

This contract depends on final definitions from:

- `docs/20_contracts/prediction_artifacts.md`
- `docs/20_contracts/simulation_runs.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
- `docs/20_contracts/canonical_bars.md`
