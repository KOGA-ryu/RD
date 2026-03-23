- status: active
- canonical_for: split_config_contract
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Contract: Split Config

## Purpose

The split config defines deterministic, time-aware fold and split assignment rules for `dataset_build` materialization.

It tells the dataset builder how eligible supervised-learning rows are partitioned into:

- folds
- split names such as `train`, `validation`, and `test`
- exclusion regions produced by purge, embargo, or uncovered time ranges

The split config is a deterministic definition object. It is not a dataset artifact and it is not a training run.

## Non-Goals

The split config does not:

- choose feature columns
- choose label columns
- filter symbols or universes except through declared time-window assignment behavior
- join features and labels
- randomize row order or split membership
- fit models or evaluate metrics
- rewrite dataset row identity

Feature/label selection belongs to `dataset_spec`. Row materialization belongs to `dataset_build`. Training consumption belongs to `training_run`.

## Definition Object Name

`split_config`

## Role In The Artifact Graph

A `split_config` is a deterministic definition object used by `dataset_build`.

It combines with:

- one `feature_set`
- one `label_set`
- one `dataset_spec`

so the dataset builder can emit rows with explicit:

- `fold_id`
- `split_name`
- exclusion accounting for rows not emitted into a split

## Responsibilities

A split config must declare:

- the split strategy family
- the time axis used for assignment
- the boundary convention for time windows
- the fold layout
- the allowed split names per fold
- how windows are specified or derived deterministically
- purge policy, if any
- embargo policy, if any
- insufficient-coverage policy
- deterministic fold naming behavior

The split config defines assignment rules. It does not execute them.

## Time-Axis Contract

V1 split assignment is time-aware only.

The primary assignment field is:

`as_of_ts`

Rows are assigned to folds and splits by comparing `as_of_ts` to split windows.

If purge policy depends on forward-looking label resolution, the dataset builder may additionally require:

`label_window_end_ts`

A split config that requires purge logic dependent on `label_window_end_ts` must fail when the consuming dataset rows cannot provide it.

## Boundary Convention

V1 split windows are half-open intervals:

`[start_ts, end_ts)`

A row belongs to a split window when:

`start_ts <= as_of_ts < end_ts`

Within a single fold:

- split windows must not overlap
- a row may belong to at most one emitted split
- end boundaries may touch subsequent start boundaries exactly

Rows outside all configured split windows are excluded rather than silently coerced.

## Permitted Strategy Families

Supported strategy families may include:

- `single_holdout`
- `anchored_walk_forward`
- `rolling_walk_forward`

A config may express these families either:

- by explicit fold windows, or
- by deterministic derivation rules that expand into explicit fold windows

No strategy family may depend on wall-clock execution time or vague relative language such as “recent data.”

## Fold Contract

Every realized fold must have a deterministic `fold_id`.

V1 fold naming is:

- `fold_000`
- `fold_001`
- `fold_002`
- and so on, zero-padded in chronological order

For `single_holdout`, the only permitted fold ID is:

`fold_000`

Within each fold, split names must be drawn from:

- `train`
- `validation`
- `test`

A fold must include:

- `train`, and
- at least one held-out split from `{validation, test}`

If a fold uses both `validation` and `test`, their windows must be ordered chronologically and must not overlap.

## Explicit Window Contract

If the split config uses explicit windows, it must define for each fold:

- `fold_id`
- `train` window(s)
- `validation` window(s), if present
- `test` window(s), if present

Every explicit window must be fully determined by canonical timestamps.

The config must not rely on runtime inference beyond consuming the dataset rows to apply the declared windows.

## Derived Window Contract

If the split config uses a derived strategy family, it must declare enough information to expand deterministically into explicit fold windows.

Examples of required derivation fields may include:

- anchor start timestamp
- train window length
- validation window length
- test window length
- step size
- maximum fold count
- whether the train window is anchored or rolling
- insufficient-coverage policy

A derived config may yield different realized fold counts on different datasets only if that behavior is explicitly declared and deterministic.

The config must not silently drop folds without a declared coverage policy.

## Insufficient-Coverage Policy

The split config must define what happens when the dataset does not contain enough eligible rows or time coverage to realize all declared folds.

Permitted V1 policies may include:

- `fail`
- `truncate_deterministically`

If `truncate_deterministically` is used, the rule for which folds are retained must be explicit and chronological.

If no policy is declared, the default is:

`fail`

## Purge Policy

Purge policy exists to reduce leakage caused by forward label windows crossing held-out split boundaries.

If purge is enabled, the config must declare:

- whether purge is active
- which held-out boundaries it applies to
- the rule used to identify overlapping rows

V1 purge semantics are:

A candidate row in an earlier split must be excluded when its forward label window would overlap a later held-out boundary that the config marks as purge-sensitive.

Operationally, this is typically evaluated using:

- `as_of_ts`
- `label_window_end_ts`
- the start timestamp of the relevant held-out split

If purge is enabled but the required fields are unavailable, dataset build must fail.

## Embargo Policy

Embargo policy excludes rows in a buffer region after a held-out window.

If embargo is enabled, the config must declare:

- whether embargo is active
- the embargo duration or boundary rule
- which held-out windows create embargo regions

V1 embargo semantics are:

Rows whose `as_of_ts` falls inside an embargo region are excluded rather than assigned to a split.

Embargo regions must be derived deterministically from declared held-out windows and declared embargo rules.

## Assignment Output Contract

When consumed by `dataset_build`, a split config must be capable of assigning every eligible dataset row to exactly one of:

- `train`
- `validation`
- `test`
- excluded

If excluded, the reason must be attributable to a deterministic category such as:

- outside configured windows
- purged
- embargoed
- insufficient coverage handling

The split config does not itself emit rows, but it must define assignment behavior precisely enough that the dataset builder can emit:

- `fold_id`
- `split_name`
- exclusion counts by reason

## Required Definition Fields

A canonical `split_config` definition must include at least:

- `split_config_id`
- `split_strategy`
- `time_axis_field`
- `boundary_convention`
- `fold_definition_mode`
- `fold_definition_payload`
- `allowed_split_names`
- `purge_policy`
- `embargo_policy`
- `insufficient_coverage_policy`
- `fold_naming_rule`

Optional approved fields may include:

- `notes`
- `calendar_reference`
- `meta__*` fields declared as semantically relevant

If optional fields are semantically relevant, they must participate in deterministic ID derivation.

## Deterministic Identity Contract

`split_config_id` is a deterministic definition ID.

It must be derived from a canonical serialization of the semantic split-config payload.

Runtime fields must not affect the ID, including:

- build timestamps
- local filesystem paths
- environment names
- owner metadata

If two split configs have semantically identical payloads, they must have the same `split_config_id`.

## Compatibility Expectations

A split config is compatible with a consuming dataset build only if:

- the dataset rows expose the required time-axis field
- the dataset rows expose `label_window_end_ts` when purge policy requires it
- the configured windows or derived fold rules can be resolved deterministically against the dataset coverage
- the requested split names are supported by downstream consumers

Compatibility is validated during dataset build, not inside the split config itself.

## Invariants

- split assignment is time-aware only
- no row may belong to more than one emitted split within a fold
- split windows within a fold are non-overlapping under the declared boundary convention
- fold naming is deterministic
- split names are drawn only from the allowed V1 set
- purge and embargo behavior, when enabled, are deterministic and explicit
- uncovered rows are excluded rather than silently coerced
- insufficient coverage handling is explicit
- identical semantic definitions produce the same `split_config_id`

## Failure Conditions

The definition or its consumption must fail, not silently coerce, when:

- the split strategy is ambiguous
- fold windows overlap within a fold
- required window boundaries are missing
- an unsupported split name is declared
- the config requires purge logic but `label_window_end_ts` is unavailable
- derived windows cannot be expanded deterministically
- insufficient dataset coverage is encountered and policy is `fail`
- deterministic serialization of the semantic payload is not possible

## Consumption Expectations

Consumers of `split_config` must be able to:

- enumerate realized folds deterministically
- assign `fold_id` and `split_name` without randomization
- determine exclusion reasons for non-emitted rows
- audit which boundaries created purge or embargo exclusions
- reconstruct split membership from the config plus dataset row timestamps

## Test Targets

At minimum, tests should assert:

- half-open window boundary behavior
- non-overlap of split windows within a fold
- deterministic `fold_id` ordering
- `single_holdout` realization as `fold_000`
- anchored walk-forward expansion correctness
- rolling walk-forward expansion correctness
- purge exclusion correctness using `label_window_end_ts`
- embargo exclusion correctness
- failure on ambiguous or overlapping windows
- deterministic `split_config_id` stability

## Open Dependencies

This contract depends on final definitions from:

- `docs/20_contracts/dataset_spec.md`
- `docs/20_contracts/dataset_builder.md`
- `docs/20_contracts/label_store.md`
- `docs/20_contracts/typed_ids.md`
- `docs/10_architecture/artifact_lineage.md`
