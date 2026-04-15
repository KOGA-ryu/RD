- status: active
- canonical_for: control_model_reset_program_governance_review
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review: Control-Model Reset - Program Governance

## Review Metadata

- review_id: `review_control_model_reset_program_governance`
- status: `active`
- owner: `shared`
- current_phase: [../../../current_phase.md](../../../current_phase.md)
- related_task_brief: [../../40_task_briefs/active/task_control_model_reset_program_governance.md](../../40_task_briefs/active/task_control_model_reset_program_governance.md)
- reviewed_on: `2026-04-13`
- reviewer: `Codex`
- change_window: `docs-only control-model reset from legacy phase control toward live program-governance surfaces`

## Review Status

This review is `active`.

The new control surfaces now exist, but this slice changes docs only. No implementation semantics, manifests, or contracts are altered.

## Reviewed Slice

This slice introduces three new canonical docs:

- `current_control_state.md`
- `program_map.md`
- `promotion_frontier.md`

It also converts:

- `current_phase.md` into a legacy shim
- `roadmap.md` into an explicitly historical phase-order record

## Control Truth

The repo has outgrown the old linear live-control story.

Current repo reality now includes:

- a backtesting program lane
- a rule-strategy lane
- an ML bridge/proxy/exact-target lane
- promotion and hardening doctrine
- walk-forward evaluation

The old control files were still presenting post-phase hardening / single-machine ML data prep as the main live story. This slice exists to correct that without falsifying the historical phase stack.

## New Canonical Roles

This slice introduces three distinct live control surfaces:

- `current_control_state.md`
  - tiny active-control truth
- `program_map.md`
  - live forward roadmap at lane level
- `promotion_frontier.md`
  - hard-truth strategy and promotion blocker surface

The review standard for this slice is that those roles stay separate.

In particular:

- `program_map.md` must not become a second blocker matrix
- `promotion_frontier.md` must keep role truth separate from readiness truth
- `current_phase.md` must stop sounding authoritative immediately

## Historical Split

This slice keeps the old phase stack as historical record.

It does not:

- rewrite old phase docs
- reinterpret the old phase stack as the live roadmap
- delete historical control context

The handoff is intentionally harsh:

- the numbered phase stack is historical through phase 08
- the live repo is now governed by the new control trio

## Validation Notes

This docs-only slice runs `python3 scripts/validate_docs.py`.

Current result: validator still fails on unrelated pre-existing repo docs outside this slice.

Observed unrelated failures from the validator run:

- `.deltabench/26b4855_vs_1e507cf_benchmark_recommendation.md`
- `.deltabench/26b4855_vs_1e507cf_review_packet.md`
- `builder_handoff.md`
- `chat_commit_review_checklist.md`
- `docs/10_architecture/backtesting_library_cross_reference_plan.md`
- `docs/20_contracts/market_session_filter.md`
- `docs/30_build_phases/phase_01_market_data.md`
- `docs/30_build_phases/phase_02_features.md`
- `docs/40_task_briefs/completed/task_phase_01_market_data.md`
- `docs/40_task_briefs/completed/task_phase_02_feature_store.md`
- `docs/60_reviews/accepted/review_phase_01_market_data.md`
- `docs/60_reviews/accepted/review_phase_02_feature_store.md`
- `phase01_review_packet.md`
- `phase02_review_packet.md`
- `phase03_review_packet.md`
- `phase04_review_packet.md`
- `phase05_review_packet.md`
- `phase06_review_packet.md`
- `phase07_review_packet.md`
- `phase08_review_packet.md`
- `phase_file_map.md`
- `phase_review_packet_index.md`

These are not widened here.
