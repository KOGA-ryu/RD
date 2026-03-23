- status: scratch
- canonical_for: scratch_phase_file_map
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-23
- owner: shared

# Phase File Map

## Purpose

Scratch file map for review and handoff.

This file is not canonical control.
Use it to see which files belong to which implemented build phase, with a brief description of what each file does, why it exists, and how large it is.

Canonical control still lives in:

- [current_phase.md](current_phase.md)
- [docs/doc_index.md](docs/doc_index.md)

Size notes:

- sizes below are raw bytes
- large files are usually the best candidates for selective review rather than first-pass full reads

## Phase 01: Market Data

- [app/market_data/__init__.py](app/market_data/__init__.py) — 2893 B
  - public market-data package surface
  - canonical ownership moved here in phase 01
- [app/market_data/import_runner.py](app/market_data/import_runner.py) — 20233 B
  - bounded import execution path
  - core phase-01 market-data orchestration
- [app/market_data/canonical_bar_spec.py](app/market_data/canonical_bar_spec.py) — 940 B
  - first-class canonical bar spec object
  - phase-01 semantic identity cleanup
- [app/market_data/ids.py](app/market_data/ids.py) — 2296 B
  - typed IDs and shared hashing for market-data artifacts
  - phase-01 typed-ID closure
- [app/market_data/artifact_models.py](app/market_data/artifact_models.py) — 3052 B
  - typed summaries for market-data artifacts
  - phase-01 artifact read surface
- [app/market_data/artifact_retrieval.py](app/market_data/artifact_retrieval.py) — 7461 B
  - public artifact-backed read API
  - phase-01 retrieval shaping
- [app/market_data/artifact_verification.py](app/market_data/artifact_verification.py) — 22109 B
  - completed-run verification across DB, manifests, and payloads
  - phase-01 hardening
- [app/market_data/artifacts.py](app/market_data/artifacts.py) — 28329 B
  - artifact write/read helpers for raw batches, canonical bars, rejected rows, and import runs
  - phase-01 durable artifact lane
- [app/market_data/lineage_registry.py](app/market_data/lineage_registry.py) — 42171 B
  - first-pass lineage registry introduced in phase 01
  - later extended in phase 08
- [app/market_data/ingest/discover.py](app/market_data/ingest/discover.py) — 300 B
  - canonical ingest discovery stage
  - phase-01 ownership cleanup
- [app/market_data/ingest/load.py](app/market_data/ingest/load.py) — 1597 B
  - canonical ingest load stage
  - phase-01 ownership cleanup
- [app/market_data/ingest/normalize.py](app/market_data/ingest/normalize.py) — 1491 B
  - canonical normalization stage
  - phase-01 ownership cleanup
- [app/market_data/ingest/parse.py](app/market_data/ingest/parse.py) — 308 B
  - canonical parse stage
  - phase-01 ownership cleanup
- [app/market_data/ingest/report.py](app/market_data/ingest/report.py) — 637 B
  - ingest reporting stage
  - phase-01 ownership cleanup
- [app/market_data/ingest/validate.py](app/market_data/ingest/validate.py) — 2958 B
  - ingest validation stage
  - phase-01 ownership cleanup
- [app/market_data/retrieval/price_bars.py](app/market_data/retrieval/price_bars.py) — 2864 B
  - canonical bar exact/range retrieval
  - phase-01 retrieval contract
- [app/market_data/retrieval/import_runs.py](app/market_data/retrieval/import_runs.py) — 2781 B
  - import-run retrieval
  - phase-01 compatibility-surface cleanup
- [app/market_data/retrieval/rejected_rows.py](app/market_data/retrieval/rejected_rows.py) — 1542 B
  - rejected-row retrieval
  - phase-01 audit retrieval
- [tests/market_data/test_import_runner.py](tests/market_data/test_import_runner.py) — 4199 B
  - import execution correctness tests
- [tests/market_data/test_artifacts.py](tests/market_data/test_artifacts.py) — 19825 B
  - artifact materialization and readback tests
- [tests/market_data/test_artifact_retrieval_api.py](tests/market_data/test_artifact_retrieval_api.py) — 41115 B
  - public artifact retrieval and verification API tests
- [tests/market_data/test_canonical_bar_spec.py](tests/market_data/test_canonical_bar_spec.py) — 2426 B
  - canonical bar spec identity tests
- [tests/market_data/test_legacy_bridges.py](tests/market_data/test_legacy_bridges.py) — 5620 B
  - proves legacy bridges are shim-only after ownership moved
- [tests/market_data/test_lineage_registry.py](tests/market_data/test_lineage_registry.py) — 12763 B
  - initial registry coverage tests
  - later extended in phase 08
- [tests/test_retrieval.py](tests/test_retrieval.py) — 4595 B
  - canonical price-bar retrieval tests from phase 01

## Phase 02: Feature Store

- [app/feature_store/__init__.py](app/feature_store/__init__.py) — 2701 B
  - public feature-store API
- [app/feature_store/feature_spec.py](app/feature_store/feature_spec.py) — 3147 B
  - deterministic feature spec
  - phase-02 core
- [app/feature_store/ids.py](app/feature_store/ids.py) — 780 B
  - feature-spec and feature-set IDs
- [app/feature_store/serialization.py](app/feature_store/serialization.py) — 447 B
  - canonical float serialization for feature hashing/materialization
- [app/feature_store/materialize.py](app/feature_store/materialize.py) — 9369 B
  - feature generation from canonical bars
- [app/feature_store/artifact_models.py](app/feature_store/artifact_models.py) — 1339 B
  - typed feature summaries and rows
- [app/feature_store/artifacts.py](app/feature_store/artifacts.py) — 7842 B
  - feature-set manifest and artifact row persistence
- [app/feature_store/retrieval/feature_rows.py](app/feature_store/retrieval/feature_rows.py) — 4323 B
  - typed-ID row retrieval
- [app/feature_store/verification.py](app/feature_store/verification.py) — 9161 B
  - feature-set verification and batch verification
- [tests/feature_store/test_feature_store_phase_02.py](tests/feature_store/test_feature_store_phase_02.py) — 19135 B
  - end-to-end phase-02 proof surface

## Phase 03: Label Store

- [app/label_store/__init__.py](app/label_store/__init__.py) — 2583 B
  - public label-store API
- [app/label_store/label_spec.py](app/label_store/label_spec.py) — 2557 B
  - deterministic label spec for `forward_return_5`
- [app/label_store/ids.py](app/label_store/ids.py) — 756 B
  - label IDs
- [app/label_store/serialization.py](app/label_store/serialization.py) — 437 B
  - deterministic numeric serialization for labels
- [app/label_store/materialize.py](app/label_store/materialize.py) — 8350 B
  - label-set materialization from canonical bars
- [app/label_store/artifact_models.py](app/label_store/artifact_models.py) — 1180 B
  - typed label summaries and rows
- [app/label_store/artifacts.py](app/label_store/artifacts.py) — 7286 B
  - label artifact persistence and readback
- [app/label_store/retrieval/label_rows.py](app/label_store/retrieval/label_rows.py) — 3797 B
  - label retrieval surface
- [app/label_store/verification.py](app/label_store/verification.py) — 7578 B
  - label payload and lineage verification
- [tests/label_store/test_label_store_phase_03.py](tests/label_store/test_label_store_phase_03.py) — 17831 B
  - bounded phase-03 proof surface

## Phase 04: Dataset Builder

- [app/dataset_builder/__init__.py](app/dataset_builder/__init__.py) — 1681 B
  - public dataset-builder API
- [app/dataset_builder/dataset_spec.py](app/dataset_builder/dataset_spec.py) — 2720 B
  - deterministic dataset spec
- [app/dataset_builder/split_config.py](app/dataset_builder/split_config.py) — 2259 B
  - bounded split configuration
- [app/dataset_builder/ids.py](app/dataset_builder/ids.py) — 1314 B
  - dataset IDs
- [app/dataset_builder/materialize.py](app/dataset_builder/materialize.py) — 14686 B
  - feature/label join plus fold assignment
- [app/dataset_builder/artifact_models.py](app/dataset_builder/artifact_models.py) — 1709 B
  - typed dataset summaries and rows
- [app/dataset_builder/artifacts.py](app/dataset_builder/artifacts.py) — 11244 B
  - dataset manifests and durable row artifacts
- [app/dataset_builder/retrieval/dataset_rows.py](app/dataset_builder/retrieval/dataset_rows.py) — 4704 B
  - retrieval by build and observation ID
- [app/dataset_builder/verification.py](app/dataset_builder/verification.py) — 7031 B
  - dataset verification
- [tests/dataset_builder/test_dataset_builder_phase_04.py](tests/dataset_builder/test_dataset_builder_phase_04.py) — 16154 B
  - bounded phase-04 proof surface

## Phase 05: Training

- [app/training/__init__.py](app/training/__init__.py) — 1609 B
  - public training API
- [app/training/training_spec.py](app/training/training_spec.py) — 3102 B
  - deterministic training spec
- [app/training/ids.py](app/training/ids.py) — 912 B
  - training IDs
- [app/training/serialization.py](app/training/serialization.py) — 347 B
  - canonical serialization for model and metrics payloads
- [app/training/materialize.py](app/training/materialize.py) — 18647 B
  - OLS training run materialization
- [app/training/artifact_models.py](app/training/artifact_models.py) — 1991 B
  - typed run and model summaries
- [app/training/artifacts.py](app/training/artifacts.py) — 8078 B
  - model artifact persistence and manifest reads
- [app/training/retrieval/training_runs.py](app/training/retrieval/training_runs.py) — 4788 B
  - typed-ID run and artifact retrieval
- [app/training/verification.py](app/training/verification.py) — 6086 B
  - training payload and lineage verification
- [tests/training/test_training_phase_05.py](tests/training/test_training_phase_05.py) — 10829 B
  - bounded phase-05 proof surface

## Phase 06: Predictions

- [app/predictions/__init__.py](app/predictions/__init__.py) — 1787 B
  - public predictions API
- [app/predictions/prediction_spec.py](app/predictions/prediction_spec.py) — 2940 B
  - deterministic prediction spec
- [app/predictions/ids.py](app/predictions/ids.py) — 838 B
  - prediction IDs
- [app/predictions/serialization.py](app/predictions/serialization.py) — 352 B
  - deterministic serialization for prediction rows and artifacts
- [app/predictions/materialize.py](app/predictions/materialize.py) — 15474 B
  - prediction run and artifact generation from model plus dataset
- [app/predictions/artifact_models.py](app/predictions/artifact_models.py) — 2211 B
  - typed prediction summaries and rows
- [app/predictions/artifacts.py](app/predictions/artifacts.py) — 14079 B
  - prediction artifact persistence and readback
- [app/predictions/retrieval/prediction_rows.py](app/predictions/retrieval/prediction_rows.py) — 5567 B
  - typed-ID prediction retrieval
- [app/predictions/verification.py](app/predictions/verification.py) — 7611 B
  - prediction verification
- [tests/predictions/test_predictions_phase_06.py](tests/predictions/test_predictions_phase_06.py) — 14577 B
  - bounded phase-06 proof surface

## Phase 07: Simulation

- [app/simulation/__init__.py](app/simulation/__init__.py) — 2112 B
  - public simulation API
- [app/simulation/simulation_spec.py](app/simulation/simulation_spec.py) — 2618 B
  - deterministic simulation spec
- [app/simulation/ids.py](app/simulation/ids.py) — 607 B
  - simulation IDs
- [app/simulation/serialization.py](app/simulation/serialization.py) — 366 B
  - deterministic serialization for decisions, fills, trades, positions, and portfolio
- [app/simulation/materialize.py](app/simulation/materialize.py) — 28440 B
  - simulation run execution and payload generation
- [app/simulation/artifact_models.py](app/simulation/artifact_models.py) — 2997 B
  - typed simulation summaries and row models
- [app/simulation/artifacts.py](app/simulation/artifacts.py) — 13128 B
  - simulation manifest and payload persistence
- [app/simulation/retrieval/simulation_runs.py](app/simulation/retrieval/simulation_runs.py) — 6608 B
  - simulation retrieval surface for runs, decisions, fills, positions, and metrics
- [app/simulation/verification.py](app/simulation/verification.py) — 6205 B
  - simulation payload and lineage verification
- [tests/simulation/test_simulation_phase_07.py](tests/simulation/test_simulation_phase_07.py) — 13073 B
  - bounded phase-07 proof surface

## Phase 08: Lineage And Registry Completion

- [app/lineage/__init__.py](app/lineage/__init__.py) — 691 B
  - public lineage verification surface
- [app/lineage/verification.py](app/lineage/verification.py) — 11071 B
  - graph-level lineage and registry verification added in phase 08
- [tests/lineage/test_phase_08_lineage_and_registry.py](tests/lineage/test_phase_08_lineage_and_registry.py) — 8465 B
  - phase-08 graph verification tests
- [app/market_data/lineage_registry.py](app/market_data/lineage_registry.py) — 42171 B
  - shared registry file
  - phase 08 extended it into full graph completion
- [tests/market_data/test_lineage_registry.py](tests/market_data/test_lineage_registry.py) — 12763 B
  - shared registry test file
  - extended in phase 08 for import-run materialization and full coverage

## Phase Docs And Control Files

- [docs/30_build_phases/phase_01_market_data.md](docs/30_build_phases/phase_01_market_data.md) — 13739 B
  - phase-01 build definition
- [docs/30_build_phases/phase_02_features.md](docs/30_build_phases/phase_02_features.md) — 9712 B
  - phase-02 build definition
- [docs/30_build_phases/phase_03_labels.md](docs/30_build_phases/phase_03_labels.md) — 8103 B
  - phase-03 build definition
- [docs/30_build_phases/phase_04_datasets.md](docs/30_build_phases/phase_04_datasets.md) — 7683 B
  - phase-04 build definition
- [docs/30_build_phases/phase_05_training.md](docs/30_build_phases/phase_05_training.md) — 6731 B
  - phase-05 build definition
- [docs/30_build_phases/phase_06_predictions.md](docs/30_build_phases/phase_06_predictions.md) — 6715 B
  - phase-06 build definition
- [docs/30_build_phases/phase_07_simulation.md](docs/30_build_phases/phase_07_simulation.md) — 6354 B
  - phase-07 build definition
- [docs/30_build_phases/phase_08_lineage_and_registry.md](docs/30_build_phases/phase_08_lineage_and_registry.md) — 7021 B
  - phase-08 build definition
- [docs/40_task_briefs/completed/task_phase_01_market_data.md](docs/40_task_briefs/completed/task_phase_01_market_data.md) — 13302 B
  - accepted historical implementation packet for phase 01
- [docs/40_task_briefs/completed/task_phase_02_feature_store.md](docs/40_task_briefs/completed/task_phase_02_feature_store.md) — 9975 B
  - accepted historical implementation packet for phase 02
- [docs/40_task_briefs/completed/task_phase_03_label_store.md](docs/40_task_briefs/completed/task_phase_03_label_store.md) — 2563 B
  - phase-03 task packet
- [docs/40_task_briefs/completed/task_phase_04_dataset_builder.md](docs/40_task_briefs/completed/task_phase_04_dataset_builder.md) — 13692 B
  - phase-04 task packet
- [docs/40_task_briefs/completed/task_phase_05_training.md](docs/40_task_briefs/completed/task_phase_05_training.md) — 9165 B
  - phase-05 task packet
- [docs/40_task_briefs/completed/task_phase_06_predictions.md](docs/40_task_briefs/completed/task_phase_06_predictions.md) — 8609 B
  - phase-06 task packet
- [docs/40_task_briefs/completed/task_phase_07_simulation.md](docs/40_task_briefs/completed/task_phase_07_simulation.md) — 8534 B
  - phase-07 task packet
- [docs/40_task_briefs/completed/task_phase_08_lineage_and_registry.md](docs/40_task_briefs/completed/task_phase_08_lineage_and_registry.md) — 6674 B
  - phase-08 task packet
- [docs/60_reviews/accepted/review_phase_01_market_data.md](docs/60_reviews/accepted/review_phase_01_market_data.md) — 13535 B
  - accepted phase-01 review surface
- [docs/60_reviews/accepted/review_phase_02_feature_store.md](docs/60_reviews/accepted/review_phase_02_feature_store.md) — 6921 B
  - accepted phase-02 review surface
- [docs/60_reviews/accepted/review_phase_03_label_store.md](docs/60_reviews/accepted/review_phase_03_label_store.md) — 4519 B
  - accepted phase-03 review surface
- [docs/60_reviews/accepted/review_phase_04_dataset_builder.md](docs/60_reviews/accepted/review_phase_04_dataset_builder.md) — 6326 B
  - accepted phase-04 review surface
- [docs/60_reviews/accepted/review_phase_05_training.md](docs/60_reviews/accepted/review_phase_05_training.md) — 5934 B
  - accepted phase-05 review surface
- [docs/60_reviews/accepted/review_phase_06_predictions.md](docs/60_reviews/accepted/review_phase_06_predictions.md) — 5250 B
  - accepted phase-06 review surface
- [docs/60_reviews/accepted/review_phase_07_simulation.md](docs/60_reviews/accepted/review_phase_07_simulation.md) — 4369 B
  - accepted phase-07 review surface
- [docs/60_reviews/accepted/review_phase_08_lineage_and_registry.md](docs/60_reviews/accepted/review_phase_08_lineage_and_registry.md) — 4705 B
  - accepted phase-08 review surface

## Cross-Phase Shared Files

- [app/db/schema.sql](app/db/schema.sql) — 17115 B
  - shared DB schema
  - extended across phases 01 through 07 as each new store or run type was added
- [current_phase.md](current_phase.md) — 6138 B
  - control-state file updated across every phase transition
- [docs/doc_index.md](docs/doc_index.md) — 13362 B
  - canonical reading and index surface updated across phase transitions
- [README.md](README.md) — 3063 B
  - top-level entrypoint corrected during post-phase control cleanup
- [roadmap.md](roadmap.md) — 4300 B
  - phase-order and status file corrected during post-phase control cleanup
