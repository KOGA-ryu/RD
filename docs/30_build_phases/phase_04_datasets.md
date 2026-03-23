- status: active
- canonical_for: phase_04_definition
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 04: Dataset Builder

## Purpose

Phase 04 joins compatible feature and label artifacts into reproducible supervised-learning datasets.

Its job is to prove that `rudedude` can build leakage-safe, time-aware dataset artifacts without dragging training logic into the dataset layer.

## Phase Status

Phase 04 is pending activation.

This file defines the intended implementation slice, but it does not control the repo until `current_phase.md` points at phase 04.

## Phase Goal

Implement the first dataset-building slice that can:

- define one deterministic `dataset_spec`
- apply one time-aware `split_config`
- join one compatible `feature_set` and one compatible `label_set`
- materialize one deterministic `dataset_build`
- preserve `observation_id`, primary-row, and fold-membership discipline

## Why This Phase Exists

Phases 02 and 03 produce reusable feature and label artifacts.

Phase 04 exists because later training and prediction work must not rebuild those parents ad hoc. The repo needs proof that:

- feature and label parents can be joined deterministically
- time-aware split assignment can be executed without future leakage
- one dataset artifact can capture both row payload and split membership cleanly
- dataset identity can remain stable across equivalent rebuilds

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
- [../20_contracts/dataset_spec.md](../20_contracts/dataset_spec.md)
- [../20_contracts/split_config.md](../20_contracts/split_config.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Question Packet Status

This phase should open a question packet only if one of the following cannot be settled from the active contracts:

- the first split family cannot be chosen without broadening into training policy
- feature and label row-grain compatibility cannot be established deterministically
- `observation_id` semantics conflict with split-membership or primary-row semantics

Routine uncertainty about which first split family is most useful is not, by itself, a blocker.

## Scope In

- one bounded `dataset_spec`
- one bounded `split_config`
- strict feature-label alignment
- deterministic primary-row materialization
- deterministic fold-membership materialization
- deterministic `observation_id` behavior
- exact retrieval by `dataset_build_id` and `observation_id`
- typed-ID and lineage support required for the slice

## Scope Out

- training
- model fitting
- train-only transforms
- prediction generation
- simulation
- portfolio evaluation
- broad dataset family expansion beyond the first bounded slice

## Required Work Products

Phase 04 must produce all of the following:

1. one deterministic `dataset_spec`  
2. one deterministic `split_config` implementation slice  
3. one deterministic `dataset_build`  
4. primary-row and fold-membership materialization  
5. retrieval by `dataset_build_id` and `observation_id`  
6. typed-ID, manifest, and lineage support  
7. tests proving alignment, split correctness, and reproducibility  

## Implementation Surfaces Expected To Move

This phase is expected to modify or create code primarily under:

- `app/dataset_builder/`
- `app/db/`
- `tests/dataset_builder/`
- `tests/fixtures/`

## Contract Focus

This phase is primarily responsible for making the following contracts executable:

- [../20_contracts/dataset_spec.md](../20_contracts/dataset_spec.md)
- [../20_contracts/split_config.md](../20_contracts/split_config.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Required Architectural Boundaries

The implementation for this phase must preserve all of the following:

- dataset rows are built from reusable feature and label artifacts, not recomputed ad hoc
- split assignment is time-aware only
- `observation_id` is deterministic within one `dataset_build`
- primary rows and fold memberships remain separate payload components
- no training, prediction, or simulation logic leaks into the phase

## Test Targets

At minimum, phase 04 must prove:

- alignment correctness
- null and eligibility behavior
- duplicate-key rejection
- split assignment correctness
- deterministic `observation_id` behavior
- dataset reproducibility

## Risks

The main risks in this phase are:

- mixing split logic into feature or label semantics
- allowing duplicate joined observation keys to collapse silently
- letting training-time transforms leak into dataset materialization
- weakening time-aware split guarantees for convenience

## Questions For Chat

Use chat only if one of these remains unresolved after reading the active contracts:

1. What is the first bounded split family: single holdout, rolling fold, or purged walk-forward?
2. Should the first dataset slice materialize both primary rows and fold memberships immediately, or can one be temporarily deferred without violating the contract?
3. What exact null-handling policy should be locked for the first dataset slice if feature and label parents disagree on row availability?

## Exit Criteria

Phase 04 is complete only when all of the following are true:

- one bounded `dataset_spec` is implemented as a real deterministic definition object
- one bounded `split_config` is executed under time-aware rules
- one compatible `feature_set` and `label_set` can be joined into a deterministic `dataset_build`
- deterministic `observation_id` behavior is preserved
- dataset retrieval works on known fixtures
- typed lineage and manifest discipline are strong enough for later training phases
- tests lock alignment, split correctness, and reproducibility
- no training, prediction, or simulation logic leaked into this phase

## Completion Evidence

To close phase 04, the repo should be able to show:

- one real deterministic `dataset_spec`
- one real deterministic `split_config`
- one `dataset_build` produced from one compatible feature parent and one compatible label parent
- primary-row retrieval on a known `observation_id`
- fold-membership retrieval on a known split/fold
- tests that lock alignment, split correctness, and reproducibility

## Follow-On Phase Dependencies

Successful completion of phase 04 enables:

- phase 05 training runs
- later prediction and simulation slices built on reproducible datasets
