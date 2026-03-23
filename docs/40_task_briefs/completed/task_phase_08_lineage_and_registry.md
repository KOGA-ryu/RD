- status: active
- canonical_for: phase_08_lineage_and_registry_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase 08 Implementation Packet

## Objective

Implement the final bounded lineage and registry completion slice so the full implemented artifact graph can be traversed, audited, and rebuild-checked without relying on local path conventions or hidden storage assumptions.

## Why This Task Exists

Phases 01 through 07 established the real artifact chain in code:

- market data
- features
- labels
- datasets
- training
- predictions
- simulation

This slice exists now because the repo needs one final pass that proves the whole graph is complete and queryable as lineage, not just as a pile of adjacent phase-local implementations.

## Phase

- current phase control: [../../../current_phase.md](../../../current_phase.md)
- phase doc: [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- accepted review: [../../60_reviews/accepted/review_phase_08_lineage_and_registry.md](../../60_reviews/accepted/review_phase_08_lineage_and_registry.md)
- related question packet, if any: none

## Task Class

- code-bearing

Allowed secondary work:

- narrow control-surface sync only where required to keep lineage-completion work aligned with canonical contracts

## Scope

### In Scope

- typed-ID coverage completion across all implemented first-class object classes
- manifest coverage completion across all implemented first-class artifact classes
- validated direct parent links across the implemented artifact graph
- registry traversal helpers across the implemented graph
- rebuild and audit verification support across the implemented graph
- targeted tests for the above

### Out Of Scope

- redefining upstream phase semantics
- widening into new market, feature, label, dataset, training, prediction, or simulation mechanics
- replacing concrete artifact modules with abstract registry theory

## Canonical Inputs

- [../../../current_phase.md](../../../current_phase.md)
- [../../30_build_phases/phase_08_lineage_and_registry.md](../../30_build_phases/phase_08_lineage_and_registry.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../20_contracts/feature_store.md](../../20_contracts/feature_store.md)
- [../../20_contracts/label_store.md](../../20_contracts/label_store.md)
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)

## Contracts Touched

- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md): rely only unless a real completion gap appears
- [../../20_contracts/lineage_registry.md](../../20_contracts/lineage_registry.md): rely only unless a real completion gap appears
- upstream artifact contracts across implemented phases: rely only unless a real completion gap appears

## Files Expected To Change

- `app/market_data/lineage_registry.py`
- `app/db/schema.sql`
- `app/`
- `tests/`

## Files Not Expected To Change

- bounded phase mechanics in earlier artifact families, except where lineage completion exposes a real missing field or parent-link gap

## Constraints

- direct semantic parents must remain distinct from materialization provenance
- runtime storage references must stay out of semantic identity
- rebuild checks must use canonical semantic payloads, not local path conventions
- phase 08 must not silently rewrite earlier phase boundaries
- retrieval additions should extend existing typed-ID surfaces, not replace them with generic opaque graph APIs

## Locked First-Slice Decisions

The first bounded lineage-completion slice is locked as follows.

### Object families that must be covered

Complete the lineage and manifest surface for the implemented first-class classes:

- `raw_market_data_batch`
- `canonical_bar_spec`
- `canonical_bar_set`
- `import_run`
- `rejected_raw_row_log`
- `feature_spec`
- `feature_set`
- `label_spec`
- `label_set`
- `dataset_spec`
- `split_config`
- `dataset_build`
- `training_spec`
- `training_run`
- `model_artifact`
- `prediction_spec`
- `prediction_run`
- `prediction_artifact`
- `simulation_spec`
- `simulation_run`

### First public registry surface

The first phase-08 public surface must support at minimum:

- exact registry entry lookup by typed ID
- direct parent listing by child typed ID
- direct child listing by parent typed ID
- materialization record listing by typed ID
- one rebuild-verification helper over the implemented graph

### First rebuild boundary

The first rebuild check may be implemented as:

- one generic graph verification helper

or

- one thin generic dispatcher over class-specific verification helpers

but it must prove rebuild truth without redefining phase-local artifact semantics.

## Retrieval Surface Required In The First Slice

- `get_lineage_registry_entry(typed_id)`
- `list_lineage_parents(child_typed_id)`
- `list_lineage_children(parent_typed_id, child_object_class=None)`
- `list_lineage_materializations(typed_id)`
- `verify_lineage_graph(limit=None or root_typed_id=None)`

## Registry Surface Required In The First Slice

Phase 08 must leave the repo able to show:

- complete first-class registry entry coverage
- complete direct parent-edge coverage
- complete materialization-record coverage where required by existing phase contracts
- no remaining first-class artifact family that can only be understood by filesystem convention

## Required Test Surface

The first slice must include targeted tests for:

- stable typed-ID derivation across implemented object classes
- manifest coverage completeness across implemented artifact classes
- parent-edge completeness across the implemented graph
- direct lineage traversal correctness
- rebuild-verification correctness
- detection of at least one corrupted parent link and one corrupted manifest linkage

## Acceptance Boundary

This task is complete only when:

- the implemented artifact graph is fully traversable through typed lineage
- manifest and typed-ID coverage is complete across implemented first-class classes
- rebuild verification works across the implemented graph
- targeted tests prove lineage completeness without widening into new phase mechanics
