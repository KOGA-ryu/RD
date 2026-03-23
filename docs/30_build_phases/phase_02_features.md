- status: completed
- canonical_for: phase_02_definition
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 02: Feature Store

## Purpose

Phase 02 turns the trusted phase-01 canonical market-data base into reusable, deterministic, point-in-time-safe feature artifacts.

Its job is to prove that `rudedude` can materialize one bounded feature family as a first-class artifact layer without leaking train-time logic into feature generation.

## Phase Status

Phase 02 is complete and accepted in principle for control purposes.

The controlling historical surfaces for this phase are:

- current phase control: [../../current_phase.md](../../current_phase.md)
- completed task brief: [../40_task_briefs/completed/task_phase_02_feature_store.md](../40_task_briefs/completed/task_phase_02_feature_store.md)
- accepted review: [../60_reviews/accepted/review_phase_02_feature_store.md](../60_reviews/accepted/review_phase_02_feature_store.md)

## Phase Goal

Implement the first end-to-end feature-store slice that can:

- define one deterministic `feature_spec`
- materialize one deterministic `feature_set` from one compatible `canonical_bar_set`
- enforce point-in-time-safe feature semantics
- enforce deterministic warmup and missing-input behavior
- support exact-key and ordered time-range retrieval over feature rows
- preserve typed-ID, manifest, and lineage boundaries required by later label and dataset phases
- do all of the above without introducing labels, datasets, train-only transforms, training, predictions, or simulation logic

## Why This Phase Existed

Phase 01 produced a trustworthy canonical market-data base.

Phase 02 existed because the project needed proof in code that:

- reusable feature artifacts can be built from canonical bars without recomputation-by-convention
- point-in-time availability rules can be executed directly from a deterministic spec
- feature identity can remain semantic rather than execution-shaped
- later label and dataset phases can depend on a stable feature layer instead of ad hoc transforms

## Canonical Inputs

This phase is governed by:

- [../../current_phase.md](../../current_phase.md)
- [../../endgame.md](../../endgame.md)
- [../../repo_map.md](../../repo_map.md)
- [../../method.md](../../method.md)
- [../doc_index.md](../doc_index.md)
- [../10_architecture/system_overview.md](../10_architecture/system_overview.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- [../10_architecture/data_flow.md](../10_architecture/data_flow.md)
- [../10_architecture/module_responsibilities.md](../10_architecture/module_responsibilities.md)
- [../10_architecture/storage_strategy.md](../10_architecture/storage_strategy.md)
- [../10_architecture/hot_paths_vs_orchestration.md](../10_architecture/hot_paths_vs_orchestration.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/feature_spec.md](../20_contracts/feature_spec.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Question Packet Status

There is no canonical active question packet required at phase activation.

A question packet should be opened only if implementation exposes a real blocker such as:

- a contradiction between `feature_spec`, `feature_set`, and the phase-01 `canonical_bar_set` contract
- a required typed-ID or lineage boundary that cannot be derived from the active contracts
- a point-in-time or warmup rule that cannot be settled from the locked feature contracts

Routine implementation uncertainty is not, by itself, a reason to open a packet.

## Scope In

- one bounded `feature_spec`
- one bounded feature family
- deterministic feature materialization from one compatible `canonical_bar_set`
- deterministic warmup behavior
- deterministic missing-input behavior for the bounded slice
- exact-key retrieval by `(ticker, timeframe, as_of_ts)` within one `feature_set`
- ordered time-range retrieval by `(ticker, timeframe, ts_start, ts_end)` within one `feature_set`
- feature-set manifest support
- typed-ID support for `feature_spec` and `feature_set`
- first-pass lineage registration for `feature_spec` and `feature_set`
- verification support for payload drift and lineage drift
- targeted fixtures and tests for the above

## Scope Out

- label generation
- dataset building
- split assignment
- train-only transforms such as fitted scaling, imputation, or encoding
- training
- prediction generation
- simulation
- cross-sectional feature families
- multi-timeframe joins
- generic transform-platform expansion beyond what is needed for the bounded slice

## Required Work Products

Phase 02 must produce all of the following:

1. one deterministic `feature_spec`  
2. one deterministic `feature_set`  
3. exact-key retrieval for feature rows  
4. ordered time-range retrieval for feature rows  
5. manifest and typed-ID support for `feature_set`  
6. lineage registration for `feature_spec` and `feature_set`  
7. verification support for feature-set truth  
8. tests proving correctness, retrieval, and deterministic rebuild behavior  

## Implementation Surfaces Expected To Move

This phase is expected to modify or create code primarily under:

- `app/feature_store/`
- `app/db/`
- `tests/feature_store/`
- `tests/fixtures/`

Supporting doc and review updates are allowed where required to keep the implementation aligned with contracts.

## Contract Focus

This phase is primarily responsible for making the following contracts executable:

- [../20_contracts/feature_spec.md](../20_contracts/feature_spec.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)

Do not casually weaken those contracts during implementation. If code uncovers a genuine contradiction, record it explicitly and resolve it intentionally.

## Required Architectural Boundaries

The implementation for this phase must preserve all of the following:

- `feature_spec` is a deterministic definition object
- `feature_set` is a deterministic semantic artifact
- `feature_set` derives from exactly one `canonical_bar_set` and one `feature_spec`
- point-in-time-safe feature semantics are enforced directly in code
- `feature_window_end_ts <= as_of_ts`
- warmup behavior is explicit and deterministic
- missing-input behavior is explicit and deterministic
- runtime provenance fields do not affect deterministic feature-set identity
- retrieval is typed-ID keyed and range-scan oriented
- no label, dataset, training, prediction, or simulation logic leaks into the phase

## Test Targets

At minimum, phase 02 must prove:

- fixed-fixture feature correctness
- point-in-time safety
- warmup behavior
- deterministic rebuild identity
- bad input-domain failure
- parent compatibility failure
- duplicate parent observation-key failure
- exact-key retrieval correctness
- ordered time-range retrieval correctness
- registry parent-edge correctness
- feature-set verification on both happy and corrupted paths

## Risks

The main risks in this phase are:

- letting the bounded slice widen into a generic transform platform
- weakening point-in-time semantics for convenience
- letting warmup behavior become implicit omission instead of declared policy
- leaking runtime provenance into deterministic feature-set identity
- making retrieval usable only for one happy-path artifact

## Questions For Chat

Use chat only if one of these remains unresolved after reading the active contracts:

1. Should future feature families promote a row-level typed ID before dataset-building begins?
2. When phase 02 expands beyond one feature family, should `feature_spec` support explicit intermediate-feature dependency graphs or continue requiring flat direct definitions only?
3. If cross-sectional features are introduced later, what exact peer-universe contract must be locked before implementation?

These are not blockers for the current bounded slice.

## Exit Criteria

Phase 02 is complete only when all of the following are true:

- one bounded `feature_spec` is implemented as a real deterministic definition object
- one compatible `canonical_bar_set` can be materialized end to end into a `feature_set`
- the resulting `feature_set` is deterministic across equivalent rebuilds
- warmup and missing-input behavior match the declared contract
- exact-key retrieval works on known fixtures
- ordered time-range retrieval works on known fixtures
- typed lineage and manifest discipline are strong enough for later label and dataset phases
- tests lock correctness, retrieval, and deterministic rebuild behavior
- no label, dataset, training, prediction, or simulation logic leaked into this phase

## Completion Evidence

To close phase 02, the repo should be able to show:

- one real deterministic `feature_spec`
- one compatible `canonical_bar_set` materialized into one `feature_set`
- exact-key retrieval on a known feature row
- ordered time-range retrieval on a known feature partition
- registry or manifest evidence that `feature_set` semantic identity remains distinct from runtime provenance
- tests that lock correctness, rebuild determinism, and verifier behavior

## Follow-On Phase Dependencies

Successful completion of phase 02 enables:

- phase 03 label generation
- later dataset building from reusable feature and label artifacts
- supervised-learning slices that do not recompute features ad hoc
