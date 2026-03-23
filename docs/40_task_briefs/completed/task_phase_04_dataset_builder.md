- status: active
- canonical_for: phase_04_dataset_builder_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 04 Implementation Packet

## Objective

Implement the first bounded dataset-builder slice so one compatible `feature_set` and one compatible `label_set` can be joined into one deterministic, time-aware `dataset_build`.

## Why This Task Exists

Phases 02 and 03 produced reusable feature and label artifacts.

This slice exists now because the next missing ML-first substrate is a reproducible dataset layer:

- training must consume durable datasets rather than ad hoc feature-label joins
- split assignment must be explicit and time-aware before model work begins
- `observation_id` must be made deterministic before training, prediction, and simulation build on it

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_04_datasets.md](../../30_build_phases/phase_04_datasets.md)
- accepted review: [../../60_reviews/accepted/review_phase_04_dataset_builder.md](../../60_reviews/accepted/review_phase_04_dataset_builder.md)
- related question packet, if any: none

## Task Class

- code-bearing

Allowed secondary work:

- narrow control-surface sync only where required to keep dataset-builder implementation aligned with canonical contracts

## Scope

### In Scope

- one deterministic `dataset_spec`
- one bounded `split_config`
- one deterministic `dataset_build`
- strict feature-label alignment on the declared observation grain
- deterministic `observation_id`
- primary-row materialization
- fold-membership materialization
- exact retrieval by `dataset_build_id` and `observation_id`
- manifest, typed-ID, lineage, and verification support required for the slice
- targeted fixtures and tests for the above

### Out Of Scope

- training
- train-only transforms
- predictions
- simulation
- portfolio evaluation
- broader dataset families
- multiple split families in the same slice

## Canonical Inputs

- [../../../current_phase.md](../../../current_phase.md)
- [../../30_build_phases/phase_04_datasets.md](../../30_build_phases/phase_04_datasets.md)
- [../../20_contracts/dataset_spec.md](../../20_contracts/dataset_spec.md)
- [../../20_contracts/split_config.md](../../20_contracts/split_config.md)
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- [../../20_contracts/feature_store.md](../../20_contracts/feature_store.md)
- [../../20_contracts/label_store.md](../../20_contracts/label_store.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Semantic-Entry Versus Materialization-Provenance Impact

### Semantic-entry surfaces touched

- `docs/20_contracts/dataset_spec.md`
- `docs/20_contracts/split_config.md`
- `docs/20_contracts/dataset_builder.md`

### Materialization-provenance surfaces touched

- `docs/60_reviews/active/review_phase_04_dataset_builder.md`

### Rule

Dataset identity must remain separate from runtime build facts. Build timestamps, storage references, and environment details must not affect deterministic `dataset_build_id`.

## Contracts Touched

- [../../20_contracts/dataset_spec.md](../../20_contracts/dataset_spec.md): rely only
- [../../20_contracts/split_config.md](../../20_contracts/split_config.md): rely only
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md): rely only
- [../../20_contracts/feature_store.md](../../20_contracts/feature_store.md): rely only
- [../../20_contracts/label_store.md](../../20_contracts/label_store.md): rely only
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md): rely only
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md): rely only

## Architecture Touched

- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../10_architecture/data_flow.md](../../10_architecture/data_flow.md)
- [../../10_architecture/module_responsibilities.md](../../10_architecture/module_responsibilities.md)

## Files Expected To Change

- `app/dataset_builder/`
- `app/db/schema.sql`
- `app/market_data/lineage_registry.py`
- `tests/dataset_builder/`
- `tests/fixtures/`

## Files Not Expected To Change

- `app/feature_store/`
- `app/label_store/`
- `app/training/`
- `app/predictions/`
- `app/simulation/`

## Constraints

- phase-04 public semantics use `ticker`
- retrieval must be typed-ID keyed only
- no overloaded `content_hash_or_id` helpers
- splits must be time-aware only
- no training, prediction, or simulation logic may leak into this slice
- runtime provenance must stay out of deterministic semantic identity

## Locked First-Slice Decisions

The first bounded dataset slice is locked as follows.

### First split family

Use:

- `single_holdout`

Exact first fold:

- `fold_id = fold_000`
- `train` window uses half-open interval `[2024-01-06T00:00:00Z, 2024-01-07T00:00:00Z)`
- `test` window uses half-open interval `[2024-01-07T00:00:00Z, 2024-01-08T00:00:00Z)`
- no `validation` split in the first slice
- no purge
- no embargo
- boundary convention remains half-open

### First parent-fixture requirement

The first dataset slice must use one shared canonical parent fixture long enough for feature and label windows to overlap.

Reason:

- the current 7-row parent fixtures produce feature rows at later `as_of_ts` values and label rows at earlier `as_of_ts` values
- that means they do not overlap on the same observation keys
- the first dataset slice therefore requires a longer contiguous daily fixture, with at least 11 observed bars

Recommended first fixture shape:

- one ticker
- one timeframe: `1d`
- 12 contiguous daily bars

That yields at least two overlapping observation keys for the current phase-02 feature family and phase-03 label family.

### Exact row grain

Primary dataset row grain is:

- `(ticker, timeframe, as_of_ts)`

Within one `dataset_build`, there is at most one primary row per observation key.

### Exact observation_id rule

`observation_id` is required in the first slice and must be derived exactly as the typed-ID contract recommends from:

- `dataset_build_id`
- `ticker`
- `timeframe`
- `as_of_ts`

Canonical payload:

```text
dataset_build_id | ticker | timeframe | as_of_ts
```

`fold_id` and `split_name` must not participate in `observation_id`.

### Exact join rule

Use:

- strict inner join on `(ticker, timeframe, as_of_ts)`

So:

- a primary row exists only when both a feature row and a label row exist for the same observation key
- missing feature parent or missing label parent is not a build failure by itself
- those rows are excluded and counted explicitly
- duplicate parent rows for the same observation key are a build failure

### Exact null and eligibility policy

For the first slice:

- required feature columns: all current phase-02 feature columns
- required label columns: `forward_return_5`
- null policy: exclude row if any required feature or label column is null
- row-eligibility policy: row must satisfy strict inner-join presence and null policy

Because the current phase-02 and phase-03 emitted rows do not contain null values, the expected first-slice behavior is:

- null-bearing candidate rows should be absent from the final emitted dataset rows
- exclusions must still be counted explicitly in metadata

### Exact first dataset_spec shape

The first real `dataset_spec` must contain at minimum:

- `dataset_spec_version`
- `task_family = regression`
- `feature_selection_rule = explicit_allowlist`
- `label_selection_rule = explicit_allowlist`
- `required_control_columns = [ticker, timeframe, as_of_ts, label_window_start_ts, label_window_end_ts]`
- `passthrough_column_policy = none`
- `row_universe_rule = all_rows_from_compatible_parents`
- `row_filter_rule_set = none`
- `null_policy = exclude_if_required_feature_or_label_missing`
- `row_eligibility_policy = strict_inner_join_presence_and_null_policy`
- `duplicate_key_policy = fail`
- `output_column_naming_policy`
- `ordering_rule = as_of_ts_asc_then_ticker_asc`
- `split_compatibility_policy = time_aware_single_holdout_allowed`
- `sample_weight_rule = none`
- `group_id_rule = none`

Exact feature selection allowlist:

- `close_lag_1`
- `close_lag_5`
- `return_1`
- `return_5`
- `rolling_mean_5`
- `rolling_std_5`

Exact label selection allowlist:

- `forward_return_5`

Exact emitted primary row columns:

- `dataset_build_id`
- `observation_id`
- `ticker`
- `timeframe`
- `as_of_ts`
- `label_window_start_ts`
- `label_window_end_ts`
- `f__close_lag_1`
- `f__close_lag_5`
- `f__return_1`
- `f__return_5`
- `f__rolling_mean_5`
- `f__rolling_std_5`
- `y__forward_return_5`

### Exact first split_config shape

The first real `split_config` must contain at minimum:

- `split_config_version`
- `split_strategy = single_holdout`
- `time_axis_field = as_of_ts`
- `boundary_convention = half_open`
- `fold_definition_mode = explicit_windows`
- `fold_definition_payload`
- `allowed_split_names = [train, test]`
- `purge_policy = none`
- `embargo_policy = none`
- `insufficient_coverage_policy = fail`
- `fold_naming_rule = fold_000_only`

Exact explicit fold payload:

```python
{
  "folds": [
    {
      "fold_id": "fold_000",
      "splits": {
        "train": [{"start_ts": "2024-01-06T00:00:00Z", "end_ts": "2024-01-07T00:00:00Z"}],
        "test": [{"start_ts": "2024-01-07T00:00:00Z", "end_ts": "2024-01-08T00:00:00Z"}],
      },
    }
  ]
}
```

### Exact payload components

The first slice must materialize both:

- primary rows
- fold-membership rows

Do not defer fold memberships in the first dataset slice.

### Exact semantic parents

`dataset_build` semantic parents are exactly:

- `feature_set_id`
- `label_set_id`
- `dataset_spec_id`
- `split_config_id`

Nothing else belongs in deterministic identity.

### Exact first retrieval surface

Required helpers:

- `get_dataset_spec(dataset_spec_id) -> DatasetSpec`
- `get_split_config(split_config_id) -> SplitConfig`
- `get_dataset_build_manifest(db_path, dataset_build_id)`
- `get_dataset_build_summary(db_path, dataset_build_id)`
- `get_dataset_row(db_path, dataset_build_id, observation_id)`
- `get_dataset_rows_for_split(db_path, dataset_build_id, fold_id, split_name)`
- `get_dataset_fold_memberships(db_path, dataset_build_id, observation_id=None, fold_id=None, split_name=None)`

### Exact first registry surface

Registry entry classes:

- `dataset_spec`
- `split_config`
- `dataset_build`

Direct parent edges for `dataset_build`:

- `feature_set_id`
- `label_set_id`
- `dataset_spec_id`
- `split_config_id`

### Exact first test surface

The first slice must prove at minimum:

- deterministic `dataset_spec`
- deterministic `split_config`
- deterministic `dataset_build`
- strict feature-label alignment on `(ticker, timeframe, as_of_ts)`
- deterministic `observation_id`
- correct emitted primary-row columns
- correct fold-membership rows for `fold_000`
- missing-parent exclusion accounting
- exact retrieval by `dataset_build_id` and `observation_id`
- retrieval of fold memberships by `fold_id` and `split_name`
- lineage parent-edge correctness
- verifier detection of payload drift
- verifier detection of lineage drift

## First Implementation Questions Already Settled

These questions are now settled for the first slice:

- first bounded split family: `single_holdout`
- exact `observation_id` payload: `dataset_build_id | ticker | timeframe | as_of_ts`
- null and eligibility handling: strict inner-join presence plus exclude-on-required-null
- first slice materializes both primary rows and fold memberships immediately

## Validation Required

- focused `tests/dataset_builder/` suite
- dependent feature-store and label-store tests needed to prove parent assumptions
- `python3 -m compileall app/dataset_builder`
- `python3 scripts/validate_docs.py` if docs move in the same slice

## Risks

- split semantics get under-specified
- feature-label alignment stays implicit
- `observation_id` becomes unstable
- dataset identity leaks runtime provenance
- training concerns get smuggled into the dataset layer

## Deliverables

- one `dataset_spec`
- one `split_config`
- one `dataset_build`
- retrieval helpers
- lineage registration
- verification helpers
- bounded fixtures and tests

## Done Means

This task is done only when:

- one deterministic `dataset_spec` exists in code
- one bounded `split_config` exists in code
- one compatible `feature_set` and `label_set` can be materialized into one deterministic `dataset_build`
- exact retrieval for known dataset rows works
- lineage registration is present and correct
- verification can detect payload or lineage drift
- no training, prediction, or simulation logic leaked into the slice

## Handoff Output

This task should leave behind:

- one active review updated against the real code surface
- one clean next-step recommendation for phase-04 detail sweep or closure audit

## Cleanup Required

- keep `current_phase.md` aligned with the active slice
- keep `doc_index.md` aligned with the active slice
- move phase-03 review out of `active/` once the transition is complete

## Control Rule

If a proposed change:

- weakens alignment or split semantics
- makes leakage boundaries less explicit
- expands the slice into training, prediction, or simulation work
- introduces a new source of truth unnecessarily
- or changes semantic-entry rules without updating the canonical docs

then it is out of scope for this task.
