- status: active
- canonical_for: repo_skeleton_roadmap_view
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Repo Skeleton Roadmap View

## Purpose

This file gives one visual roadmap view of the `rudedude` repo.

It exists to answer one specific question:

- what is already implemented in the repo spine today, and which next build lanes branch off that spine without pretending they are already active

It is a visualization doc, not a control doc.

Use:

- [current_control_state.md](current_control_state.md) for what is active now
- [program_map.md](program_map.md) for the live forward roadmap
- [promotion_frontier.md](promotion_frontier.md) for candidate-level promotion truth
- [../../roadmap.md](../../roadmap.md) for the historical phase-order record
- [../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md) for the backtesting program packet

## Control Truth

The live repo is now governed by the control trio:

- [current_control_state.md](current_control_state.md)
- [program_map.md](program_map.md)
- [promotion_frontier.md](promotion_frontier.md)

This doc must not be read as permission to widen current execution scope silently.

## Status Tags

Use these tags when reading the skeleton below:

- `[implemented]`
- `[active control]`
- `[planning-ready]`
- `[planned next]`
- `[planned later]`
- `[external canonical]`

## Reading Rule

The skeleton is intentionally hybrid:

- it shows the real implemented repo spine first
- it overlays the next expected backtesting build lanes second
- it keeps the wiki research lane beside the repo instead of pretending it lives inside the repo

Planned task-brief and review filenames shown below are either:

- already-created planning packets
- or naming targets for later packets that do not exist yet

## Hybrid Skeleton

```text
rudedude/
├── README.md                              [implemented]
├── endgame.md                             [implemented]
├── current_phase.md                       [legacy shim]
├── roadmap.md                             [implemented]
├── method.md                              [implemented]
├── repo_map.md                            [implemented]
│
├── app/
│   ├── db/                                [implemented]
│   ├── cli/                               [implemented; expands in each next slice]
│   ├── market_data/                       [implemented; planned next: data validation/reporting inputs]
│   ├── duckdb_support/                    [implemented; planned next: coverage/universe/walk-forward reports]
│   ├── backtesting/                       [implemented baseline; planned next: rule-based strategy lane]
│   ├── simulation/                        [implemented; planned next: strategy-specific spec variants]
│   ├── predictions/                       [implemented; planned later: ML strategy reuse on same harness]
│   ├── feature_store/                     [implemented; planned later: ML strategy inputs]
│   ├── label_store/                       [implemented; planned later: ML strategy inputs]
│   ├── dataset_builder/                   [implemented; planned later: ML strategy inputs]
│   ├── training/                          [implemented; planned later: ML strategy inputs]
│   ├── lineage/                           [implemented]
│   ├── library_assistant/                 [implemented sidecar]
│   └── math_engine/                       [implemented sidecar]
│
├── tests/
│   ├── market_data/                       [implemented; planned next: trust battery and coverage checks]
│   ├── backtesting/                       [implemented baseline; planned next: strategy tests]
│   ├── simulation/                        [implemented; planned next: variant/spec tests]
│   ├── feature_store/                     [implemented]
│   ├── label_store/                       [implemented]
│   ├── dataset_builder/                   [implemented]
│   ├── predictions/                       [implemented]
│   ├── training/                          [implemented]
│   ├── lineage/                           [implemented]
│   └── fixtures/                          [implemented; planned next: trusted backtest fixtures]
│
├── scripts/
│   ├── nas/                               [implemented operations]
│   ├── launchd/                           [implemented operations]
│   └── systemd/                           [implemented operations]
│
├── docs/
│   ├── doc_index.md                       [implemented]
│   ├── repo_hygiene.md                    [implemented]
│   ├── 00_mission/                        [implemented]
│   ├── 10_architecture/                   [implemented]
│   │   ├── current_control_state.md       [active control]
│   │   ├── program_map.md                 [active control]
│   │   └── promotion_frontier.md          [active control]
│   ├── 20_contracts/                      [implemented]
│   ├── 30_build_phases/                   [implemented historical spine; complete through phase 08]
│   ├── 40_task_briefs/
│   │   ├── active/
│   │   │   ├── task_control_model_reset_program_governance.md
│   │   │   │                                   [active control]
│   │   │   ├── task_post_phase_hardening_massive_backtesting_program_v1.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── task_backtesting_data_validation_and_reporting.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── task_backtesting_rule_based_baseline_backtests.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── task_backtesting_rule_strategy_promotion_lane_doctrine.md
│   │   │   │                                   [implemented doctrine]
│   │   │   ├── task_backtesting_ml_strategies_on_same_harness.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── task_backtesting_ml_strategy_promotion_hardening.md
│   │   │   │                                   [active control]
│   │   │   ├── task_execution_v1_cli_first_paper_first.md
│   │   │   │                                   [active control]
│   │   │   ├── task_backtesting_ml_strategy_monthly_target_alignment.md
│   │   │   │                                   [planning-ready]
│   │   │   └── task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── task_backtesting_ml_strategy_action_aligned_monthly_target.md
│   │   │   │                                   [planning-ready]
│   │   │   └── task_backtesting_ml_strategy_action_aligned_promotion_lane.md
│   │   │                                       [planning-ready]
│   │   ├── completed/                          [implemented]
│   │   └── superseded/                         [implemented]
│   ├── 50_question_packets/                    [implemented]
│   ├── 60_reviews/
│   │   ├── active/
│   │   │   ├── review_control_model_reset_program_governance.md
│   │   │   │                                   [active control]
│   │   │   ├── review_post_phase_hardening_massive_backtesting_program_v1.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── review_backtesting_data_validation_and_reporting.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── review_backtesting_rule_based_baseline_backtests.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── review_backtesting_rule_strategy_promotion_lane_doctrine.md
│   │   │   │                                   [implemented doctrine]
│   │   │   ├── review_backtesting_ml_strategies_on_same_harness.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── review_backtesting_ml_strategy_promotion_hardening.md
│   │   │   │                                   [active control]
│   │   │   ├── review_execution_v1_cli_first_paper_first.md
│   │   │   │                                   [active control]
│   │   │   ├── review_backtesting_ml_strategy_monthly_target_alignment.md
│   │   │   │                                   [planning-ready]
│   │   │   └── review_backtesting_ml_strategy_walk_forward_promotion_evaluation.md
│   │   │   │                                   [planning-ready]
│   │   │   ├── review_backtesting_ml_strategy_action_aligned_monthly_target.md
│   │   │   │                                   [planning-ready]
│   │   │   └── review_backtesting_ml_strategy_action_aligned_promotion_lane.md
│   │   │                                       [planning-ready]
│   │   └── accepted/                           [implemented]
│   ├── 70_decisions/                           [implemented]
│   ├── 80_glossary/                            [implemented]
│   ├── 90_archive/                             [implemented]
│   └── templates/                              [implemented]
│
├── data/                               [implemented runtime-local/dev data]
└── experiments/                        [implemented sandbox only]
```

## External Research Lane

The canonical backtesting research lane remains outside the repo at:

`/share/CE_CACHEDEV1_DATA/wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1`

Use this as the parallel research tree:

```text
wiki/projects/stock_trading/workstreams/backtesting_massive_daily_v1/   [external canonical]
├── index.md
├── curated_source_pack.md
├── methodology_and_promotion_gates.md
├── data_validation_and_universe_rules.md
├── nautilustrader_comparison_note.md
├── strategy_dossier_momentum.md
├── strategy_dossier_mean_reversion.md
├── strategy_dossier_breakout.md
├── implementation_playbook.md
└── librarian_improvement_log.md
```

## Planned Interface Growth

The skeleton does not authorize a new artifact family by itself.

The next expected repo-facing additions are limited to:

- new `duckdb-report` presets for:
  - universe membership
  - walk-forward summary
  - cost sensitivity
  - turnover
  - benchmark comparison
- rule-based signal materialization surfaces under `app/backtesting/` or a narrow compatibility bridge into the existing prediction/simulation flow
- additional `simulation_spec` variants for the three starter strategies

Do not introduce:

- a first-class `strategy_spec`
- a second opaque backtest artifact family
- a fake `phase 09`

## Roadmap Mapping

### Now

- current live control truth is governed by the control trio above
- this roadmap view is a visualization layered on top of that control model, not the controlling roadmap

### Planning-ready now

- the `Massive` backtesting program packet exists in the repo
- the first Builder packet for `data_validation_and_reporting` exists in the repo
- the second Builder packet for `rule_based_baseline_backtests` exists in the repo
- the external wiki lane exists and is the canonical research store for the backtesting program

### Planned next

Extend these repo areas for:

- `data_validation_and_reporting`
- `rule_based_baseline_backtests`

Primary next-touch areas:

- `app/market_data/`
- `app/duckdb_support/`
- `app/backtesting/`
- `app/simulation/`
- `app/cli/`
- `tests/market_data/`
- `tests/backtesting/`
- `tests/simulation/`

### Planned later

Extend these repo areas for ML strategies on the same harness:

- `app/predictions/`
- `app/feature_store/`
- `app/label_store/`
- `app/dataset_builder/`
- `app/training/`

Planned ML control sequence now is:

- `task_backtesting_ml_strategies_on_same_harness.md`
- `task_backtesting_ml_strategy_promotion_hardening.md`
- `task_backtesting_ml_strategy_monthly_target_alignment.md`
- `task_backtesting_ml_strategy_walk_forward_promotion_evaluation.md`
- `task_backtesting_ml_strategy_action_aligned_monthly_target.md`

Active rule-side doctrine packet now is:

- `task_backtesting_rule_strategy_promotion_lane_doctrine.md`

## Control Notes

- this roadmap view branches off the completed artifact spine; it does not replace the active control state
- the repo remains the canonical home for control docs, implementation, contracts, and tests
- the wiki remains the canonical home for source packs, methodology, and strategy dossiers
- this doc should be refreshed if the active backtesting program packet changes materially or if the next planned slices are renamed

## Related Docs

- [../../repo_map.md](../../repo_map.md)
- [../../roadmap.md](../../roadmap.md)
- [../../current_phase.md](../../current_phase.md) as a legacy handoff shim
- [current_control_state.md](current_control_state.md)
- [program_map.md](program_map.md)
- [promotion_frontier.md](promotion_frontier.md)
- [../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)
- [../60_reviews/active/review_post_phase_hardening_massive_backtesting_program_v1.md](../60_reviews/active/review_post_phase_hardening_massive_backtesting_program_v1.md)
