- status: active
- canonical_for: control_model_reset_program_governance_task
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief: Control-Model Reset - Program Governance

## Objective

Replace the repo's misleading live-control story with a truthful program-governance model for the mature repo stage.

This slice is docs-only. It does not authorize code, contract, manifest, or strategy-logic changes.

The bounded outcome is:

- one new tiny live control surface
- one new canonical forward program map
- one new hard-truth promotion frontier
- one honest handoff of `current_phase.md` into a legacy shim
- one honest handoff of `roadmap.md` into a historical phase-order record

## Why This Task Exists

The repo has outgrown the old linear control story.

Current repo reality now includes:

- the backtesting program packet
- the rule-strategy lane
- the ML bridge, proxy, and exact-target lane
- promotion doctrine and blocker truth
- walk-forward evaluation

But the current forward control surface still implies:

- the repo is mainly in `post-phase hardening: single-machine ml data prep`
- the old phase-era files are still enough to describe live forward control

That is no longer true.

This slice exists to stop the repo from gaslighting itself.

## Scope

### In Scope

1. add one tiny canonical live-control doc:
   - `docs/10_architecture/current_control_state.md`
2. add one canonical lane-based forward roadmap:
   - `docs/10_architecture/program_map.md`
3. add one canonical hard-truth promotion surface:
   - `docs/10_architecture/promotion_frontier.md`
4. add one repo-side task brief and one live review for this control reset
5. update discovery/control docs so the new control model is the first discoverable truth
6. convert `current_phase.md` into a legacy shim
7. keep `roadmap.md` as historical phase-order record only

### Out Of Scope

- implementation code
- contracts under `docs/20_contracts/`
- manifests or typed IDs
- strategy logic
- simulation semantics
- backfilling all old active docs into a new metadata regime
- rewriting old phase docs into something they never were

## Required New Canonical Docs

### `docs/10_architecture/current_control_state.md`

This must be the tiny active-control surface.

It must say only:

- what is actively being implemented now
- what active review(s) exist now
- what major lanes are in flight now
- what major lanes are blocked now
- what must not widen now

It must stay brutally short.

It must not become a history dump, packet index, or blocker matrix.

### `docs/10_architecture/program_map.md`

This must become the canonical live forward roadmap for the mature repo stage.

It must model the repo as program lanes rather than a single numbered phase chain.

It must use one strict lane-state vocabulary:

- `scaffolding`
- `provisional`
- `promotion_frontier`
- `blocked`
- `promoted`

It must remain lane-level only:

- what exists
- what is implemented vs planning-ready
- what remains blocked

It must not drift into candidate-level blocker enumeration.

When a lane is in `promotion_frontier`, it must point to `promotion_frontier.md` for variant-level truth.

### `docs/10_architecture/promotion_frontier.md`

This must be the hard-truth surface.

It must keep role truth separate from readiness truth.

It must list current candidate variants or lanes with explicit fields for:

- `role_truth`
- `readiness_truth`
- `promotion_endpoint_selectable`
- `blocker_families`
- `blockers`
- `control_source`

It must use one role vocabulary:

- `bridge`
- `comparison_only`
- `promotion_candidate_in_principle`

It must use the repo's existing blocker doctrine:

- one cleared blocker clears one blocker only
- role truth and readiness truth stay separate

## Required Program-Lane Model

The later docs must model at least these lanes if repo truth supports them:

- market-data truth
- rule-strategy lane
- ML-strategy lane
- promotion/hardening lane
- execution lane
- observability/UI lane

Locked expected current posture:

- market-data truth lane: `provisional`
- rule-strategy lane: `promotion_frontier`
- ML-strategy lane: `promotion_frontier`
- promotion/hardening lane: `provisional`
- execution lane: `blocked`
- observability/UI lane: `provisional`

If a lane needs nuance, put that nuance in lane description prose, not by inventing a second status vocabulary.

## Required Promotion-Frontier Mapping

The frontier doc must, at minimum, carry current truth for:

### Rule-strategy side

- `momentum_baseline_v1`
- `momentum_regime_gated_spy_10m_sma_cash_v1`
- `momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1`

Required rule-side source-of-truth hook:

- `control_source = app/rule_strategy_registry.py + app/rule_strategy_promotion.py`

The frontier file may summarize current blocker truth, but it must not independently invent it.

### ML side

- `ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1`
  - `role_truth = bridge`
  - `readiness_truth = not_promotion_ready`
  - `promotion_endpoint_selectable = false`
- `ml_ols_forward_return_20_monthly_top20_long_only_equal_weight_v1`
  - `role_truth = comparison_only`
  - `readiness_truth = blocked`
  - `promotion_endpoint_selectable = false`
- `ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1`
  - `role_truth = promotion_candidate_in_principle`
  - `readiness_truth = blocked`
  - `promotion_endpoint_selectable = true`

Required ML-side source-of-truth hook:

- `control_source = app/ml_strategy_registry.py + app/ml_strategy_promotion.py`

## Required Handoff Stance For Old Control Files

### `current_phase.md`

Keep it, but convert it into a legacy shim.

The opening paragraph must immediately remove its live authority.

Required handoff stance:

- the numbered phase stack is historical record through phase 08
- the live repo is now governed by:
  - `docs/10_architecture/current_control_state.md`
  - `docs/10_architecture/program_map.md`
  - `docs/10_architecture/promotion_frontier.md`

The file must stop sounding authoritative the moment it opens.

### `roadmap.md`

Keep it as historical phase-order record only.

It must explicitly say:

- it is not the live forward roadmap anymore
- the live forward roadmap is now `docs/10_architecture/program_map.md`

## Required Discovery Updates

Update the canonical discovery surfaces so the new model is actually discoverable.

At minimum:

- `docs/doc_index.md`
- `docs/10_architecture/repo_skeleton_roadmap_view.md`
- `current_phase.md`
- `roadmap.md`

`repo_skeleton_roadmap_view.md` may remain a visualization doc, but it must point to the new control trio and stop implying the old roadmap model is the whole live truth.

## Validation Required

- verify the new packet and matching review exist
- verify the three new architecture docs exist
- verify `current_phase.md` is reduced to a legacy shim
- verify `roadmap.md` is explicitly historical-only
- verify `docs/doc_index.md` surfaces the new control trio first
- verify `docs/10_architecture/repo_skeleton_roadmap_view.md` points to the new control model
- run `python3 scripts/validate_docs.py`

If unrelated pre-existing doc failures remain, record them explicitly in the matching review and keep them separate from this slice.

## Done Means

This slice is done only when:

- a reader can immediately find the live control state
- a reader can immediately find the live forward roadmap
- a reader can immediately find the promotion frontier
- the old phase docs remain intact as history
- the old control files stop pretending they still explain the live repo by themselves
