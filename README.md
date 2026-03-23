- status: active
- canonical_for: repo_entry
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# rudedude

`rudedude` is an ML-first market-data platform built as a docs-first repository.

Its job is to turn raw historical market data into a controlled artifact graph for:

- canonical market-data normalization
- point-in-time-safe feature generation
- point-in-time-safe label generation
- supervised dataset assembly
- lineage-complete training and model artifacts
- durable prediction artifacts
- deterministic simulation runs

This file is the repo entry point. It should stay short and route readers to the canonical docs rather than duplicating them.

## Start Here

Read in this order:

1. [docs/doc_index.md](docs/doc_index.md)
2. [endgame.md](endgame.md)
3. [current_phase.md](current_phase.md)
4. [docs/00_mission/project_brief.md](docs/00_mission/project_brief.md)
5. [roadmap.md](roadmap.md)
6. [repo_map.md](repo_map.md)
7. [method.md](method.md)

## Current Status

- no active numbered build phase
- latest accepted phase: [docs/30_build_phases/phase_08_lineage_and_registry.md](docs/30_build_phases/phase_08_lineage_and_registry.md)
- latest completed task brief: [docs/40_task_briefs/completed/task_phase_08_lineage_and_registry.md](docs/40_task_briefs/completed/task_phase_08_lineage_and_registry.md)
- latest accepted review: [docs/60_reviews/accepted/review_phase_08_lineage_and_registry.md](docs/60_reviews/accepted/review_phase_08_lineage_and_registry.md)

## Fast Paths

### Project meaning

- endgame: [endgame.md](endgame.md)
- project brief: [docs/00_mission/project_brief.md](docs/00_mission/project_brief.md)
- success criteria: [docs/00_mission/success_criteria.md](docs/00_mission/success_criteria.md)

### Architecture

- system overview: [docs/10_architecture/system_overview.md](docs/10_architecture/system_overview.md)
- artifact lineage: [docs/10_architecture/artifact_lineage.md](docs/10_architecture/artifact_lineage.md)
- data flow: [docs/10_architecture/data_flow.md](docs/10_architecture/data_flow.md)

### Core contracts

- canonical bars: [docs/20_contracts/canonical_bars.md](docs/20_contracts/canonical_bars.md)
- feature store: [docs/20_contracts/feature_store.md](docs/20_contracts/feature_store.md)
- label store: [docs/20_contracts/label_store.md](docs/20_contracts/label_store.md)
- dataset builder: [docs/20_contracts/dataset_builder.md](docs/20_contracts/dataset_builder.md)
- training runs: [docs/20_contracts/training_runs.md](docs/20_contracts/training_runs.md)
- prediction artifacts: [docs/20_contracts/prediction_artifacts.md](docs/20_contracts/prediction_artifacts.md)
- simulation runs: [docs/20_contracts/simulation_runs.md](docs/20_contracts/simulation_runs.md)
- typed IDs: [docs/20_contracts/typed_ids.md](docs/20_contracts/typed_ids.md)

## Working Rule

If two docs appear to disagree, start with [docs/doc_index.md](docs/doc_index.md) and follow the canonical file for that subject.

The README is an entrypoint, not the final authority for detailed semantics.
