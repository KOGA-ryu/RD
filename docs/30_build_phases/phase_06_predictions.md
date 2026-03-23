- status: active
- canonical_for: phase_06_definition
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 06: Predictions

## Purpose

Phase 06 turns model artifacts and explicit input datasets into durable prediction artifacts.

Its job is to prove that `rudedude` can score inputs reproducibly without collapsing predictions into direct trade actions or hiding model/input provenance.

## Phase Status

Phase 06 is active.

This file now controls the repo together with `current_phase.md`, the active task brief, and the active review surface.

## Phase Goal

Implement the first prediction slice that can:

- define one deterministic `prediction_spec`
- execute one `prediction_run`
- materialize one `prediction_artifact`
- support retrieval over prediction rows and manifests
- preserve lineage to the source model artifact and input dataset

## Why This Phase Exists

Phase 05 produces explicit model artifacts and truthful training provenance.

Phase 06 exists because later evaluation and simulation work must consume durable prediction outputs rather than hidden model code. The repo needs proof that:

- prediction generation can be separated from training
- scoring inputs and outputs can be preserved as first-class artifacts
- downstream systems can depend on prediction rows without recomputing or rerunning models ad hoc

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
- [../20_contracts/prediction_spec.md](../20_contracts/prediction_spec.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/training_runs.md](../20_contracts/training_runs.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Question Packet Status

This phase should open a question packet only if one of the following cannot be settled from the active contracts:

- the first bounded prediction payload cannot be specified without coupling to simulation needs
- deterministic versus execution-derived prediction identity remains unclear for the first slice
- retrieval shape cannot be chosen without broadening into portfolio or evaluation requirements

Routine uncertainty about the best first model-output family is not, by itself, a blocker.

## Scope In

- one bounded `prediction_spec`
- one bounded `prediction_run`
- one durable `prediction_artifact`
- prediction retrieval
- lineage to model artifact and input dataset

## Scope Out

- simulation
- portfolio logic
- live serving
- broker or exchange integration

## Required Work Products

Phase 06 must produce all of the following:

1. one deterministic `prediction_spec`  
2. one bounded `prediction_run`  
3. one durable `prediction_artifact`  
4. retrieval over prediction outputs  
5. lineage to input model and dataset artifacts  
6. tests proving lineage, retrieval, and reproducibility behavior  

## Implementation Surfaces Expected To Move

This phase is expected to modify or create code primarily under:

- `app/predictions/`
- `app/db/`
- `tests/predictions/`

## Contract Focus

This phase is primarily responsible for making the following contracts executable:

- [../20_contracts/prediction_spec.md](../20_contracts/prediction_spec.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/training_runs.md](../20_contracts/training_runs.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Required Architectural Boundaries

The implementation for this phase must preserve all of the following:

- predictions are separate from trades
- prediction artifacts are derived from explicit model and input dataset artifacts
- runtime scoring metadata does not define prediction semantic identity unless the contract says so
- no simulation or portfolio logic leaks into the phase

## Test Targets

At minimum, phase 06 must prove:

- lineage to model and dataset artifacts
- retrieval correctness
- deterministic rebuild where declared
- absence of trade or action assumptions

## Risks

The main risks in this phase are:

- prediction outputs being treated as implicit trade instructions
- hiding input dataset or model provenance
- coupling prediction generation directly to simulation logic

## Questions For Chat

Use chat only if one of these remains unresolved after reading the active contracts:

1. What is the smallest acceptable prediction payload for the first slice: score only, score plus rank, or score plus threshold class?
2. Should deterministic identity for the first `prediction_artifact` depend only on semantic output payload, or also on execution-scoped parent identity?
3. What retrieval shapes are mandatory for downstream simulation: exact key only, ordered range, or grouped-by-date batches?

## Exit Criteria

Phase 06 is complete only when all of the following are true:

- one bounded `prediction_spec` is implemented
- one `prediction_run` can execute from explicit model and dataset inputs
- one durable `prediction_artifact` is materialized
- retrieval works on known fixtures
- lineage to model and dataset artifacts is explicit
- no simulation or portfolio logic leaked into this phase

## Completion Evidence

To close phase 06, the repo should be able to show:

- one real deterministic `prediction_spec`
- one successful `prediction_run`
- one durable `prediction_artifact`
- retrieval over known prediction rows
- explicit lineage back to the input model artifact and input dataset
- tests that lock payload truth and retrieval behavior

## Follow-On Phase Dependencies

Successful completion of phase 06 enables:

- phase 07 simulation
- later offline and portfolio evaluation from durable prediction artifacts
