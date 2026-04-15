- status: active
- canonical_for: project_shape_doctrine
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Project Shape Doctrine

## Purpose

This file defines how `rudedude` should be shaped as the repo grows beyond the current implemented ML artifact spine.

It exists to answer four questions:

- what should stay stable as the project grows
- what should stay modular and easy to change
- how scanner, backtesting, execution, and journaling should relate to one another
- how to build thin slices without losing the whole-project silhouette

Use:

- [current_control_state.md](current_control_state.md) for what is active now
- [program_map.md](program_map.md) for the live forward roadmap
- [system_overview.md](system_overview.md) for the repo's artifact-centered platform meaning
- [repo_skeleton_roadmap_view.md](repo_skeleton_roadmap_view.md) for the hybrid repo tree and planned backtesting lanes
- [../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md) for the current backtesting program packet

This is a doctrine and system-shape doc, not an execution packet.

## Control Truth

Current execution is governed by [current_control_state.md](current_control_state.md), not by this doctrine doc.

This doc does not activate:

- scanner implementation work
- live execution implementation work
- journaling implementation work
- a widened backtesting build lane

It gives the target shape for future work so the repo can grow coherently when bounded slices are explicitly activated.

## Core Doctrine

`rudedude` should be shaped as:

`stable platform -> shared capabilities -> product surfaces -> changing recipes`

That means:

- the center of gravity is the platform, not any one strategy family
- reusable capabilities should sit under the platform and serve multiple domains
- scanner, backtesting, execution, and journaling are peer product surfaces
- recipes, strategy ideas, scanner screens, and journal heuristics should remain the easiest things to change

This preserves two truths at once:

- we should understand the whole project shape early
- we should still build one thin slice at a time

## Four Operating Planes

The whole project should be read as four connected planes.

### 1. Data Plane

This plane owns the market-data truth that every other domain depends on.

It includes:

- ingest and canonicalization
- history slices and snapshots
- universe eligibility truth
- market-session and tradability boundaries

The data plane should be shared infrastructure, not recreated inside individual domains.

### 2. Decision Plane

This plane turns trusted market data into ranked or scored candidate decisions.

It includes:

- feature and label generation
- datasets, models, and predictions
- rule-based signals and rankings
- scanner candidate generation
- regime and eligibility filters

The decision plane should describe what looks interesting, not how capital is actually moved.

### 3. Action Plane

This plane turns decisions into actionable portfolio behavior.

It includes:

- actionability timing
- sizing and portfolio construction
- orders, fills, trades, positions, and cash
- simulation replay
- future live-execution orchestration
- durable ledgers and portfolio timeseries

The action plane is where execution truth lives.

### 4. Reflection Plane

This plane turns durable actions and outcomes into reviewable understanding.

It includes:

- reports and attribution
- robustness summaries
- journaling inputs and review notes
- tags, annotations, and promotion decisions
- post-trade and post-simulation analysis

The reflection plane should read durable truth from the earlier planes rather than inventing a shadow copy of it.

## Layer Model

### 1. Stable Platform

The stable platform should change slowly and carefully.

It includes:

- typed definitions, artifacts, and run records
- lineage and registry truth
- timing semantics
- retrieval and storage rules
- report surfaces that summarize durable outputs

The platform is the part we want to trust across many years of strategy and product change.

### 2. Shared Capabilities

Shared capabilities are reusable engines that multiple domains should call.

Examples include:

- universe selection and eligibility checks
- signal and ranking materialization
- portfolio sizing and exposure policy
- intent-to-order translation
- order, fill, trade, and portfolio ledger emission
- attribution and reporting helpers
- annotation and tagging surfaces

If a capability is needed in more than one domain, it should not remain domain-private for long.

### 3. Product Surfaces

Product surfaces are the domain-facing applications built from shared capabilities.

Target-state product surfaces are:

- scanner
- backtesting
- execution
- journaling

These surfaces should own orchestration, presentation, and domain-specific flow.

They should not each own a private copy of the same business rules.

### 4. Changing Recipes

Recipes are the fastest-moving layer.

Examples include:

- strategy definitions
- ranking formulas
- scanner templates
- regime filters
- journal tagging heuristics
- promotion thresholds

This is where experimentation should be cheap.

The current backtesting research lane is the canonical example: evolving source packs and strategy dossiers belong in the external wiki workstream until a reusable platform rule or Builder packet needs promotion into the repo.

## Domain Map

Only some of these product surfaces exist as repo packages today.

`app/backtesting/` exists now in baseline form.
Scanner, execution, and journaling are still target-state surfaces and should be introduced only through explicit slices.

### Scanner

Scanner should consume the data plane and decision plane, then emit candidate lists or ranked opportunities.

Scanner should reuse:

- universe eligibility logic
- signal materialization
- regime filters
- report and review surfaces

Scanner should not invent its own market-data truth or a second ranking engine when shared surfaces already exist.

### Backtesting

Backtesting should consume the data plane, decision plane, and action plane to evaluate recipes under explicit replay rules.

Backtesting should reuse:

- canonical market-data truth
- rule-based or model-based decision surfaces
- actionability and cost semantics
- shared ledgers and reporting outputs

Backtesting should not become a second project center or a second engine family unless an explicit packet proves the existing simulator cannot serve the need.

### Execution

Execution should consume candidate decisions or approved intents and turn them into live action.

Execution should reuse:

- tradability and eligibility checks
- sizing and portfolio policy inputs
- order and fill semantics where they match simulation meaning
- durable ledgers and attribution surfaces

Execution should not redefine trade truth separately from the durable action-plane record.

### Journaling

Journaling should consume reflection-plane inputs and durable action logs to produce structured review material.

Journaling should reuse:

- decision logs
- order, fill, trade, and position records
- attribution summaries
- annotations and tags

Journaling should not require a shadow portfolio database or manual reassembly of what the platform already knows.

## Cross-Domain Reuse Rules

When introducing a new feature, apply these rules:

- if the same logic will matter in two or more domains, extract it as a shared capability
- let product surfaces own orchestration and user flow, not core truth tables
- keep strategy and scanner recipes as configuration or dossier-level change where possible
- keep durable trade, position, and portfolio truth in the action plane
- let journaling read platform outputs rather than reconstructing them from prose
- let reflection surfaces summarize durable results rather than re-simulating them
- do not promote a new artifact family unless the existing contracts truly cannot express the need

## Thin-Slice Build Loop

The build loop should be:

1. map the whole organism
2. choose one thin slice with real reuse potential
3. implement it in one domain end to end
4. look across the other domains for immediate reuse
5. extract the reusable primitive if the reuse is real
6. move to the next slice without waiting for the entire system to be fully specified

The key discipline is:

- shape first
- slice second
- reuse third

This avoids two failure modes:

- over-designing the full internals before building anything
- solving the same problem four separate times in four product surfaces

## Preferred Cross-Domain Build Ladder

When the repo moves beyond the current hardening slice, the preferred project-shaped ladder is:

1. data trust and universe eligibility
2. candidate generation and signal materialization
3. action semantics and durable ledgers
4. reporting, attribution, and journaling inputs
5. rule-based recipe families on the shared harness
6. ML-driven recipe families on the same shared harness

This keeps the most reusable platform work ahead of the most changeable recipe work.

It also keeps strategy discovery important without making it the only thing the repo knows how to do.

## Design Checklist

Before adding a feature, answer these questions:

- which plane does it belong to
- is it a stable platform rule, a shared capability, a product surface, or a changing recipe
- which other domains will need the same logic soon
- where should the durable truth live
- can existing contracts express it already
- which tests should lock its meaning once implemented

If those questions are unclear, the feature is probably not sliced tightly enough yet.

## Repo And Wiki Split

The repo should remain the canonical home for:

- architecture and contract doctrine
- control packets and reviews
- shared capability code
- reusable tests

The wiki should remain the canonical home for:

- teardowns and source packs
- evolving strategy dossiers
- exploratory recipe notes
- other high-change research material that has not yet earned promotion into repo contracts or Builder packets

Promotion should happen only when an idea stops being a local recipe and becomes a reusable platform or implementation rule.

## This Doctrine Does Not Authorize

This file does not authorize:

- silently widening the active implementation slice
- recentering the repo on generic backtesting
- building four domain-specific copies of scanner, backtesting, execution, and journaling logic
- inventing a second simulator or a second opaque backtest artifact family by default
- moving the research canon out of the wiki and into the repo
- waiting for full-project internal detail before building any bounded slice

## References

- [../../endgame.md](../../endgame.md)
- [current_control_state.md](current_control_state.md)
- [program_map.md](program_map.md)
- [system_overview.md](system_overview.md)
- [module_responsibilities.md](module_responsibilities.md)
- [quant_research_doctrine.md](quant_research_doctrine.md)
- [repo_skeleton_roadmap_view.md](repo_skeleton_roadmap_view.md)
- [../20_contracts/simulation_spec.md](../20_contracts/simulation_spec.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
- [../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md](../40_task_briefs/active/task_post_phase_hardening_massive_backtesting_program_v1.md)
