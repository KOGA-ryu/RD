- status: active
- canonical_for: phase_07_definition
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 07: Simulation

## Purpose

Phase 07 turns prediction artifacts into explicit simulation runs and portfolio evaluation outputs.

Its job is to prove that `rudedude` can evaluate decision logic downstream of predictions without collapsing simulation into training or prediction generation.

## Phase Status

Phase 07 is pending activation.

This file defines the intended implementation slice, but it does not control the repo until `current_phase.md` points at phase 07.

## Phase Goal

Implement the first simulation slice that can:

- define one deterministic `simulation_spec`
- execute one `simulation_run`
- consume one `prediction_artifact`
- materialize simulation outputs and evaluation metrics
- preserve lineage to predictions and replay market data

## Why This Phase Exists

Phase 06 produces durable prediction artifacts.

Phase 07 exists because the repo needs proof that:

- evaluation consumes predictions rather than raw model code
- fill logic and portfolio updates can be made explicit and reviewable
- evaluation outputs can be preserved as first-class artifacts without contaminating prediction semantics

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
- [../20_contracts/simulation_spec.md](../20_contracts/simulation_spec.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Question Packet Status

This phase should open a question packet only if one of the following cannot be settled from the active contracts:

- the first fill model cannot be chosen without silently assuming deployability or live-trading behavior
- mandatory simulation outputs cannot be chosen without broadening into analytics-platform design
- replay-market-data lineage cannot be resolved deterministically from prediction parents

Routine uncertainty about the most realistic fill model is not, by itself, a blocker.

## Scope In

- one bounded `simulation_spec`
- one bounded `simulation_run`
- fill logic
- portfolio state updates
- evaluation metrics
- lineage to prediction artifacts and replay market data

## Scope Out

- model training
- prediction generation
- live execution
- broker integration

## Required Work Products

Phase 07 must produce all of the following:

1. one deterministic `simulation_spec`  
2. one bounded `simulation_run`  
3. durable simulation outputs and metrics  
4. lineage to prediction artifacts and replay market data  
5. tests proving fill correctness and metric reproducibility  

## Implementation Surfaces Expected To Move

This phase is expected to modify or create code primarily under:

- `app/simulation/`
- `app/db/`
- `tests/simulation/`

## Contract Focus

This phase is primarily responsible for making the following contracts executable:

- [../20_contracts/simulation_spec.md](../20_contracts/simulation_spec.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)

## Required Architectural Boundaries

The implementation for this phase must preserve all of the following:

- simulation consumes prediction artifacts, not raw model code
- fills and portfolio updates are simulation concerns, not prediction concerns
- simulation metrics do not redefine prediction or model identity
- no live execution logic leaks into the phase

## Test Targets

At minimum, phase 07 must prove:

- input validation
- fill correctness
- portfolio update correctness
- metric reproducibility
- lineage correctness

## Risks

The main risks in this phase are:

- coupling simulation directly to model code instead of prediction artifacts
- mixing simulation metrics with prediction generation semantics
- leaving fill rules implicit

## Questions For Chat

Use chat only if one of these remains unresolved after reading the active contracts:

1. What is the first bounded fill model: next-bar open, same-bar close, or conservative delayed fill?
2. Which simulation metrics are mandatory for the first slice versus deferrable?
3. Does the first simulation slice need portfolio state materialization beyond summary metrics, or is summary-only sufficient?

## Exit Criteria

Phase 07 is complete only when all of the following are true:

- one bounded `simulation_spec` is implemented
- one `simulation_run` can consume explicit prediction artifacts
- fill and portfolio update rules are explicit
- simulation outputs and metrics are durable
- lineage to predictions and market data is explicit
- no live execution logic leaked into this phase

## Completion Evidence

To close phase 07, the repo should be able to show:

- one real deterministic `simulation_spec`
- one successful `simulation_run`
- durable outputs for fills, positions, or equivalent declared simulation payloads
- durable summary metrics
- explicit lineage back to the input `prediction_artifact` and replay market data
- tests that lock fill behavior and evaluation reproducibility

## Follow-On Phase Dependencies

Successful completion of phase 07 enables:

- broader evaluation workflows
- final lineage and registry completion across the full artifact graph
