- status: active
- canonical_for: phase_00_active_task_brief
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Task: Phase 00 Repo Skeleton

## Objective

Close phase 00 by stabilizing and synchronizing the repo’s docs operating system.

This task is not about creating more placeholders. Core semantic docs now exist and carry real project meaning. The job here is to align the active control surfaces with those hardened truths, remove stale planning drift, and prepare a clean handoff into phase 01.

## Phase

- phase doc: [../../30_build_phases/phase_00_skeleton.md](../../30_build_phases/phase_00_skeleton.md)
- current phase control: [../../../current_phase.md](../../../current_phase.md)
- active review: [../../60_reviews/active/review_docs_skeleton_pass.md](../../60_reviews/active/review_docs_skeleton_pass.md)

## Why This Task Exists

Earlier phase-00 work assumed several key files would remain shallow or reserved for later semantic editing.

That is no longer true.

The repo now has materially stronger versions of:
- [../../../endgame.md](../../../endgame.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- the broader core contract set under [../../20_contracts/](../../20_contracts/)

This task exists to make the rest of the repo stop behaving as if those files are still placeholders.

## Task Scope

### In Scope

1. synchronize the phase-00 control surfaces:
   - [../../../current_phase.md](../../../current_phase.md)
   - [../../30_build_phases/phase_00_skeleton.md](../../30_build_phases/phase_00_skeleton.md)
   - this task brief
   - [../../60_reviews/active/review_docs_skeleton_pass.md](../../60_reviews/active/review_docs_skeleton_pass.md)

2. align top-level operating docs and navigation docs with the current canonical reading order

3. remove stale “reserved semantic docs” or placeholder language from active docs

4. clean active folders so only truly active materials remain active

5. move stale task briefs, question packets, and reviews into the correct historical folders

6. define the exact gate that allows phase 01 to begin

### Out Of Scope

- substantive application logic
- storage backend implementation
- ingest, feature, label, dataset, training, prediction, or simulation code
- new first-class artifact classes
- speculative future docs not needed to close phase 00
- reopening already hardened contracts unless fixing a clear contradiction or render break

## Canonical Inputs

This task is governed by:

- [../../../endgame.md](../../../endgame.md)
- [../../../current_phase.md](../../../current_phase.md)
- [../../../repo_map.md](../../../repo_map.md)
- [../../../method.md](../../../method.md)
- [../../doc_index.md](../../doc_index.md)
- [../../repo_hygiene.md](../../repo_hygiene.md)
- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../20_contracts/feature_store.md](../../20_contracts/feature_store.md)
- [../../20_contracts/label_store.md](../../20_contracts/label_store.md)
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)

## Contracts Touched

This task may touch wording or alignment around:

- [../../10_architecture/artifact_lineage.md](../../10_architecture/artifact_lineage.md)
- [../../20_contracts/canonical_bars.md](../../20_contracts/canonical_bars.md)
- [../../20_contracts/feature_store.md](../../20_contracts/feature_store.md)
- [../../20_contracts/label_store.md](../../20_contracts/label_store.md)
- [../../20_contracts/dataset_builder.md](../../20_contracts/dataset_builder.md)
- [../../20_contracts/training_runs.md](../../20_contracts/training_runs.md)
- [../../20_contracts/prediction_artifacts.md](../../20_contracts/prediction_artifacts.md)
- [../../20_contracts/simulation_runs.md](../../20_contracts/simulation_runs.md)
- [../../20_contracts/typed_ids.md](../../20_contracts/typed_ids.md)

Do not casually reopen contract semantics. Fix only contradictions, broken links, formatting/render issues, or control-surface drift.

## Files Expected To Change

This task may change:

- top-level operating docs:
  - `README.md`
  - `roadmap.md`
  - `method.md`
  - `endgame.md`
  - `current_phase.md`
  - `repo_map.md`

- docs under:
  - `docs/00_mission/`
  - `docs/10_architecture/`
  - `docs/20_contracts/`
  - `docs/30_build_phases/`
  - `docs/40_task_briefs/`
  - `docs/50_question_packets/`
  - `docs/60_reviews/`
  - `docs/70_decisions/`
  - `docs/80_glossary/`
  - `docs/90_archive/`

- repo operating docs:
  - `docs/doc_index.md`
  - `docs/repo_hygiene.md`

## Files Not Expected To Change

This task should not introduce substantive changes under:

- `app/`
- `tests/`
- `scripts/`

Minimal placeholders are acceptable only if required to keep the repo structure coherent.

## Required Hygiene Actions

- move stale active docs into `completed/`, `resolved/`, `accepted/`, `superseded/`, or `archived/` as appropriate
- remove active references to “reserved semantic docs” where that is no longer true
- keep all links repo-relative
- do not add machine-local absolute paths
- ensure substantial markdown files retain metadata headers
- update [../../doc_index.md](../../doc_index.md) when canonical locations or reading order change
- avoid creating new duplicate source-of-truth docs for mission, endgame, current phase, or core contracts

## Validation Required

This task is validated by repo integrity, not by application tests.

Required checks:

- [../../../current_phase.md](../../../current_phase.md), the phase doc, this task brief, and the active review agree on:
  - objective
  - scope
  - risks
  - exit criteria

- no active doc still describes:
  - `endgame.md`
  - `artifact_lineage.md`
  - `dataset_builder.md`

  as reserved stubs or placeholder-only files

- [../../doc_index.md](../../doc_index.md) points to the correct canonical docs and active work surfaces

- [../../../repo_map.md](../../../repo_map.md) matches real folder ownership

- active folders contain only active material

- stale docs have been retired, resolved, accepted, superseded, or archived correctly

- no substantive application logic was added during this task

## Deliverables

This task must produce:

1. synchronized phase-00 control docs  
2. cleaned active-versus-historical doc separation  
3. updated repo navigation surfaces  
4. explicit phase-01 entry conditions  
5. a short reviewable summary of what was moved, retired, or corrected  

## Done Means

This task is done only when all of the following are true:

- phase-00 control surfaces are internally consistent
- the repo has one clear reading path from mission to architecture to contracts to active work
- stale placeholder language has been removed from active docs
- stale task briefs, question packets, and reviews are no longer sitting in active folders
- `doc_index.md` and `repo_map.md` reflect the repo as it actually exists
- phase 01 has a named entry gate
- no non-placeholder implementation work was introduced

## Handoff Output

At completion, leave behind:

- the updated active review
- any moved or superseded doc paths
- a concise note of unresolved contradictions, if any
- a clear recommendation for the first code-bearing target of phase 01

## Expected Next Slice

If this task completes cleanly, the next slice should open phase 01 market-data foundation work, starting with the first bounded implementation needed for canonical bar ingestion, normalization, and retrieval under the locked contracts.

## Control Rule

If a proposed change:
- weakens artifact lineage
- makes timing semantics less explicit
- reopens hardened semantics without a concrete contradiction
- or starts phase-01 implementation before the gate is satisfied

then it is out of scope for this task.