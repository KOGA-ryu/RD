- status: completed
- canonical_for: phase_02_feature_store_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 02 Implementation Packet

## Completion Read

This task is complete.

Delivered outcomes:

- one deterministic `feature_spec`
- one deterministic `feature_set`
- typed-ID retrieval and typed artifact reads
- registry registration and verification
- duplicate-parent ambiguity rejection
- multi-parent proof under one feature spec

## Handoff Output

This task handed off to:

- [../../60_reviews/accepted/review_phase_02_feature_store.md](../../60_reviews/accepted/review_phase_02_feature_store.md)
- [../../../current_phase.md](../../../current_phase.md)

Locked corrections:

- rolling_std_5 will use population standard deviation
- ddof = 0
- exact formula for window values x1..x5:
  - mean = (x1 + x2 + x3 + x4 + x5) / 5
  - var = ((x1-mean)^2 + ... + (x5-mean)^2) / 5
  - rolling_std_5 = sqrt(var)
- return_1 and return_5 require strictly positive close values in all referenced bars
- for this first slice, positive close is a deterministic materialization requirement
- if any referenced close <= 0, feature materialization fails for the build
- this is not a row-exclude case
- canonical retrieval will be by typed ID only
- no overloaded content_hash_or_id helpers
- if content-hash lookup is needed later, it gets separate helpers
- for this chosen family:
  - feature_window_end_ts = as_of_ts
  - feature_window_start_ts = timestamp of the 5th prior observed bar
- these are observed-bar-count features, not calendar-lag features
- compatibility fields must use the current phase-01 canonical-bar keys and values exactly:
  - symbol_namespace
  - ts_timezone
  - ts_convention
  - price_basis
- no feature execution run in the first slice
- semantic parents stay exactly:
  - canonical_bar_set_id
  - feature_spec_id
- phase-02 public semantics use `ticker`, not `symbol`
- deterministic float outputs must use canonical float serialization for materialization and hashing

## Exact feature_spec payload

```python
{
  "feature_spec_version": "v1",
  "source_artifact_type": "canonical_bar_set",
  "timeframe": "1d",
  "required_canonical_bar_manifest_fields": {
    "symbol_namespace": "upper_ticker_v1",
    "ts_timezone": "UTC",
    "ts_convention": "bar_end",
    "price_basis": "raw",
  },
  "required_canonical_bar_columns": [
    "ticker",
    "timeframe",
    "ts",
    "close",
  ],
  "anchor_convention": "bar_close_available_at_as_of_ts",
  "as_of_semantics": "bars_with_ts_lte_as_of_ts_only",
  "window_type": "observed_bar_count",
  "max_lookback_bars": 5,
  "warmup_policy": "exclude_row",
  "null_policy": "no_null_feature_values_in_emitted_rows",
  "missing_input_policy": "fail_on_missing_required_inputs",
  "numeric_input_policy": {
    "close_must_be_strictly_positive": True,
    "non_finite_close_is_error": True,
  },
  "feature_columns": [
    {"name": "close_lag_1", "kind": "lag_close", "bars_back": 1},
    {"name": "close_lag_5", "kind": "lag_close", "bars_back": 5},
    {"name": "return_1", "kind": "simple_return", "bars_back": 1},
    {"name": "return_5", "kind": "simple_return", "bars_back": 5},
    {"name": "rolling_mean_5", "kind": "rolling_mean_close", "window_bars": 5},
    {
      "name": "rolling_std_5",
      "kind": "rolling_std_close",
      "window_bars": 5,
      "ddof": 0,
      "stddev_definition": "population",
    },
  ],
  "ordering_rule": "ticker_asc_timeframe_asc_as_of_ts_asc",
}
```

Derived identity:

- `feature_spec_id = fspec_<hash(canonical payload)>`

## Exact feature_set manifest fields

Semantic manifest fields:

- `feature_set_id`
- `feature_spec_id`
- `feature_spec_version`
- `canonical_bar_set_id`
- `timeframe`
- `feature_column_list`
- `anchor_convention`
- `window_type`
- `max_lookback_bars`
- `warmup_policy`
- `null_policy`
- `missing_input_policy`
- `source_observation_count`
- `emitted_row_count`
- `excluded_row_count_total`
- `excluded_row_count_by_reason`
- `null_count_by_feature`
- `content_hash`

Runtime-only audit fields:

- `created_at`
- `code_version`
- `environment_reference`
- `build_started_at`
- `build_completed_at`

Exact emitted row fields:

- `feature_set_id`
- `ticker`
- `timeframe`
- `as_of_ts`
- `feature_window_start_ts`
- `feature_window_end_ts`
- `feature_spec_id`
- `feature_spec_version`
- `close_lag_1`
- `close_lag_5`
- `return_1`
- `return_5`
- `rolling_mean_5`
- `rolling_std_5`

Exact row rules:

- one emitted row per `(ticker, timeframe, as_of_ts)`
- `feature_window_end_ts = as_of_ts`
- `feature_window_start_ts = ts of 5th prior observed bar`
- row emitted only if:
  - at least 5 prior observed bars exist
  - current bar exists at `as_of_ts`
  - all referenced close values are finite and > 0

Semantic parents:

- `canonical_bar_set_id`
- `feature_spec_id`

Not part of deterministic identity:

- build timestamps
- storage refs
- producer/materializer provenance
- environment details

## Exact retrieval helpers

Typed-ID only retrieval:

- `get_feature_spec(feature_spec_id: str) -> FeatureSpec`
- `get_feature_set_manifest(db_path: str, feature_set_id: str) -> dict[str, object]`
- `get_feature_set_summary(db_path: str, feature_set_id: str) -> FeatureSetSummary`

Row retrieval:

- `get_feature_row(db_path: str, feature_set_id: str, ticker: str, timeframe: str, as_of_ts: str) -> FeatureRow | None`
- `get_feature_rows(db_path: str, feature_set_id: str, ticker: str, timeframe: str, start_ts: str | None, end_ts: str | None, limit: int | None = None) -> list[FeatureRow]`

Artifact-family filtering:

- `list_feature_set_summaries_for_feature_spec(db_path: str, feature_spec_id: str, limit: int | None = None) -> list[FeatureSetSummary]`
- `list_feature_set_summaries_for_canonical_bar_set(db_path: str, canonical_bar_set_id: str, limit: int | None = None) -> list[FeatureSetSummary]`

Ordering:

- range reads ordered by `as_of_ts ASC`
- if multi-symbol support is added later: `as_of_ts ASC, ticker ASC`

## Exact registry helpers

Registry entry classes:

- `feature_spec`
- `feature_set`

Direct parent edges:

- `feature_set --feature_spec_id--> feature_spec`
- `feature_set --canonical_bar_set_id--> canonical_bar_set`

Materialization provenance:

- one `materialization_record` for `feature_set`
- `producer_run_id = none` in first slice unless truly needed

Public helpers:

- `get_lineage_registry_entry(db_path: str, typed_id: str)`
- `list_lineage_parents(db_path: str, child_typed_id: str)`
- `list_lineage_children(db_path: str, parent_typed_id: str, child_object_class: str | None = None)`
- `list_lineage_materializations(db_path: str, typed_id: str)`

No separate feature execution run in this slice.

## Exact test list

Feature correctness:

- `close_lag_1` values on fixed daily fixture
- `close_lag_5` values on fixed daily fixture
- `return_1` values on fixed daily fixture
- `return_5` values on fixed daily fixture
- `rolling_mean_5` values on fixed daily fixture
- `rolling_std_5` values on fixed daily fixture using population stddev / `ddof=0`

Point-in-time safety:

- prove row at `as_of_ts` uses no bar with `ts > as_of_ts`

Warmup behavior:

- first eligible emitted row appears only when 5 prior observed bars exist
- earlier rows are excluded
- `excluded_row_count_total` and `excluded_row_count_by_reason == {"insufficient_history": ...}` are correct
- `null_count_by_feature` is zero for all feature columns

Input-domain correctness:

- fail feature materialization if any referenced close is `<= 0`
- fail feature materialization if any referenced close is non-finite
- fail if required canonical-bar manifest compatibility fields do not match spec

Deterministic identity:

- identical canonical parent + identical spec => identical `feature_set_id`
- runtime audit field changes do not change `feature_set_id`

Retrieval:

- exact row lookup by `(feature_set_id, ticker, timeframe, as_of_ts)`
- ordered range retrieval by `(feature_set_id, ticker, timeframe, ts_start, ts_end)`
- feature-set summary retrieval by `feature_set_id`
- manifest retrieval by `feature_set_id`

Registry:

- `feature_spec` registry entry correctness
- `feature_set` registry entry correctness
- parent edges to `canonical_bar_set_id` and `feature_spec_id`
- materialization record correctness
- reverse child lookup from `feature_spec_id`
- reverse child lookup from `canonical_bar_set_id`

Guardrails:

- no labels
- no split logic
- no dataset joins
- no scaler/imputer fit logic
- no training
- no predictions
- no simulation

## Exact implementation order

1. `app/feature_store/feature_spec.py`
   - define `FeatureSpec`
   - deterministic payload
   - `feature_spec_id`
   - compatibility checks

2. `app/feature_store/ids.py`
   - `build_feature_spec_id(...)`
   - `build_feature_set_id(...)`

3. `app/feature_store/materialize.py`
   - materialize rows from one `canonical_bar_set`
   - enforce positive-close requirement
   - enforce observed-bar-count semantics
   - compute:
     - `close_lag_1`
     - `close_lag_5`
     - `return_1`
     - `return_5`
     - `rolling_mean_5`
     - `rolling_std_5`
   - exclude warmup rows

4. `app/feature_store/artifacts.py`
   - write `feature_set` manifest
   - write row payload
   - typed summary helpers by `feature_set_id`

5. `app/feature_store/retrieval/`
   - exact row lookup
   - ordered range retrieval
   - summary/manifest retrieval
   - filtered summary listing by `feature_spec_id` and `canonical_bar_set_id`

6. `app/feature_store/lineage_registry.py` or extension of existing registry
   - register `feature_spec`
   - register `feature_set`
   - parent edges
   - materialization record

7. `tests/feature_store/`
   - correctness tests
   - leakage tests
   - warmup tests
   - deterministic identity tests
   - retrieval tests
   - registry tests

8. `app/feature_store/__init__.py`
   - clean public surface for:
     - spec
     - materialization
     - retrieval
     - registry reads
