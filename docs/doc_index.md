- status: active
- canonical_for: doc_index
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Doc Index

## Purpose

This file is the repo entry point for humans and agents.

It answers four questions:

- what to read first
- which docs are canonical for each subject
- where active work is happening now
- where historical material lives so it does not interfere with active work

If two docs disagree, follow the canonical document listed here for that subject and treat the other doc as stale until reviewed.

## First-Pass Reading Order

### Project identity and active execution

1. [../README.md](../README.md)
2. [../endgame.md](../endgame.md)
3. [10_architecture/current_control_state.md](10_architecture/current_control_state.md)
4. [10_architecture/program_map.md](10_architecture/program_map.md)
5. [10_architecture/promotion_frontier.md](10_architecture/promotion_frontier.md)
6. [10_architecture/build_tasklist.md](10_architecture/build_tasklist.md)
7. [../current_phase.md](../current_phase.md)
8. [../roadmap.md](../roadmap.md)
9. [00_mission/project_brief.md](00_mission/project_brief.md)
10. [00_mission/end_state.md](00_mission/end_state.md)
11. [00_mission/success_criteria.md](00_mission/success_criteria.md)
12. [70_decisions/adr_0001_ml_first_project_center.md](70_decisions/adr_0001_ml_first_project_center.md)
13. [30_build_phases/phase_08_lineage_and_registry.md](30_build_phases/phase_08_lineage_and_registry.md)

### Architecture spine

11. [10_architecture/system_overview.md](10_architecture/system_overview.md)
12. [10_architecture/artifact_lineage.md](10_architecture/artifact_lineage.md)
13. [10_architecture/data_flow.md](10_architecture/data_flow.md)
14. [10_architecture/module_responsibilities.md](10_architecture/module_responsibilities.md)
15. [10_architecture/storage_strategy.md](10_architecture/storage_strategy.md)
16. [10_architecture/hot_paths_vs_orchestration.md](10_architecture/hot_paths_vs_orchestration.md)
17. [10_architecture/three_machine_runtime.md](10_architecture/three_machine_runtime.md)
18. [10_architecture/three_dex_operating_model.md](10_architecture/three_dex_operating_model.md)
19. [10_architecture/planner_bootstrap_packet.md](10_architecture/planner_bootstrap_packet.md)
20. [10_architecture/linux_ingest_cutover.md](10_architecture/linux_ingest_cutover.md)
21. [10_architecture/qnap_nas_ingest_runtime.md](10_architecture/qnap_nas_ingest_runtime.md)
22. [10_architecture/reference_machine_builds.md](10_architecture/reference_machine_builds.md)
23. [10_architecture/quant_research_doctrine.md](10_architecture/quant_research_doctrine.md)
24. [10_architecture/repo_skeleton_roadmap_view.md](10_architecture/repo_skeleton_roadmap_view.md)
25. [10_architecture/project_shape_doctrine.md](10_architecture/project_shape_doctrine.md)
26. [10_architecture/strategy_calculator_blueprint.md](10_architecture/strategy_calculator_blueprint.md)

### Market-data foundation contracts

17. [20_contracts/raw_market_data_batch.md](20_contracts/raw_market_data_batch.md)
18. [20_contracts/canonical_bar_spec.md](20_contracts/canonical_bar_spec.md)
19. [20_contracts/import_run.md](20_contracts/import_run.md)
20. [20_contracts/rejected_raw_row_log.md](20_contracts/rejected_raw_row_log.md)
21. [20_contracts/canonical_bars.md](20_contracts/canonical_bars.md)
22. [20_contracts/market_history_slice.md](20_contracts/market_history_slice.md)
23. [20_contracts/market_data_invariants.md](20_contracts/market_data_invariants.md)
24. [20_contracts/market_session_filter.md](20_contracts/market_session_filter.md)
25. [20_contracts/market_state_frame_adapter.md](20_contracts/market_state_frame_adapter.md)

### Reusable ML definition and artifact contracts

24. [20_contracts/feature_spec.md](20_contracts/feature_spec.md)
25. [20_contracts/feature_store.md](20_contracts/feature_store.md)
26. [20_contracts/label_spec.md](20_contracts/label_spec.md)
27. [20_contracts/label_store.md](20_contracts/label_store.md)
28. [20_contracts/dataset_spec.md](20_contracts/dataset_spec.md)
29. [20_contracts/split_config.md](20_contracts/split_config.md)
30. [20_contracts/dataset_builder.md](20_contracts/dataset_builder.md)
31. [20_contracts/training_spec.md](20_contracts/training_spec.md)
32. [20_contracts/training_runs.md](20_contracts/training_runs.md)
33. [20_contracts/prediction_spec.md](20_contracts/prediction_spec.md)
34. [20_contracts/prediction_artifacts.md](20_contracts/prediction_artifacts.md)
35. [20_contracts/simulation_spec.md](20_contracts/simulation_spec.md)
36. [20_contracts/simulation_runs.md](20_contracts/simulation_runs.md)

### Identity and registry contracts

37. [20_contracts/typed_ids.md](20_contracts/typed_ids.md)
38. [20_contracts/lineage_registry.md](20_contracts/lineage_registry.md)

### Repo operation

39. [../repo_map.md](../repo_map.md)
40. [../method.md](../method.md)
41. [../roadmap.md](../roadmap.md)
42. [repo_hygiene.md](repo_hygiene.md)

## Canonical Docs By Subject

### Project meaning

- repo endgame: [../endgame.md](../endgame.md)
- project brief: [00_mission/project_brief.md](00_mission/project_brief.md)
- end-state expansion: [00_mission/end_state.md](00_mission/end_state.md)
- success criteria: [00_mission/success_criteria.md](00_mission/success_criteria.md)
- project center ADR: [70_decisions/adr_0001_ml_first_project_center.md](70_decisions/adr_0001_ml_first_project_center.md)

### Current execution

- live active control state: [10_architecture/current_control_state.md](10_architecture/current_control_state.md)
- live forward roadmap: [10_architecture/program_map.md](10_architecture/program_map.md)
- live promotion frontier: [10_architecture/promotion_frontier.md](10_architecture/promotion_frontier.md)
- working build tasklist: [10_architecture/build_tasklist.md](10_architecture/build_tasklist.md)
- legacy current-phase shim: [../current_phase.md](../current_phase.md)
- historical phase-order record: [../roadmap.md](../roadmap.md)
- active ML promotion hardening packet: [40_task_briefs/active/task_backtesting_ml_strategy_promotion_hardening.md](40_task_briefs/active/task_backtesting_ml_strategy_promotion_hardening.md)
- active ML promotion hardening review: [60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md](60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md)
- active execution v1 packet: [40_task_briefs/active/task_execution_v1_cli_first_paper_first.md](40_task_briefs/active/task_execution_v1_cli_first_paper_first.md)
- active execution v1 review: [60_reviews/active/review_execution_v1_cli_first_paper_first.md](60_reviews/active/review_execution_v1_cli_first_paper_first.md)
- active market-state calculator pack: [40_task_briefs/active/task_market_state_calculators_pack_1.md](40_task_briefs/active/task_market_state_calculators_pack_1.md)
- active market-state calendar adapter review: [60_reviews/active/review_market_state_daily_calendar_adapter.md](60_reviews/active/review_market_state_daily_calendar_adapter.md)
- active market-state downstream API review: [60_reviews/active/review_market_state_downstream_api.md](60_reviews/active/review_market_state_downstream_api.md)
- active signal-quality calculator pack: [40_task_briefs/active/task_signal_quality_calculators_pack_2.md](40_task_briefs/active/task_signal_quality_calculators_pack_2.md)
- execution run contract: [20_contracts/execution_runs.md](20_contracts/execution_runs.md)
- execution journal contract: [20_contracts/execution_journal.md](20_contracts/execution_journal.md)
- completed rule-strategy promotion hardening packet: [40_task_briefs/completed/task_backtesting_rule_strategy_promotion_hardening.md](40_task_briefs/completed/task_backtesting_rule_strategy_promotion_hardening.md)
- accepted rule-strategy promotion hardening review: [60_reviews/accepted/review_backtesting_rule_strategy_promotion_hardening.md](60_reviews/accepted/review_backtesting_rule_strategy_promotion_hardening.md)
- control-model reset packet: [40_task_briefs/active/task_control_model_reset_program_governance.md](40_task_briefs/active/task_control_model_reset_program_governance.md)
- control-model reset review: [60_reviews/active/review_control_model_reset_program_governance.md](60_reviews/active/review_control_model_reset_program_governance.md)
- planning-ready backtesting program packet: [40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)
- planning-ready backtesting slice-1 packet: [40_task_briefs/active/task_backtesting_data_validation_and_reporting.md](40_task_briefs/active/task_backtesting_data_validation_and_reporting.md)
- planning-ready backtesting slice-2 packet: [40_task_briefs/active/task_backtesting_rule_based_baseline_backtests.md](40_task_briefs/active/task_backtesting_rule_based_baseline_backtests.md)
- planning-ready ML-on-same-harness packet: [40_task_briefs/active/task_backtesting_ml_strategies_on_same_harness.md](40_task_briefs/active/task_backtesting_ml_strategies_on_same_harness.md)
- planning-ready ML monthly target-alignment packet: [40_task_briefs/active/task_backtesting_ml_strategy_monthly_target_alignment.md](40_task_briefs/active/task_backtesting_ml_strategy_monthly_target_alignment.md)
- planning-ready ML walk-forward promotion-evaluation packet: [40_task_briefs/active/task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md](40_task_briefs/active/task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md)
- planning-ready ML exact action-aligned monthly target packet: [40_task_briefs/active/task_backtesting_ml_strategy_action_aligned_monthly_target.md](40_task_briefs/active/task_backtesting_ml_strategy_action_aligned_monthly_target.md)
- planning-ready ML action-aligned promotion-lane packet: [40_task_briefs/active/task_backtesting_ml_strategy_action_aligned_promotion_lane.md](40_task_briefs/active/task_backtesting_ml_strategy_action_aligned_promotion_lane.md)
- historical phase stack: [30_build_phases/](30_build_phases/)
- active question packets: [50_question_packets/active/](50_question_packets/active/)

### Architecture

- current control state: [10_architecture/current_control_state.md](10_architecture/current_control_state.md)
- program map: [10_architecture/program_map.md](10_architecture/program_map.md)
- promotion frontier: [10_architecture/promotion_frontier.md](10_architecture/promotion_frontier.md)
- system overview: [10_architecture/system_overview.md](10_architecture/system_overview.md)
- lineage spine: [10_architecture/artifact_lineage.md](10_architecture/artifact_lineage.md)
- stage data flow: [10_architecture/data_flow.md](10_architecture/data_flow.md)
- module responsibilities: [10_architecture/module_responsibilities.md](10_architecture/module_responsibilities.md)
- storage strategy: [10_architecture/storage_strategy.md](10_architecture/storage_strategy.md)
- hot paths vs orchestration: [10_architecture/hot_paths_vs_orchestration.md](10_architecture/hot_paths_vs_orchestration.md)
- three-dex operating model: [10_architecture/three_dex_operating_model.md](10_architecture/three_dex_operating_model.md)
- planner bootstrap packet: [10_architecture/planner_bootstrap_packet.md](10_architecture/planner_bootstrap_packet.md)
- Linux cutover: [10_architecture/linux_ingest_cutover.md](10_architecture/linux_ingest_cutover.md)
- QNAP NAS ingest runtime: [10_architecture/qnap_nas_ingest_runtime.md](10_architecture/qnap_nas_ingest_runtime.md)
- reference machine builds: [10_architecture/reference_machine_builds.md](10_architecture/reference_machine_builds.md)
- quant research doctrine: [10_architecture/quant_research_doctrine.md](10_architecture/quant_research_doctrine.md)
- calculator research index: [010_math/calculator_research_index.md](010_math/calculator_research_index.md)
- calculator math research overview: [010_math/calculator_math_research_overview.md](010_math/calculator_math_research_overview.md)
- market-state calculator research: [010_math/pack_01_market_state_calculators.md](010_math/pack_01_market_state_calculators.md)
- signal-quality calculator research: [010_math/pack_02_signal_quality_calculators.md](010_math/pack_02_signal_quality_calculators.md)
- repo skeleton roadmap view: [10_architecture/repo_skeleton_roadmap_view.md](10_architecture/repo_skeleton_roadmap_view.md)
- project shape doctrine: [10_architecture/project_shape_doctrine.md](10_architecture/project_shape_doctrine.md)
- strategy calculator blueprint: [10_architecture/strategy_calculator_blueprint.md](10_architecture/strategy_calculator_blueprint.md)
- C++ optimization candidate audit: [10_architecture/cpp_optimization_candidate_audit.md](10_architecture/cpp_optimization_candidate_audit.md)
- research adoption matrix: [10_architecture/research_adoption_matrix.md](10_architecture/research_adoption_matrix.md)

### Market-data foundation contracts

- raw market data batch: [20_contracts/raw_market_data_batch.md](20_contracts/raw_market_data_batch.md)
- canonical bar spec: [20_contracts/canonical_bar_spec.md](20_contracts/canonical_bar_spec.md)
- import run: [20_contracts/import_run.md](20_contracts/import_run.md)
- rejected raw row log: [20_contracts/rejected_raw_row_log.md](20_contracts/rejected_raw_row_log.md)
- canonical bars: [20_contracts/canonical_bars.md](20_contracts/canonical_bars.md)
- market history slice: [20_contracts/market_history_slice.md](20_contracts/market_history_slice.md)
- market data invariants: [20_contracts/market_data_invariants.md](20_contracts/market_data_invariants.md)
- market session filter: [20_contracts/market_session_filter.md](20_contracts/market_session_filter.md)
- market-state frame adapter: [20_contracts/market_state_frame_adapter.md](20_contracts/market_state_frame_adapter.md)

### Reusable ML definition contracts

- feature spec: [20_contracts/feature_spec.md](20_contracts/feature_spec.md)
- label spec: [20_contracts/label_spec.md](20_contracts/label_spec.md)
- dataset spec: [20_contracts/dataset_spec.md](20_contracts/dataset_spec.md)
- split config: [20_contracts/split_config.md](20_contracts/split_config.md)
- training spec: [20_contracts/training_spec.md](20_contracts/training_spec.md)
- prediction spec: [20_contracts/prediction_spec.md](20_contracts/prediction_spec.md)
- simulation spec: [20_contracts/simulation_spec.md](20_contracts/simulation_spec.md)

### Reusable ML artifact and run contracts

- feature store: [20_contracts/feature_store.md](20_contracts/feature_store.md)
- label store: [20_contracts/label_store.md](20_contracts/label_store.md)
- dataset builder: [20_contracts/dataset_builder.md](20_contracts/dataset_builder.md)
- training runs: [20_contracts/training_runs.md](20_contracts/training_runs.md)
- prediction artifacts: [20_contracts/prediction_artifacts.md](20_contracts/prediction_artifacts.md)
- simulation runs: [20_contracts/simulation_runs.md](20_contracts/simulation_runs.md)

### Identity and registry

- typed IDs: [20_contracts/typed_ids.md](20_contracts/typed_ids.md)
- lineage registry: [20_contracts/lineage_registry.md](20_contracts/lineage_registry.md)

### Repo operation

- repo map: [../repo_map.md](../repo_map.md)
- working method: [../method.md](../method.md)
- historical roadmap: [../roadmap.md](../roadmap.md)
- repo hygiene: [repo_hygiene.md](repo_hygiene.md)

## What To Read For Specific Questions

### “What are we building?”

Read in this order:

1. [../endgame.md](../endgame.md)
2. [00_mission/project_brief.md](00_mission/project_brief.md)
3. [70_decisions/adr_0001_ml_first_project_center.md](70_decisions/adr_0001_ml_first_project_center.md)

### “What is active right now?”

Read in this order:

1. [10_architecture/current_control_state.md](10_architecture/current_control_state.md)
2. [10_architecture/program_map.md](10_architecture/program_map.md)
3. [10_architecture/promotion_frontier.md](10_architecture/promotion_frontier.md)
4. [../current_phase.md](../current_phase.md)
5. [../roadmap.md](../roadmap.md)

### “How does raw market-data ingestion work?”

Read in this order:

1. [20_contracts/raw_market_data_batch.md](20_contracts/raw_market_data_batch.md)
2. [20_contracts/canonical_bar_spec.md](20_contracts/canonical_bar_spec.md)
3. [20_contracts/import_run.md](20_contracts/import_run.md)
4. [20_contracts/rejected_raw_row_log.md](20_contracts/rejected_raw_row_log.md)
5. [20_contracts/canonical_bars.md](20_contracts/canonical_bars.md)
6. [20_contracts/market_data_invariants.md](20_contracts/market_data_invariants.md)

### “How do features, labels, and datasets fit together?”

Read in this order:

1. [20_contracts/feature_spec.md](20_contracts/feature_spec.md)
2. [10_architecture/quant_research_doctrine.md](10_architecture/quant_research_doctrine.md)
3. [20_contracts/feature_store.md](20_contracts/feature_store.md)
4. [20_contracts/label_spec.md](20_contracts/label_spec.md)
5. [20_contracts/label_store.md](20_contracts/label_store.md)
6. [20_contracts/dataset_spec.md](20_contracts/dataset_spec.md)
7. [20_contracts/split_config.md](20_contracts/split_config.md)
8. [20_contracts/dataset_builder.md](20_contracts/dataset_builder.md)

### “How do training, scoring, and simulation fit together?”

Read in this order:

1. [20_contracts/training_spec.md](20_contracts/training_spec.md)
2. [20_contracts/training_runs.md](20_contracts/training_runs.md)
3. [20_contracts/prediction_spec.md](20_contracts/prediction_spec.md)
4. [20_contracts/prediction_artifacts.md](20_contracts/prediction_artifacts.md)
5. [20_contracts/simulation_spec.md](20_contracts/simulation_spec.md)
6. [20_contracts/simulation_runs.md](20_contracts/simulation_runs.md)
7. [10_architecture/artifact_lineage.md](10_architecture/artifact_lineage.md)

### “How do IDs and lineage work?”

Read in this order:

1. [20_contracts/typed_ids.md](20_contracts/typed_ids.md)
2. [20_contracts/lineage_registry.md](20_contracts/lineage_registry.md)
3. [10_architecture/artifact_lineage.md](10_architecture/artifact_lineage.md)

### “Where should unresolved design questions go?”

Use [50_question_packets/active/](50_question_packets/active/) and keep the packet aligned with [templates/question_packet_template.md](templates/question_packet_template.md).

### “How should Planner, Builder, and Librarian work together?”

Read in this order:

1. [10_architecture/three_dex_operating_model.md](10_architecture/three_dex_operating_model.md)
2. [10_architecture/planner_bootstrap_packet.md](10_architecture/planner_bootstrap_packet.md)
3. [templates/task_brief_template.md](templates/task_brief_template.md)
4. [templates/curated_source_pack_template.md](templates/curated_source_pack_template.md)
5. [templates/librarian_improvement_log_template.md](templates/librarian_improvement_log_template.md)

### “How is the repo shaped today and where are the next backtesting lanes?”

Read in this order:

1. [../repo_map.md](../repo_map.md)
2. [10_architecture/repo_skeleton_roadmap_view.md](10_architecture/repo_skeleton_roadmap_view.md)
3. [10_architecture/project_shape_doctrine.md](10_architecture/project_shape_doctrine.md)
4. [10_architecture/strategy_calculator_blueprint.md](10_architecture/strategy_calculator_blueprint.md)
5. [40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)
6. [40_task_briefs/active/task_backtesting_data_validation_and_reporting.md](40_task_briefs/active/task_backtesting_data_validation_and_reporting.md)
7. [40_task_briefs/active/task_backtesting_rule_based_baseline_backtests.md](40_task_briefs/active/task_backtesting_rule_based_baseline_backtests.md)

### “How should new features be shaped so scanner, backtesting, execution, and journaling can reuse them?”

Read in this order:

1. [10_architecture/current_control_state.md](10_architecture/current_control_state.md)
2. [10_architecture/program_map.md](10_architecture/program_map.md)
3. [10_architecture/system_overview.md](10_architecture/system_overview.md)
4. [10_architecture/repo_skeleton_roadmap_view.md](10_architecture/repo_skeleton_roadmap_view.md)
5. [10_architecture/project_shape_doctrine.md](10_architecture/project_shape_doctrine.md)
6. [40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)

### “How should strategy research be turned into reusable calculators inside `rudedude`?”

Read in this order:

1. [10_architecture/current_control_state.md](10_architecture/current_control_state.md)
2. [10_architecture/program_map.md](10_architecture/program_map.md)
3. [10_architecture/quant_research_doctrine.md](10_architecture/quant_research_doctrine.md)
4. [10_architecture/project_shape_doctrine.md](10_architecture/project_shape_doctrine.md)
5. [10_architecture/strategy_calculator_blueprint.md](10_architecture/strategy_calculator_blueprint.md)
6. [010_math/calculator_research_index.md](010_math/calculator_research_index.md)
7. [010_math/calculator_math_research_overview.md](010_math/calculator_math_research_overview.md)
8. [010_math/pack_01_market_state_calculators.md](010_math/pack_01_market_state_calculators.md)
9. [40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)

### “Where do I review what just changed?”

If there is an active implementation slice, start with [60_reviews/active/](60_reviews/active/).

If there is no active build phase, start with accepted review history:

- [60_reviews/accepted/](60_reviews/accepted/)

## Conflict Resolution Order

Use this order when documents appear to disagree.

1. `endgame.md` decides finished-state project meaning.
2. ADRs decide durable architecture choices already accepted.
3. contract docs in `20_contracts/` decide definition, artifact, run, identity, and registry semantics.
4. architecture docs in `10_architecture/` decide system structure, stage interpretation, and data-flow shape.
5. `current_control_state.md` decides what is active now, `program_map.md` decides the live forward roadmap, and `promotion_frontier.md` decides candidate-level promotion truth.
6. task briefs, question packets, and reviews support execution but do not override canonical contracts.
7. archived or superseded docs never override active canonical docs.

## Active Work Surfaces

- live current control state: [10_architecture/current_control_state.md](10_architecture/current_control_state.md)
- live forward roadmap: [10_architecture/program_map.md](10_architecture/program_map.md)
- live promotion frontier: [10_architecture/promotion_frontier.md](10_architecture/promotion_frontier.md)
- active rule-side promotion-lane doctrine task brief: [40_task_briefs/active/task_backtesting_rule_strategy_promotion_lane_doctrine.md](40_task_briefs/active/task_backtesting_rule_strategy_promotion_lane_doctrine.md)
- active rule-side promotion-lane doctrine review: [60_reviews/active/review_backtesting_rule_strategy_promotion_lane_doctrine.md](60_reviews/active/review_backtesting_rule_strategy_promotion_lane_doctrine.md)
- control-model reset task brief: [40_task_briefs/active/task_control_model_reset_program_governance.md](40_task_briefs/active/task_control_model_reset_program_governance.md)
- control-model reset review: [60_reviews/active/review_control_model_reset_program_governance.md](60_reviews/active/review_control_model_reset_program_governance.md)
- legacy current-phase shim: [../current_phase.md](../current_phase.md)
- last completed phase definition: [30_build_phases/phase_08_lineage_and_registry.md](30_build_phases/phase_08_lineage_and_registry.md)
- last completed task brief: [40_task_briefs/completed/task_phase_08_lineage_and_registry.md](40_task_briefs/completed/task_phase_08_lineage_and_registry.md)
- accepted review: [60_reviews/accepted/review_phase_08_lineage_and_registry.md](60_reviews/accepted/review_phase_08_lineage_and_registry.md)
- active question packets: [50_question_packets/active/](50_question_packets/active/)
- active reviews: [60_reviews/active/](60_reviews/active/)
- build phases: [30_build_phases/](30_build_phases/)
- decisions: [70_decisions/](70_decisions/)
- glossary: [80_glossary/terms.md](80_glossary/terms.md)

## Historical And Archive Surfaces

These are reference-only unless a live doc explicitly sends you here.

- completed task briefs: [40_task_briefs/completed/](40_task_briefs/completed/)
- superseded task briefs: [40_task_briefs/superseded/](40_task_briefs/superseded/)
- resolved question packets: [50_question_packets/resolved/](50_question_packets/resolved/)
- superseded question packets: [50_question_packets/superseded/](50_question_packets/superseded/)
- accepted reviews: [60_reviews/accepted/](60_reviews/accepted/)
- archived reviews: [60_reviews/archived/](60_reviews/archived/)
- archive root: [90_archive/](90_archive/)

## Maintenance Rule

Whenever a canonical doc changes, this index must be updated in the same slice if:

- the reading order changes
- a canonical location changes
- phase activation changes the active control surfaces
- a new first-class definition, artifact, run, identity, or registry contract is added
- an active work surface moves
- a historical path becomes the new home for material that was previously active

If this file falls behind, both human readers and coding agents will start from the wrong place.
