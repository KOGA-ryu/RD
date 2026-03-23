- status: active
- canonical_for: working_method
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Method

## Purpose

This file defines the operating method for work inside `rudedude`.

Its job is to keep the repo moving from idea to bounded execution without drifting past the active slice, without creating contradictory docs, and without allowing implementation work to outrun the contract and architecture layer.

This file defines how work is done. It does not redefine project identity, endgame, or artifact semantics.

## Method Statement

Work in `rudedude` proceeds through a contract-led, docs-first control loop:

1. start from the canonical context
2. identify the active phase and active slice
3. identify the semantic-entry docs and materialization-provenance docs touched by the slice
4. narrow the slice into a task brief
5. implement only within the declared scope
6. validate against named checks or test targets
7. update the active review
8. clean up active-versus-historical docs
9. update navigation and phase state if the slice changed what is canonical or active

The default rule is simple:

no meaningful work should begin from memory, chat drift, or vague intent when the repo already contains the controlling docs.

## Canonical Starting Order

Every substantial slice should start from this reading order:

1. [docs/doc_index.md](docs/doc_index.md)
2. [endgame.md](endgame.md)
3. [current_phase.md](current_phase.md)
4. the matching phase file in [docs/30_build_phases/](docs/30_build_phases/)
5. the active task brief in [docs/40_task_briefs/active/](docs/40_task_briefs/active/)
6. the touched architecture and contract docs
7. the active review, if the slice is already in motion

If those sources disagree, follow the conflict order defined in [docs/doc_index.md](docs/doc_index.md).

## What Controls Work

Different docs control different things.

- [endgame.md](endgame.md) defines the finished-state target
- [current_phase.md](current_phase.md) defines what is in scope now
- `docs/30_build_phases/` defines phase-level goals and exit criteria
- `docs/40_task_briefs/active/` defines the bounded implementation packet
- `docs/10_architecture/` defines system structure, stage boundaries, and lineage interpretation
- `docs/20_contracts/` defines artifact semantics, definition objects, execution records, and boundary rules
- `docs/60_reviews/` records what changed, what remains risky, and what cleanup is still required
- [docs/repo_hygiene.md](docs/repo_hygiene.md) defines cleanup and document lifecycle rules

This method does not allow a task brief, note, or review to silently override a canonical contract.

## Semantic-Entry Versus Materialization-Provenance Rule

When a slice touches artifacts or lineage, first identify which class of truth is being changed.

### Semantic-entry surfaces

These define what something is.

Examples:
- spec contracts
- artifact contracts
- dataset and split semantics
- typed-ID rules
- lineage architecture
- architecture-level stage boundaries

### Materialization-provenance surfaces

These define how one concrete build or run was produced or recorded.

Examples:
- run records
- materialization metadata
- paths or storage references
- build timestamps
- emitted counts tied to one execution
- review notes about what changed in one slice

Do not let runtime or materialization metadata silently redefine semantic identity.

If a slice changes semantic identity rules, update the semantic-entry docs first and treat execution/materialization docs as downstream consequences.

## Required Inputs For A Code-Bearing Slice

A code-bearing slice must not start unless all of the following are available:

- [current_phase.md](current_phase.md)
- the matching phase doc
- an active task brief
- the relevant architecture docs
- the relevant contract docs
- named validation or test targets
- explicit exit criteria

If one of these is missing, create or repair the missing control doc before implementation continues.

## Required Inputs For A Docs-Only Slice

A docs-only slice must start with:

- [current_phase.md](current_phase.md)
- the matching phase doc
- the active task brief or cleanup objective
- the canonical docs being synchronized
- the review surface that will record the result
- the relevant hygiene rules

Docs-only work is still bounded work. It is not permission to rewrite the repo opportunistically.

## Standard Change Flow

Every normal slice should follow this order:

1. start at [current_phase.md](current_phase.md)
2. open the matching phase doc
3. confirm or update the active task brief
4. open the touched architecture and contract docs
5. identify whether the slice changes semantic-entry docs, materialization-provenance docs, or both
6. implement only the files allowed by the slice
7. validate against the named checks or test targets
8. update the active review
9. move stale docs out of `active/`
10. update [docs/doc_index.md](docs/doc_index.md) if navigation or canonical ownership changed
11. update phase status if the slice changes what is active next

## Scope Discipline

Work should stay inside the active slice.

That means:

- do not begin code work that the current phase does not authorize
- do not expand a bounded task into a broader subsystem rewrite without updating the controlling docs
- do not reopen hardened semantics casually once the contract layer has been locked
- do not create new top-level truths when a canonical doc already owns the subject
- do not smuggle semantic changes inside review notes or run metadata

When in doubt, narrow the slice instead of broadening it.

## When To Write A Task Brief

A task brief is required when work will:

- modify code
- change multiple docs across one bounded slice
- touch contract or architecture surfaces
- move a phase forward
- require a reviewable definition of done

Tiny typo fixes and obvious broken-link repairs may not need a fresh task brief if they are already covered by the active slice.

## When To Write A Question Packet

A question packet should be created when the work is blocked by:

- an unresolved design fork
- ambiguity between two viable contract shapes
- conflict between docs
- a missing semantic decision needed before implementation
- uncertainty about timing, lineage, split, or artifact boundaries

Question packets belong in [docs/50_question_packets/active/](docs/50_question_packets/active/) while unresolved.

They should be narrow, concrete, and tied to specific files.

## When To Write Or Update A Review

A review should be updated whenever a slice:

- changes canonical docs
- changes code under a bounded task
- resolves a design contradiction
- performs cleanup that affects active versus historical doc placement
- closes or materially advances a phase

The review is where the repo records what actually changed, what remains risky, what was deferred, and what should happen next.

## Cleanup Is Part Of Done

A slice is not complete just because the target file was changed.

A slice is complete only when:

- stale active docs were moved, superseded, resolved, accepted, or archived as needed
- canonical docs reflect the new truth
- navigation docs still point to the right places
- the active review captures the real result
- the repo is no more confusing than it was before the slice started

The method rejects “leave the cleanup for later” as a normal workflow.

## Rules For Updating Canonical Docs

Update canonical docs in the same slice when any of the following move:

- project meaning
- active phase scope
- module or folder ownership
- artifact contracts
- definition-object contracts
- lineage rules
- phase exit criteria
- canonical reading order

Do not silently change implementation while leaving the controlling docs stale.

## Rules For Working With Historical Material

Historical material should remain available without interfering with live work.

That means:

- active docs stay in `active/`
- completed work moves to `completed/`, `resolved/`, or `accepted/`
- replaced docs move to `superseded/` or `docs/90_archive/`
- old docs should not remain active just because they still parse or render

The repo should not accumulate haunted-mansion documents.

## Implementation Boundary Rule

The contract layer leads implementation.

Code should be written against locked semantics rather than using code to discover what the semantics should have been.

If implementation reveals a genuine contradiction in the docs, record it explicitly and fix the contract or architecture doc on purpose. Do not let implementation drift become the undocumented source of truth.

## Phase Movement Rule

Phase state must move deliberately.

When a slice changes what phase is active or what gate has been satisfied, update all of the following in the same slice when relevant:

- [current_phase.md](current_phase.md)
- the matching phase doc
- the active task brief
- the active review
- [docs/doc_index.md](docs/doc_index.md)

Do not let a review imply a phase change that the control docs have not actually recorded.

## Decision Standard

A change is good when it does one or more of the following:

- strengthens artifact lineage
- makes timing semantics more explicit
- keeps semantic-entry rules separate from materialization-provenance facts
- improves bounded execution discipline
- reduces ambiguity between docs and code
- improves reproducibility or auditability
- keeps the repo cleaner while work advances

A change should be rejected or deferred when it:

- weakens contracts for convenience
- blurs training, prediction, and simulation boundaries
- introduces new sources of truth unnecessarily
- expands scope without updating the controlling docs
- adds implementation while the current phase gate is still unresolved

## Reference Docs

- doc entry point: [docs/doc_index.md](docs/doc_index.md)
- endgame: [endgame.md](endgame.md)
- current phase: [current_phase.md](current_phase.md)
- project brief: [docs/00_mission/project_brief.md](docs/00_mission/project_brief.md)
- architecture: [docs/10_architecture/system_overview.md](docs/10_architecture/system_overview.md)
- lineage: [docs/10_architecture/artifact_lineage.md](docs/10_architecture/artifact_lineage.md)
- contracts: [docs/20_contracts/](docs/20_contracts/)
- repo hygiene: [docs/repo_hygiene.md](docs/repo_hygiene.md)
- task briefs: [docs/40_task_briefs/active/](docs/40_task_briefs/active/)
- question packets: [docs/50_question_packets/active/](docs/50_question_packets/active/)
- reviews: [docs/60_reviews/active/](docs/60_reviews/active/)
