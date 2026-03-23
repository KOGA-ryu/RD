- status: accepted
- canonical_for: phase_02_feature_store_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Review: Phase 02 Feature Store

## Review Status

This is the accepted review surface for the first bounded feature-store phase of `rudedude`.

Its job is to record whether the implementation actually matched the bounded promise made by:

- `current_phase.md`
- `docs/30_build_phases/phase_02_features.md`
- `docs/40_task_briefs/completed/task_phase_02_feature_store.md`

This document records the accepted control state for the bounded feature-store slice after implementation review.

Current review state:

- accepted in principle as the completed first bounded feature-store slice
- no open code blocker is currently known for the bounded slice
- remaining work moved forward into later phases and final hardening

## Reviewed Slice

Implement the first bounded feature-store artifact slice for `rudedude` so one compatible `canonical_bar_set` can be turned into a deterministic, point-in-time-safe `feature_set`.

The reviewed slice should prove all of the following in one coherent path:

- one deterministic `feature_spec`
- one deterministic `feature_set`
- explicit point-in-time-safe feature materialization
- explicit warmup behavior
- exact-key retrieval by `(ticker, timeframe, as_of_ts)` within one `feature_set`
- ordered time-range retrieval by `(ticker, timeframe, ts_start, ts_end)` within one `feature_set`
- direct semantic parent links to `canonical_bar_set_id` and `feature_spec_id`
- explicit separation between semantic artifact identity and runtime provenance
- enough manifest and registry discipline to support later label and dataset phases without making runtime details part of artifact identity

## Phase And Task Alignment

- phase doc: [../../30_build_phases/phase_02_features.md](../../30_build_phases/phase_02_features.md)
- task brief: [../../40_task_briefs/completed/task_phase_02_feature_store.md](../../40_task_briefs/completed/task_phase_02_feature_store.md)
- current phase control: [../../../current_phase.md](../../../current_phase.md)
- endgame: [../../../endgame.md](../../../endgame.md)

This review must not drift beyond the scope bounded by the phase doc and task brief.

## Canonical Inputs For Review

This review should be read against at least the following canonical docs:

- [../../20_contracts/feature_store.md](../../20_contracts/feature_store.md)
- [../../20_contracts/feature_spec.md](../../20_contracts/feature_spec.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)

## Files Expected To Change

Primary implementation surfaces expected to move:

- `app/feature_store/`
- `app/db/`
- `tests/feature_store/`
- `tests/fixtures/`

Possible support surfaces:

- `current_phase.md`
- `docs/20_contracts/feature_store.md`
- `docs/60_reviews/accepted/review_phase_02_feature_store.md`

The review should push back on broader repo-wide edits that are not necessary to complete the bounded feature-store slice.

## Contract Impact

If accepted, this phase should make the following materially true in code rather than only in docs:

- `feature_spec` is a real deterministic definition object
- `feature_set` is a real persisted deterministic artifact
- `ticker`, `timeframe`, and `as_of_ts` define the primary observation key for the bounded slice
- `feature_window_start_ts` and `feature_window_end_ts` are persisted, not implied
- point-in-time rules are enforced in implementation and tests
- warmup behavior is explicit, deterministic, and reviewable
- typed IDs and direct parent links are emitted where the slice requires them
- runtime audit fields do not leak into deterministic feature-set identity

## Review Focus

### 1. Spec and parent boundary

Check that:

- one deterministic `feature_spec` governs feature generation
- one `feature_set` derives from exactly one `canonical_bar_set` and one `feature_spec`
- parent compatibility is enforced explicitly

### 2. Point-in-time semantics

Check that:

- no emitted feature value uses parent data after `as_of_ts`
- `feature_window_end_ts <= as_of_ts`
- the chosen feature family behaves as observed-bar-count features, not calendar-lag features

### 3. Warmup and missing-input behavior

Check that:

- insufficient history is handled exactly as declared
- the bounded slice does not introduce implicit `null` feature values
- warmup effects are recorded in semantic metadata

### 4. Deterministic identity

Check that:

- `feature_set_id` is stable across equivalent rebuilds
- canonical float serialization is deterministic
- runtime audit fields stay out of semantic identity

### 5. Retrieval and verification

Check that:

- exact-key retrieval works on known fixtures
- ordered time-range retrieval works on known fixtures
- feature-set verification catches payload drift and lineage drift

### 6. Boundary enforcement

Check that the implementation did not widen into:

- labels
- dataset builds
- train-only transforms
- training
- prediction
- simulation

## Risks

The main review risks are:

- the bounded slice quietly widens into a generic transform platform
- point-in-time semantics are weakened for convenience
- warmup behavior becomes implicit omission rather than declared policy
- canonical float serialization is unstable
- deterministic identity is polluted by runtime provenance
- retrieval is usable only for one happy-path artifact

## Missing Tests

Phase 02 should not be accepted unless tests cover at least:

- fixed-fixture feature correctness
- leakage safety
- warmup behavior
- deterministic rebuild identity
- bad input-domain failure
- parent compatibility failure
- duplicate parent observation-key failure
- exact-key retrieval correctness
- ordered time-range retrieval correctness
- registry parent-edge correctness
- feature-set verification on both happy and corrupted paths

## Acceptance Checks

This review should not be marked accepted until all of the following are true:

- one bounded `feature_spec` is implemented as a real deterministic definition object
- one compatible `canonical_bar_set` can be materialized end to end into a `feature_set`
- the resulting `feature_set` is deterministic across equivalent rebuilds
- warmup and missing-input behavior match the declared contract
- exact-key retrieval works on known fixtures
- ordered time-range retrieval works on known fixtures
- typed lineage and manifest discipline are strong enough for later label and dataset phases
- tests lock correctness, retrieval, and deterministic rebuild behavior
- no label, dataset, training, prediction, or simulation logic leaked into this phase
