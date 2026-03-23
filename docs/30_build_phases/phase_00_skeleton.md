- status: active
- canonical_for: phase_00_definition
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Phase 00: Repo Skeleton And Doc Operating System

## Purpose

Phase 00 establishes the repo’s docs layer as a stable execution control plane for `rudedude`.

This phase closes only when the repo can move into code-bearing work without ambiguity about:

- project identity
- artifact lineage
- contract boundaries
- active scope
- document authority
- doc lifecycle and cleanup rules

## Phase Goal

Turn the current markdown scaffold into an internally consistent operating system for an ML-first market-data platform.

This is no longer a placeholder-creation phase. Core semantic docs now exist and have been materially hardened. The job of phase 00 is to synchronize the repo around those truths and remove stale assumptions from active circulation.

## Why This Phase Exists

The repo has already crossed the threshold from “skeleton with reserved docs” into “docs-first system with real semantic weight.”

That creates a different requirement:

- control docs must now agree with hardened contracts
- no active doc should still describe core semantic files as shallow placeholders
- the repo must have a clean reading order
- stale planning packets must not remain in active folders
- phase 01 must begin from an aligned doc base, not from contradictory scaffolding

## Canonical Inputs

This phase is governed by the following docs:

- [../../current_phase.md](../../current_phase.md)
- [../../endgame.md](../../endgame.md)
- [../../repo_map.md](../../repo_map.md)
- [../../method.md](../../method.md)
- [../doc_index.md](../doc_index.md)
- [../repo_hygiene.md](../repo_hygiene.md)
- [../10_architecture/artifact_lineage.md](../10_architecture/artifact_lineage.md)
- [../20_contracts/canonical_bars.md](../20_contracts/canonical_bars.md)
- [../20_contracts/feature_store.md](../20_contracts/feature_store.md)
- [../20_contracts/label_store.md](../20_contracts/label_store.md)
- [../20_contracts/dataset_builder.md](../20_contracts/dataset_builder.md)
- [../20_contracts/training_runs.md](../20_contracts/training_runs.md)
- [../20_contracts/prediction_artifacts.md](../20_contracts/prediction_artifacts.md)
- [../20_contracts/simulation_runs.md](../20_contracts/simulation_runs.md)
- [../20_contracts/typed_ids.md](../20_contracts/typed_ids.md)

## Active Work Surfaces

- current phase control: [../../current_phase.md](../../current_phase.md)
- active task brief: [../40_task_briefs/active/task_phase_00_repo_skeleton.md](../40_task_briefs/active/task_phase_00_repo_skeleton.md)
- active review: [../60_reviews/active/review_docs_skeleton_pass.md](../60_reviews/active/review_docs_skeleton_pass.md)

### Question Packet Status

There is no canonical active question packet required to close phase 00.

Any packet still framed around “reserved semantic docs” is stale and should be resolved, superseded, or archived during this phase.

## Scope In

- synchronize phase-control docs with the hardened semantic base
- align top-level mission and operating docs with the current ML-first project identity
- remove stale “reserved stub” assumptions from active docs
- verify canonical reading order across mission, architecture, contracts, and execution docs
- clean active folders so they contain only truly active material
- move stale task briefs, question packets, and reviews into the correct historical folders
- ensure `doc_index.md` and `repo_map.md` reflect actual repo structure and authority
- define an explicit handoff gate to phase 01

## Scope Out

- substantive application logic
- storage backend implementation
- ingest, feature, label, dataset, training, prediction, or simulation code
- reopening already hardened core contracts unless a contradiction or rendering break is found
- new first-class artifact classes not already covered by canonical docs
- speculative future docs that do not help close phase 00

## Required Work Products

Phase 00 must produce all of the following:

1. a coherent docs operating system  
2. synchronized phase-control surfaces  
3. cleaned active-versus-historical doc separation  
4. accurate canonical reading order and doc map  
5. an explicit phase 01 entry gate  

## Required Surfaces To Verify

At minimum, this phase must verify and synchronize:

- [../../current_phase.md](../../current_phase.md)
- [../../endgame.md](../../endgame.md)
- [../../repo_map.md](../../repo_map.md)
- [../../roadmap.md](../../roadmap.md)
- [../../method.md](../../method.md)
- [../doc_index.md](../doc_index.md)
- [../repo_hygiene.md](../repo_hygiene.md)
- [../40_task_briefs/active/task_phase_00_repo_skeleton.md](../40_task_briefs/active/task_phase_00_repo_skeleton.md)
- [../60_reviews/active/review_docs_skeleton_pass.md](../60_reviews/active/review_docs_skeleton_pass.md)

## Contracts Touched

This phase is allowed to touch wording and alignment around the following contracts, but should not casually reopen their semantics:

- canonical bars
- feature store
- label store
- dataset builder
- training runs
- prediction artifacts
- simulation runs
- typed IDs
- artifact lineage

If a contradiction is found, fix the contradiction explicitly and record it in the active review or an ADR rather than silently drifting the contract language.

## Hygiene Requirements

During phase 00, the repo must obey all of the following:

- every substantial markdown file has status metadata
- active docs live in active folders
- completed, resolved, accepted, superseded, and archived docs are moved to the correct locations
- repo-relative links only
- no machine-local absolute paths
- no new duplicate source-of-truth docs for mission, endgame, current phase, or core contracts
- stale docs must not remain active just because they still parse or render
- if a canonical doc moves or changes role, `doc_index.md` must be updated in the same slice

## Validation Targets

Phase 00 is not validated by application tests. It is validated by repo integrity checks.

The required validation targets are:

- metadata headers are present on substantial docs
- `doc_index.md` points to the actual canonical docs
- `repo_map.md` matches real folder ownership
- `current_phase.md`, this phase doc, the active task brief, and the active review agree on scope and exit criteria
- no active doc still describes `endgame.md`, `artifact_lineage.md`, or `dataset_builder.md` as reserved stubs
- active folders contain only active material
- superseded, resolved, accepted, and archived materials are stored in the correct locations
- major relative links resolve correctly
- no non-placeholder implementation logic was introduced during this phase

## Risks

The main risks in phase 00 are:

- stale placeholder language surviving in active docs
- contradictory scope statements across phase, task, and review surfaces
- old packets remaining active and misleading future work
- codex expanding into implementation before the docs gate is closed
- top-level docs drifting away from the hardened artifact and lineage contracts

## Exit Criteria

Phase 00 is complete only when all of the following are true:

- `current_phase.md`, this phase doc, the active task brief, and the active review are internally consistent
- the repo has one clear canonical reading path from mission to architecture to contracts to active work
- no active doc still treats core semantic files as reserved placeholders
- stale task briefs, question packets, and reviews have been retired, resolved, accepted, superseded, or archived correctly
- `doc_index.md` and `repo_map.md` reflect the real repo
- the docs layer is clean enough that phase 01 can begin without re-litigating project identity or contract boundaries
- no substantive implementation logic was introduced during phase 00
- the first bounded code-bearing target for phase 01 is named explicitly

## Completion Evidence

To close this phase, the repo should be able to show:

- which active docs were synchronized
- which stale active docs were moved or retired
- which canonical docs changed during stabilization
- what exact gate condition now allows phase 01 to start

## Phase 01 Entry Gate

Phase 01 may begin only when:

- phase 00 control docs are aligned
- the hardened contract set is stable enough to drive implementation
- stale active planning material has been cleared
- a bounded code-bearing target has been named
- the active task brief for phase 01 exists

## Follow-On Phase Dependencies

Successful completion of phase 00 enables:

- phase 01 market-data foundation work
- first bounded implementation slice for canonical bar ingestion, normalization, and retrieval
- first code-bearing tests driven directly from locked contracts rather than from speculative prose

## Control Rule

If a proposed change:

- weakens artifact lineage
- makes timing semantics less explicit
- reopens settled contract boundaries without cause
- or begins implementation work before the phase 01 gate is satisfied

then it is out of scope for phase 00.