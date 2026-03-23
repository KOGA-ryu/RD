- status: active
- canonical_for: repo_map
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Repo Map

## Purpose

This file defines the structural map of `rudedude`.

It answers:

- which folders and top-level files exist for what purpose
- which surfaces are semantic control docs versus execution work surfaces
- where code belongs
- where historical material belongs so it does not interfere with active work

This file is about repo structure and ownership.

It is not:

- the project mission
- the end-state definition
- the active phase controller
- the roadmap
- the contract layer

Use:

- `endgame.md` for finished-state meaning
- `current_phase.md` for active scope
- `roadmap.md` for phase order
- `docs/doc_index.md` for reading order

## Structural Principles

The repo is organized around five layers:

1. top-level control docs  
2. docs control plane under `docs/`  
3. implementation code under `app/`  
4. tests under `tests/`  
5. operational helpers under `scripts/`  

The docs layer defines semantic and execution control.

The code layer implements those decisions.

The test layer enforces those decisions.

The script layer may support the workflow, but scripts do not become a source of truth for project semantics.

## Repo Shape

```text
rudedude/
├── README.md
├── endgame.md
├── current_phase.md
├── roadmap.md
├── method.md
├── repo_map.md
├── app/
├── tests/
├── scripts/
└── docs/
    ├── doc_index.md
    ├── repo_hygiene.md
    ├── 00_mission/
    ├── 10_architecture/
    ├── 20_contracts/
    ├── 30_build_phases/
    ├── 40_task_briefs/
    ├── 50_question_packets/
    ├── 60_reviews/
    ├── 70_decisions/
    ├── 80_glossary/
    └── 90_archive/
```

## Top-Level Control Files

### `README.md`

Use as the external and first-entry overview.

It should answer:

- what the project is
- what to read first
- where the canonical docs live
- how to orient a new reader quickly

It should not try to restate the full contract layer.

### `endgame.md`

Use as the semantic top of the repo.

It defines:

- what `rudedude` is trying to become
- what “done” means
- what major subsystems must exist at finish
- what would count as architectural failure

### `current_phase.md`

Use as the active execution controller.

It defines:

- what phase is active now
- what is in scope now
- what is explicitly out of scope now
- what gate must be satisfied before the next phase begins

### `roadmap.md`

Use as the binding phase sequence.

It defines:

- phase order
- the intent of each phase
- what each phase is expected to establish
- entry conditions for later phases

### `method.md`

Use as the working method and collaboration loop.

It defines:

- how docs, coding work, review, and question packets interact
- how Codex and external reasoning assistance should hand work off
- what discipline governs repo hygiene and bounded implementation

### `repo_map.md`

Use this file for physical repo ownership only.

It defines:

- where different classes of information belong
- how folders relate to one another
- what should be active versus historical
- what should never be used as a semantic source of truth

## Docs Control Plane

The `docs/` tree is the project’s internal operating system.

### `docs/doc_index.md`

This is the reading-order entry point.

Use it when the question is:

- what should I read first
- which doc is canonical for this subject
- where is the active work happening

### `docs/repo_hygiene.md`

This is the lifecycle and cleanup policy.

Use it for:

- active vs archived separation
- supersession rules
- status metadata expectations
- cleanup requirements after each slice

### `docs/00_mission/`

Owns mission-expansion docs.

This folder should explain:

- project brief
- end-state expansion
- success criteria

These docs elaborate the top-level purpose, but should remain subordinate to `endgame.md` for finished-state meaning.

### `docs/10_architecture/`

Owns architecture-level docs.

This folder should contain the structural explanation of:

- system overview
- module responsibilities
- data flow
- storage strategy
- hot paths versus orchestration
- artifact lineage

These docs explain how the system is arranged. They do not replace artifact contracts.

### `docs/20_contracts/`

Owns contract-level definitions.

This is the semantic boundary layer for:

- artifacts
- specs
- configs
- invariants
- lineage registry behavior

If implementation and contracts disagree, the contracts are the semantic authority until intentionally revised.

### `docs/30_build_phases/`

Owns per-phase definitions.

Each file defines:

- phase goal
- scope in and scope out
- exit criteria
- gating conditions
- dependencies on earlier phases

This folder explains phase intent. It does not replace `current_phase.md` for active scope.

### `docs/40_task_briefs/`

Owns execution packets for coding work.

Subfolders:

- `active/` for work that currently drives implementation
- `completed/` for recently finished packets worth keeping nearby
- `superseded/` for replaced or invalidated packets

This is where Codex-facing bounded work should live.

### `docs/50_question_packets/`

Owns bounded reasoning or design questions.

Subfolders:

- `active/`
- `resolved/`
- `superseded/`

Use this folder when implementation is blocked by a real semantic or design fork that should be answered explicitly.

### `docs/60_reviews/`

Owns review surfaces.

Subfolders:

- `active/`
- `accepted/`
- `archived/`

Reviews track:

- what changed
- what risk remains
- what was deferred
- what must be checked next

### `docs/70_decisions/`

Owns ADR-style durable decisions.

Use this folder when a design choice should stop being re-litigated across future slices.

### `docs/80_glossary/`

Owns stable terminology.

Use it to keep naming consistent across contracts, architecture, tests, and implementation.

### `docs/90_archive/`

Owns historical material that should not remain active.

This folder exists so old notes can be kept without contaminating the live control plane.

## Implementation Surfaces

### `app/`

This is the production implementation surface.

It should contain the code that realizes the artifact graph and supporting services described by the docs.

Rules:

- semantics come from the contract layer, not from ad hoc code comments
- code should implement explicit boundaries rather than collapse stages together
- scripts or notebooks must not become shadow implementations of first-class stages

### `tests/`

This is the verification surface.

It should contain:

- contract tests
- invariants tests
- integration tests across stage boundaries
- regression tests for lineage, timing, and artifact behavior

Tests should anchor behavior to canonical contracts whenever possible.

### `scripts/`

This is the operational helper surface.

Use it for:

- repeatable local tooling
- developer utilities
- migration helpers
- maintenance commands

Do not use `scripts/` as a hiding place for core business logic, silent data shaping, or the only implementation of a first-class stage.

## Active Versus Historical Material

The repo distinguishes live control surfaces from historical reference.

### Live surfaces

These are expected to influence current work:

- top-level control docs
- `docs/doc_index.md`
- `docs/repo_hygiene.md`
- active phase docs
- active task briefs
- active question packets
- active reviews
- current contract and architecture docs

### Historical surfaces

These are kept for traceability, not current authority:

- `docs/40_task_briefs/completed/`
- `docs/40_task_briefs/superseded/`
- `docs/50_question_packets/resolved/`
- `docs/50_question_packets/superseded/`
- `docs/60_reviews/accepted/`
- `docs/60_reviews/archived/`
- `docs/90_archive/`

Historical material must not remain mixed into active folders.

## Authority Rules By Surface

Use this order when deciding what a surface is allowed to control.

- `endgame.md` controls finished-state meaning
- `current_phase.md` controls what is active now
- `roadmap.md` controls phase order
- `docs/20_contracts/` controls artifact and boundary semantics
- `docs/10_architecture/` controls structural interpretation across stages
- `docs/30_build_phases/` controls phase definitions
- `docs/40_task_briefs/active/` controls bounded execution packets
- `docs/60_reviews/active/` tracks current change risk and cleanup
- `app/` implements; it does not redefine canonical semantics on its own

## What Belongs Where

### Put it in top-level docs if it is:

- project-wide control information
- entry guidance
- phase control
- end-state meaning

### Put it in `docs/10_architecture/` if it is:

- a system-structure explanation
- a flow explanation
- a storage or module boundary explanation
- a lineage interpretation explanation

### Put it in `docs/20_contracts/` if it is:

- a formal artifact contract
- a spec/config contract
- a deterministic identity rule
- an invariants definition
- a registry contract

### Put it in `docs/30_build_phases/` if it is:

- phase intent
- phase gate
- phase exit criteria

### Put it in `docs/40_task_briefs/active/` if it is:

- a concrete bounded packet for Codex to execute now

### Put it in `docs/50_question_packets/active/` if it is:

- a constrained reasoning question needed to unblock work

### Put it in `docs/60_reviews/active/` if it is:

- a review of what changed in the current slice and what remains risky

### Put it in `app/` if it is:

- implementation code of a first-class system stage or support module

### Put it in `tests/` if it is:

- a behavioral assertion or regression guard

### Put it in `scripts/` if it is:

- an operational helper that does not become semantic truth

## What Must Not Happen

The following are repo-map violations:

- using `repo_map.md` as a duplicate roadmap
- storing active work packets only in chat instead of in the repo
- leaving stale task briefs or question packets in active folders
- putting core artifact semantics only in code or scripts
- using notebooks or scripts as the real implementation of first-class stages without corresponding code and contracts
- letting archive material remain mixed with active control surfaces
- treating storage paths or file names as lineage truth

## Change Control

This file must be updated in the same slice if any of the following change:

- top-level control files or their roles
- the `docs/` folder layout
- lifecycle folders under task briefs, question packets, or reviews
- the role of `app/`, `tests/`, or `scripts/`
- the repo’s active-vs-historical storage discipline

If this map is wrong, readers and coding agents will put the right information in the wrong place.

## Related Docs

- [README.md](README.md)
- [endgame.md](endgame.md)
- [current_phase.md](current_phase.md)
- [roadmap.md](roadmap.md)
- [method.md](method.md)
- [docs/doc_index.md](docs/doc_index.md)
- [docs/repo_hygiene.md](docs/repo_hygiene.md)
