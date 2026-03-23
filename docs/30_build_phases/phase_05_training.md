- status: active
- canonical_for: phase_05_definition
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 05: Training

## Purpose

Phase 05 turns deterministic datasets into explicit training runs and durable model artifacts.

Its job is to prove that `rudedude` can train against reproducible datasets without collapsing model identity, run identity, metrics, and runtime provenance into one blob.

## Phase Status

Phase 05 is pending activation.

This file defines the intended implementation slice, but it does not control the repo until `current_phase.md` points at phase 05.

## Phase Goal

Implement the first training slice that can:

- define one deterministic `training_spec`
- execute one `training_run`
- materialize one `model_artifact`
- persist metrics and audit metadata
- preserve lineage back to one `dataset_build`

## Why This Phase Exists

Phase 04 produces reproducible supervised datasets.

Phase 05 exists because the repo needs proof that:

- training can consume those datasets without silently re-encoding data semantics
- model artifacts can be preserved as first-class outputs
- training metrics and runtime facts can be stored truthfully without polluting semantic identity
- later prediction work can rely on explicit model provenance instead of ad hoc checkpoints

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
- [../20_contracts/training_spec.md](../20_contracts/training_spec.md)
- [../20_contracts/training_runs.md](../20_contracts/training_runs.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Question Packet Status

This phase should open a question packet only if one of the following cannot be settled from the active contracts:

- model-artifact identity cannot be classified cleanly as execution-derived for the first slice
- minimum mandatory training metrics cannot be chosen without broadening into experiment-management design
- train-only transform handling cannot be scoped without reopening feature or dataset boundaries

Routine uncertainty about the best first model family is not, by itself, a blocker.

## Scope In

- one bounded `training_spec`
- one bounded `training_run`
- one bounded `model_artifact`
- metric persistence
- lineage to `dataset_build`
- manifest and typed-ID support required for the slice

## Scope Out

- batch prediction generation
- simulation
- portfolio logic
- hyperparameter search frameworks
- broad experiment orchestration beyond the first bounded run slice

## Required Work Products

Phase 05 must produce all of the following:

1. one deterministic `training_spec`  
2. one bounded `training_run`  
3. one durable `model_artifact`  
4. persisted training metrics  
5. lineage to `dataset_build`  
6. tests proving metadata completeness and metric persistence  

## Implementation Surfaces Expected To Move

This phase is expected to modify or create code primarily under:

- `app/training/`
- `app/db/`
- `tests/training/`

## Contract Focus

This phase is primarily responsible for making the following contracts executable:

- [../20_contracts/training_spec.md](../20_contracts/training_spec.md)
- [../20_contracts/training_runs.md](../20_contracts/training_runs.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Required Architectural Boundaries

The implementation for this phase must preserve all of the following:

- `training_spec` is a deterministic definition object
- `training_run` is execution-scoped
- `model_artifact` is execution-derived unless a later contract promotes deterministic model identity
- train-only transforms live here, not in feature or dataset layers
- training metrics are attached to the run, not confused with artifact identity
- no prediction or simulation logic leaks into the phase

## Test Targets

At minimum, phase 05 must prove:

- metadata completeness
- metric persistence
- lineage to `dataset_build`
- train-only transform provenance where applicable
- truthful distinction between `training_run` and `model_artifact`

## Risks

The main risks in this phase are:

- mixing training-time transforms into feature or dataset phases
- collapsing `training_run` and `model_artifact` identity
- failing to preserve enough provenance for later prediction reproducibility

## Questions For Chat

Use chat only if one of these remains unresolved after reading the active contracts:

1. Should the first training slice treat model artifacts as execution-derived only, or is there any reason to promote deterministic model identity earlier?
2. What minimum training metrics must be mandatory for the first bounded training slice?
3. Should the first training slice include train-only transform fitting, or should the first run be model-only to keep the boundary maximally narrow?

## Exit Criteria

Phase 05 is complete only when all of the following are true:

- one bounded `training_spec` is implemented
- one reproducible `training_run` can execute from one `dataset_build`
- one durable `model_artifact` is materialized
- metrics and run metadata are persisted truthfully
- lineage to the source `dataset_build` is explicit
- no prediction or simulation logic leaked into this phase

## Completion Evidence

To close phase 05, the repo should be able to show:

- one real deterministic `training_spec`
- one successful `training_run`
- one durable `model_artifact`
- persisted metrics on the run
- explicit lineage back to one `dataset_build`
- tests that lock run truthfulness and artifact persistence

## Follow-On Phase Dependencies

Successful completion of phase 05 enables:

- phase 06 prediction artifacts
- later offline evaluation that depends on explicit model and run provenance
