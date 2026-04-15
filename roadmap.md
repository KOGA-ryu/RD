- status: active
- canonical_for: roadmap
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Roadmap

## Purpose

This file defines the historical binding phase order for `rudedude`.

It is a sequencing and status document, not a mission doc, architecture doc, or task brief. Use:

- `docs/10_architecture/current_control_state.md` for what is active right now
- `docs/10_architecture/program_map.md` for the live forward roadmap
- `docs/30_build_phases/` for per-phase scope and exit criteria
- active task briefs and reviews for immediate execution control

This file is no longer the live forward roadmap.

## Status Summary

### Completed

- `phase 00`: repo skeleton and doc operating system

Phase 00 established the repo’s control plane, hardened the core contract layer, aligned the architecture layer, and prepared the repo to begin bounded code-bearing work.

### Completed Build Sequence

1. [phase_01_market_data.md](docs/30_build_phases/phase_01_market_data.md)
2. [phase_02_features.md](docs/30_build_phases/phase_02_features.md)
3. [phase_03_labels.md](docs/30_build_phases/phase_03_labels.md)
4. [phase_04_datasets.md](docs/30_build_phases/phase_04_datasets.md)
5. [phase_05_training.md](docs/30_build_phases/phase_05_training.md)
6. [phase_06_predictions.md](docs/30_build_phases/phase_06_predictions.md)
7. [phase_07_simulation.md](docs/30_build_phases/phase_07_simulation.md)
8. [phase_08_lineage_and_registry.md](docs/30_build_phases/phase_08_lineage_and_registry.md)

### Current Control State

- there is no active numbered build phase
- the old phase stack is historical
- live forward control now lives in [docs/10_architecture/program_map.md](docs/10_architecture/program_map.md)
- any next work should be framed as hardening or endgame review, not phase 09

## Phase Order

The intended phase order is:

1. `phase 00`: repo skeleton and doc operating system  
2. `phase 01`: market data foundation  
3. `phase 02`: feature artifacts  
4. `phase 03`: label artifacts  
5. `phase 04`: dataset builds  
6. `phase 05`: training runs and model artifacts  
7. `phase 06`: prediction artifacts  
8. `phase 07`: simulation runs  
9. `phase 08`: lineage and registry implementation  

This order is binding unless deliberately changed in this file and reflected in the relevant phase-control docs.

## Dependency Logic

The phase order is not arbitrary.

- phase 00 establishes the repo control plane and canonical docs
- phase 01 provides the first trusted artifact lane for raw ingest, import execution, rejection audit, canonicalization, and canonical bar retrieval
- phase 02 depends on stable canonical bars and the feature-spec/feature-store surface
- phase 03 depends on stable canonical bars and the label-spec/label-store surface
- phase 04 depends on stable feature and label artifacts plus `dataset_spec` and `split_config`
- phase 05 depends on stable `dataset_build` semantics and fold-membership semantics
- phase 06 depends on stable training outputs and model-artifact boundaries
- phase 07 depends on stable prediction artifacts, including prediction-availability timing
- phase 08 depends on at least one end-to-end artifact chain being concrete enough to validate registry behavior against real manifests

## Transition Rules

### What makes a phase active

A phase becomes active only when all of the following are aligned:

- `current_phase.md`
- the phase doc in `docs/30_build_phases/`
- the active task brief
- the active review

Queued status in this roadmap is not enough by itself.

### What closes a phase

A phase closes only when its phase doc exit criteria are met and the next phase has a bounded active control surface ready to take over.

### What later-phase docs are allowed to do

Later-phase docs may be drafted or refined early for planning purposes, but they must not be treated as authorization to start implementation work out of order.

## Current Strategic Focus

The numbered build-phase sequence is complete.

The immediate goal is no longer a new phase buildout. It is to hold the repo in a truthful mature-program state and support hardening, frontier work, and endgame review without reopening accepted phase mechanics casually.

## Control Notes

- This file tracks phase status and ordering only.
- It should not duplicate `repo_map.md`.
- It should not duplicate `endgame.md`.
- It should not replace `docs/10_architecture/current_control_state.md`.
- It should not replace `docs/10_architecture/program_map.md`.
- If any of those files disagree with this one, treat the disagreement as a control-surface bug and resolve it explicitly.
