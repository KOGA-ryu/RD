- status: active
- canonical_for: phase_08_definition
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 08: Lineage And Registry Completion

## Purpose

Phase 08 finishes typed-ID, manifest, and registry behavior across the full artifact graph after the earlier phases have made the real artifact chain concrete.

Its job is to close remaining lineage and rebuild gaps without redefining upstream artifact semantics by accident.

## Phase Status

Phase 08 is pending activation.

This file defines the intended implementation slice, but it does not control the repo until `current_phase.md` points at phase 08.

## Phase Goal

Implement the final lineage and registry slice that can:

- complete typed-ID coverage across the artifact graph
- complete manifest coverage across the artifact graph
- validate direct parent links consistently
- support rebuild and audit traversal over all first-class artifacts and runs

## Why This Phase Exists

Earlier phases establish the actual artifact graph in code.

Phase 08 exists because the repo still needs proof that:

- typed identity is complete across all first-class objects
- registry traversal works across the whole implemented graph
- rebuild and audit checks do not depend on local path conventions or storage accidents
- lineage completion does not silently rewrite earlier phase semantics

## Canonical Inputs

This phase is governed by:

- [../../current_phase.md](../../current_phase.md)
- [../../endgame.md](../../endgame.md)
- [../../repo_map.md](../../repo_map.md)
- [../../method.md](../../method.md)
- [../doc_index.md](../doc_index.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- [../10_architecture/system_overview.md](../10_architecture/system_overview.md)
- [../10_architecture/data_flow.md](../10_architecture/data_flow.md)
- [../10_architecture/module_responsibilities.md](../10_architecture/module_responsibilities.md)
- [../10_architecture/storage_strategy.md](../10_architecture/storage_strategy.md)
- [../10_architecture/hot_paths_vs_orchestration.md](../10_architecture/hot_paths_vs_orchestration.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/training_runs.md](../20_contracts/training_runs.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)

## Question Packet Status

This phase should open a question packet only if one of the following cannot be settled from the active contracts:

- one or more implemented object classes still lacks a clear identity family
- generic rebuild verification cannot be defined without contradicting earlier phase-specific verification rules
- the minimum acceptable public lineage traversal API cannot be chosen without reopening architecture questions

Routine uncertainty about how polished the final registry surface should be is not, by itself, a blocker.

## Scope In

- ID generation completion
- manifest completion
- parent-link validation
- registry traversal helpers
- rebuild checks
- cross-artifact lineage verification

## Scope Out

- redefining upstream artifact semantics
- changing earlier phase boundaries just because registry work is late
- replacing concrete artifact implementations with abstract registry theory

## Required Work Products

Phase 08 must produce all of the following:

1. completed typed-ID coverage across all first-class object classes  
2. completed manifest coverage across all first-class artifact classes  
3. validated direct parent links across the artifact graph  
4. rebuild and audit traversal support across the full graph  
5. tests proving stable ID derivation, parent-link completeness, and rebuild checks  

## Implementation Surfaces Expected To Move

This phase is expected to modify or create code primarily under:

- `app/lineage/` or equivalent registry surface
- `app/db/`
- `tests/lineage/`
- supporting artifact modules across earlier phases where gaps remain

## Contract Focus

This phase is primarily responsible for making the following contracts executable:

- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)
- [../20_contracts/lineage_registry.md](../20_contracts/lineage_registry.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- upstream artifact contracts for every implemented phase

## Required Architectural Boundaries

The implementation for this phase must preserve all of the following:

- direct semantic parent links remain distinct from materialization provenance
- storage references remain runtime metadata, not semantic identity
- registry completion must not silently redefine earlier artifact semantics
- rebuild checks must use canonical semantic fields, not local path assumptions

## Test Targets

At minimum, phase 08 must prove:

- stable ID derivation
- parent-link completeness
- manifest coverage completeness
- rebuild checks
- lineage traversal correctness

## Risks

The main risks in this phase are:

- retroactively changing earlier artifact identities
- turning lineage completion into a stealth architecture rewrite
- overfitting registry behavior to one storage backend

## Questions For Chat

Use chat only if one of these remains unresolved after reading the active contracts:

1. Which remaining artifact classes, if any, still need execution-derived versus deterministic identity clarified?
2. Should rebuild checks be artifact-class-specific or exposed as one generic registry verification surface?
3. What minimum lineage traversal API is sufficient before phase 08 can honestly close?

## Exit Criteria

Phase 08 is complete only when all of the following are true:

- every implemented first-class object class has the required typed-ID behavior
- every implemented first-class artifact class has the required manifest behavior
- direct parent links are complete and validated
- rebuild and audit traversal work across the implemented graph
- tests lock stable ID derivation, parent-link completeness, and rebuild checks
- no earlier artifact contract was silently redefined during registry completion

## Completion Evidence

To close phase 08, the repo should be able to show:

- a complete typed-ID map across implemented object classes
- registry traversal from later artifacts back to their direct semantic parents
- rebuild verification across the implemented graph
- tests that lock ID stability, parent-link completeness, and traversal correctness

## Follow-On Phase Dependencies

Successful completion of phase 08 enables:

- final project hardening toward the declared endgame
- broader review, optimization, and acceptance work without lineage ambiguity
