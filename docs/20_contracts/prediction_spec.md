- status: active
- canonical_for: prediction_spec_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Contract: Prediction Spec

## Purpose

The `prediction_spec` is the deterministic definition object that governs how a `prediction_run` consumes a scored input artifact, resolves the permitted inference input columns, applies only the fitted inference stack captured by a compatible `model_artifact`, and emits row-level prediction outputs as a `prediction_artifact`.

It is the reusable semantic description of scoring behavior, not a record of one execution attempt.

## Non-Goals

The `prediction_spec` does not:

- train or refit models
- build features, labels, or datasets
- assign dataset splits
- mutate dataset row semantics
- define portfolio, order, or execution logic
- store wall-clock runtime facts
- store local filesystem paths
- define storage backend layout
- replace the `model_artifact` or `prediction_artifact` contracts

Runtime facts belong to `prediction_run`. Row-level scored outputs belong to `prediction_artifact`.

## Object Name

`prediction_spec`

## Identity Class

`prediction_spec` is a deterministic definition object.

If two prediction specs have identical canonical semantic payloads, they must have the same `prediction_spec_id`.

If any semantic scoring rule changes, a new `prediction_spec_id` must be produced.

Operational metadata such as local paths, run timestamps, storage locations, or mutable status fields must not affect identity.

## Consumed By

A prediction spec is consumed by:

- `prediction_run`

The governing lineage pattern is:

```text
(model_artifact + scoring input artifact + prediction_spec) -> prediction_run -> prediction_artifact
```

V1 scoring input artifact is:

- `dataset_build`

A prediction spec may be reused across many compatible model artifacts and compatible scoring datasets.

## Responsibilities

The prediction spec must define all semantic rules required to answer these questions deterministically:

1. which rows from the scoring input are eligible for scoring
2. which feature columns are allowed as inference inputs
3. how feature compatibility is validated against the parent `model_artifact`
4. which prediction outputs are emitted and what they mean
5. whether class ordering is required and how it is defined
6. whether any deterministic postprocessing is applied at scoring time
7. how missing inputs are handled
8. whether historical deployability constraints are enforced
9. what determinism guarantees are expected from scoring

If any of those questions cannot be answered deterministically from the spec plus the parent artifacts, the prediction run must fail.

## Required Definition Fields

At minimum, the spec must define:

- `prediction_spec_id`
- `prediction_spec_version`
- `input_artifact_type`
- `input_row_selector`
- `required_control_columns`
- `feature_resolution_policy`
- `feature_order_policy`
- `output_family_list`
- `output_column_list`
- `output_definitions`
- `class_ordering_policy` or `none`
- `postprocessing_policy`
- `missing_input_policy`
- `deployability_policy`
- `determinism_mode`
- `column_naming_policy`

Additional fields are allowed only if they change scoring semantics or are required to validate compatibility.

## Rule-Strategy Provenance Extension

For current `rule_strategy` prediction specs, research-backed semantics are explicit contract fields, not implementation accidents.

The code semantic authority for current variant-to-research mappings is `app/rule_strategy_registry.py`.

Current rule-strategy prediction specs must carry:

- `momentum_formula_family`
- `gate_formula_family`

Current frozen values are:

- `momentum_formula_family = 12_1_skip_1m`
- `gate_formula_family = none | spy_close_gt_sma10_month_sma`

These fields are required for current rule-strategy compatibility and downstream reporting.

Timing truth remains represented by existing fields:

- `decision_clock = market_calendar_month_end_close`
- `action_timing_policy = next_bar_open`

## Input Artifact Contract

V1 `input_artifact_type` must be:

- `dataset_build`

The prediction spec must define the required control columns expected from the scoring input.

For V1 dataset scoring, those must include:

- `observation_id`
- `fold_id`
- `split_name`
- `ticker`
- `timeframe`
- `as_of_ts`

If the scoring input does not provide the required control columns, the prediction run must fail.

The prediction spec must not silently reinterpret some other artifact type as a scoring input.

## Input Row Selector Contract

The prediction spec must define how candidate rows are selected from the scoring input before scoring.

Permitted V1 selector families may include:

- explicit split-name inclusion list
- explicit fold inclusion list
- deterministic conjunctions over control columns
- deterministic null-based eligibility checks on required feature columns
- explicit whole-dataset scoring

The input row selector must not:

- change split membership
- use future information not already encoded in the input row
- depend on wall-clock runtime context
- depend on hidden state outside the parent artifacts and declared spec

Excluded rows must be countable by explicit reason in `prediction_run` metadata.

## Feature Resolution Contract

The prediction spec must define how inference feature columns are resolved.

At minimum, it must state:

- whether the scoring input must match the parent model feature schema exactly
- whether a deterministic adapter rule is allowed
- whether feature order must match the model artifact exactly
- whether extra feature columns in the input may be ignored

V1 preferred policy is strict:

- resolve the explicit feature list from the parent `model_artifact`
- require the scoring input to expose those columns
- require deterministic feature ordering before scoring

The prediction spec must not rely on ambiguous rules such as “all useful columns” or “all numeric non-metadata columns.”

## Model Compatibility Contract

The prediction spec must define what it means for a scoring input to be compatible with the parent `model_artifact`.

At minimum, compatibility validation must cover:

- required feature column presence
- feature order requirements
- control-column presence
- class ordering requirements, if relevant
- availability of any fitted transform chain referenced by the model artifact
- compatibility of output semantics with the model role and objective family

If compatibility cannot be proven deterministically, the prediction run must fail.

## Output Definition Contract

Each emitted prediction column must have one explicit output definition.

At minimum, each output definition must declare:

- `column_name`
- `output_family`
- `output_type`
- `source_rule`
- `postprocessing_rule` or `none`
- `nullability_rule`
- `semantic_description`

Examples of `output_family` may include:

- regression score
- class probability
- class label
- ranking score
- margin or logit
- uncertainty score
- other deterministic scoring output

The primary row store must use flat output columns, not a nested prediction blob.

## Class Ordering Contract

If the prediction spec emits:

- class probabilities, or
- class labels tied to an ordered class space

then it must define `class_ordering_policy` explicitly.

That policy must make class-to-column and class-to-index interpretation deterministic.

If class ordering is irrelevant, the spec must declare `none` explicitly.

The spec must not leave probability column meaning implicit.

## Postprocessing Contract

The prediction spec must declare any postprocessing applied between raw model outputs and emitted prediction columns.

Permitted V1 postprocessing may include:

- applying a fitted calibrator already captured by the parent `model_artifact`
- deterministic thresholding from already-emitted scores to class labels
- deterministic column renaming or reformatting
- deterministic normalization that does not require refit

The prediction spec must not require:

- fitting a new calibrator
- fitting a new threshold from scoring data
- any transform that learns from the scoring input at prediction time

If required postprocessing components are missing from the model artifact lineage, the run must fail.

## Missing Input Contract

The prediction spec must define what happens when required inference inputs are missing.

Permitted V1 policies may include:

- `fail`
- `exclude_row`
- another explicitly defined deterministic policy that does not fabricate feature values

The spec must not allow silent feature imputation at prediction time unless the imputation component was already fit upstream and is part of the model artifact’s fitted transform chain.

## Deployability Contract

Historical deployability is not implied by default.

The prediction spec must define one of:

- `none`
- an explicit deployability policy

If a deployability policy is declared, it must state how to determine whether each scored row is eligible for historically deployable scoring.

For the first bounded prediction slice, the active deployability policy is:

- `bar_close_available_at_as_of_ts`

Under that policy, if the scored row is emitted successfully, then:

- `prediction_available_ts = as_of_ts`

This policy is intentionally narrow.

It means the prediction is considered available at the row's declared `as_of_ts`, which is already the dataset layer's point-in-time-safe observation timestamp.

This policy does not authorize same-bar trading by itself.
It only makes prediction availability explicit for downstream consumers.

Permitted V1 policies may include rules based on:

- explicit model-availability timestamps
- split-name restrictions
- fold restrictions
- declared release or freeze boundaries stored in parent metadata

If the spec declares deployability enforcement and the required parent metadata is unavailable or ambiguous, the run must fail.

If the spec declares `none`, the resulting prediction artifact is lineage-true scoring output only and must not be interpreted as historically deployable by default.

## Determinism Contract

The prediction spec must declare `determinism_mode` as one of:

- `strict`
- `best_effort`

If `strict`, reruns with the same parent artifacts, same resolved feature schema, same code version, and same compatible runtime environment must reproduce the same scored outputs, subject to exact serialization stability.

If `best_effort`, the scoring run must still preserve complete lineage, configuration, and output semantics, but exact bitwise output equality is not required.

The spec must not overstate determinism beyond what the parent model family and runtime can actually support.

## Column Naming Contract

The prediction spec must define stable logical output names.

Recommended prefixes are:

- `pred__*`
- `proba__*`
- `class__*`
- `rank__*`
- `uncertainty__*`

If multiple output families are emitted together, the naming policy must keep them unambiguous.

## Output Artifact Expectations

The prediction spec must be sufficient for a compatible `prediction_run` to emit a `prediction_artifact` that:

- preserves input observation lineage
- materializes one emitted prediction row per scored `observation_id` at most
- keeps rows directly joinable back to the scoring input on `observation_id`
- uses flat output columns
- records exclusion counts for unscored rows

The prediction spec must not define storage paths, partition layout, or backend-specific encoding.

## Compatibility With Training Lineage

A prediction spec must remain consistent with the upstream training lineage implied by the parent `model_artifact`.

It must not require:

- feature columns absent from the parent model’s fitted schema
- output semantics incompatible with the model objective
- deployability rules that contradict the parent artifact lineage

If the spec and model artifact disagree semantically, the prediction run must fail rather than attempt implicit reconciliation.

## Failure Conditions

A prediction run governed by this spec must fail, not silently coerce, when:

- `input_artifact_type` is unsupported or mismatched
- required control columns are missing
- required feature columns cannot be resolved deterministically
- feature ordering cannot be made deterministic
- required fitted transform or postprocessing components are unavailable
- class ordering is required but undefined or ambiguous
- deployability enforcement is declared but cannot be resolved
- output definitions are incomplete or contradictory
- the spec cannot be canonically serialized for deterministic identity

## Test Targets

At minimum, tests using this spec contract should assert:

- stable `prediction_spec_id` on identical canonical semantic payloads
- changed `prediction_spec_id` when any scoring-semantic rule changes
- deterministic resolution of input row selectors
- deterministic resolution of feature column lists and order
- failure on missing required control or feature columns
- failure on missing required postprocessing components
- class-ordering stability for probability outputs
- deployability enforcement behavior when configured
- no scoring-time refit behavior implied by the spec

## Open Dependencies

This contract should remain aligned with:

- `docs/20_contracts/training_spec.md`
- `docs/20_contracts/training_runs.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/prediction_artifacts.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
