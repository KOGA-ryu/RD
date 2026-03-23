- status: active
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# Review: Docs Skeleton Pass

## Claimed Change

Stabilize and synchronize the phase 00 docs operating system so the repo no longer behaves like a placeholder scaffold.

This pass updates the repo to reflect that core semantic files are now real project-shaping documents rather than reserved stubs. It also aligns the active control surfaces with the hardened artifact, lineage, and contract model for `rudedude` as an ML-first market-data platform.

## Files Touched

- top-level control docs:
  - `endgame.md`
  - `current_phase.md`
  - `repo_map.md`
  - `method.md`
  - `roadmap.md`
- architecture docs under `docs/10_architecture/`
- contract docs under `docs/20_contracts/`
- phase docs under `docs/30_build_phases/`
- active task/review surfaces under:
  - `docs/40_task_briefs/active/`
  - `docs/60_reviews/active/`
- repo operating docs:
  - `docs/doc_index.md`
  - `docs/repo_hygiene.md`
- historical packet folders where stale active material may need to be moved:
  - `docs/40_task_briefs/completed/`
  - `docs/40_task_briefs/superseded/`
  - `docs/50_question_packets/resolved/`
  - `docs/50_question_packets/superseded/`
  - `docs/60_reviews/accepted/`
  - `docs/60_reviews/archived/`

## Contract Impact

This pass materially changes the repo control surface.

It does all of the following:

- removes the assumption that `endgame.md`, `artifact_lineage.md`, and `dataset_builder.md` are shallow reserved docs
- hardens the architecture around explicit artifact lineage, typed IDs, and stage boundaries
- clarifies that training, prediction, and simulation are separate first-class stages
- reframes phase 00 as stabilization and synchronization rather than placeholder creation
- establishes a cleaner reading order from mission to architecture to contracts to active work
- makes phase 01 entry conditional on doc alignment rather than informal readiness

No substantive application implementation is introduced in this pass.

## Risks

- stale docs may still remain in active folders and continue to mislead later work
- untouched top-level docs may still contain older mission language or stale scope assumptions
- `doc_index.md` and `repo_map.md` can drift again if future changes do not update them in the same slice
- phase 01 work could begin before stale planning material is fully retired
- there is still no automated validation for link integrity, metadata headers, or active-folder hygiene

## Missing Tests

There is still no automated doc validation layer.

At minimum, the repo still lacks automated checks for:

- required metadata headers on substantial markdown files
- relative link validity
- canonical-doc index consistency
- stale active-doc detection
- active versus historical folder hygiene
- contradiction checks between `current_phase.md`, phase docs, task briefs, and active reviews

## Cleanup Needed

Before phase 00 is considered fully accepted:

- move this review out of `active/` once phase 00 is accepted
- retire, resolve, supersede, or archive any stale active question packets still referring to reserved semantic docs
- confirm that no active task brief or review still describes hardened semantic docs as placeholders
- verify that `doc_index.md` and `repo_map.md` match the repo after final cleanup moves

## Follow-On Work

- open phase 01 with a bounded market-data foundation implementation brief
- create the first code-bearing task packet for canonical bar ingestion, normalization, and retrieval
- add a lightweight doc-validation pass for metadata headers, relative links, and active-folder hygiene
