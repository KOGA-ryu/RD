- status: active
- canonical_for: repo_hygiene
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Repo Hygiene

## Purpose

This file defines repository cleanliness as part of implementation work.

In `rudedude`, hygiene is not cosmetic. It protects:

- one coherent project identity
- one readable artifact and contract graph
- one trustworthy live control surface
- one clean handoff path between user, Codex, and reasoning support

A repo that accumulates stale planning docs, duplicate contracts, broken links, or contradictory control files becomes harder to reason about than the code itself.

## Scope

This policy applies to:

- top-level control docs
- mission docs
- architecture docs
- contract docs
- build-phase docs
- task briefs
- question packets
- review docs
- ADRs
- glossary docs
- archive placement

It applies to both human edits and agent-generated edits.

## Core Rules

### 1. One source of truth per subject

Each major subject gets one canonical home.

Examples:

- finished-state meaning lives in `endgame.md`
- active-now truth lives in `docs/10_architecture/current_control_state.md`
- artifact semantics live in `docs/20_contracts/`
- architecture structure lives in `docs/10_architecture/`
- durable design choices live in `docs/70_decisions/`

If a canonical doc already exists, update it instead of creating a competing explanation.

### 2. Substantial markdown files carry metadata

Every substantial `.md` file must include a metadata header near the top.

Required fields:

- `status`
- `canonical_for`
- `supersedes`
- `superseded_by`
- `last_updated`
- `owner`

If a file does not merit metadata, it probably does not merit being a first-class repo doc.

### 3. Active and historical material stay separate

Active work must live in active surfaces.
Historical material must not remain mixed into active folders.

Required folder intent:

- `active/` = currently driving work
- `completed/` = finished work still useful for near-term traceability
- `resolved/` = answered question packets
- `accepted/` = reviews accepted into historical record
- `superseded/` = replaced by a newer active or canonical doc
- `archived/` or `docs/90_archive/` = historical reference only

### 4. Outdated docs are superseded or archived, not left in place

Do not keep stale files beside live files with names like:

- `old_...`
- `temp_...`
- `final_v2`
- `final_final`
- `notes_new`

If a document is replaced, either:

- move it to `superseded/`, or
- archive it, or
- explicitly mark it `superseded` and link forward to its replacement

### 5. Contract-moving changes must update canonical docs in the same slice

If a change affects:

- project identity
- artifact semantics
- lineage rules
- typed IDs
- live control scope
- folder ownership
- reading order

then the corresponding canonical docs must be updated in the same work slice.

Do not let implementation or planning move ahead while canonical docs describe an older truth.

### 6. Links are repo-relative only

Allowed:

- relative links within the repo

Forbidden:

- machine-local absolute filesystem paths
- editor-local links that only work on one machine

### 7. New docs need a clear home and lifecycle

Before creating a new markdown file, answer all of the following:

- what subject does it own
- why can this subject not live in an existing canonical doc
- where does it belong in the folder hierarchy
- is it active, completed, resolved, accepted, superseded, or archived
- who will update it when reality changes

If those answers are unclear, do not create the doc yet.

### 8. Cleanup is part of done

A slice is not done when the new text exists.
It is done when the repo is still coherent after the change.

That includes:

- moving stale docs out of active folders
- updating indexes and links
- syncing related control surfaces
- marking replaced docs correctly

### 9. Names stay lowercase and descriptive

Use lowercase names unless a required standard says otherwise.

Prefer names that reveal scope and lifecycle, for example:

- `phase_01_market_data.md`
- `task_phase_01_market_data.md`
- `review_phase_01_market_data.md`
- `adr_0001_ml_first_project_center.md`

Avoid vague names like:

- `notes.md`
- `ideas.md`
- `misc.md`

unless the containing folder already gives them precise meaning.

### 10. No placeholder docs without a current purpose

Do not create empty or speculative docs “for later.”

A first-class repo document must have:

- a current purpose
- a clear owner
- a clear lifecycle
- a meaningful link to active or canonical work

### 11. Do not duplicate semantic truth with materialization provenance

The repo now distinguishes between:

- semantic entries that define durable meaning
- materialization provenance that records how a concrete build or run was produced

Do not collapse those together casually in docs.

Examples:

- a deterministic artifact contract should not drift into execution-run semantics
- a canonical mission doc should not become a review log
- a review file should not become the only place where a real contract change is described

### 12. Live control surfaces must agree

The following files must remain mutually consistent for the active slice:

- `docs/10_architecture/current_control_state.md`
- `docs/10_architecture/program_map.md`
- `docs/10_architecture/promotion_frontier.md`
- the active task brief in `docs/40_task_briefs/active/`
- the active review in `docs/60_reviews/active/`

If these disagree, the repo is not clean.

## Required Metadata Semantics

### `status`

Allowed values include:

- `active`
- `draft`
- `superseded`
- `archived`

Historical folders may imply status, but the file should still carry it explicitly where practical.

### `canonical_for`

Use this to state the subject for which the file is the source of truth.
Use `none` only when the file is support material rather than a canonical surface.

### `supersedes` and `superseded_by`

Use these to make replacement chains explicit.

If a file replaces another live file, both ends of the chain should be discoverable without guesswork.

### `last_updated`

Update this whenever semantic content changes, not merely when formatting changes.

### `owner`

Allowed patterns include:

- `user`
- `codex`
- `shared`

This is responsibility metadata, not authorship vanity.

## Lifecycle By Folder Type

### `docs/30_build_phases/`

Phase docs define bounded project slices. They should change only when phase meaning changes.

### `docs/40_task_briefs/active/`

Contains the task packets currently driving implementation.

When a task is completed or replaced, move it out of `active/` immediately.

### `docs/50_question_packets/active/`

Contains unresolved reasoning problems that still block progress.

When answered, move to `resolved/` or `superseded/`.

### `docs/60_reviews/active/`

Contains the live review surface for current work.

When accepted, move to `accepted/` or `archived/`.

### `docs/70_decisions/`

Contains durable decisions, not temporary planning notes.

### `docs/90_archive/`

Historical reference only. Nothing in here should silently govern current work.

## Required Maintenance After Each Completed Slice

After each completed slice:

- update [10_architecture/current_control_state.md](10_architecture/current_control_state.md) if active scope changed
- update [10_architecture/program_map.md](10_architecture/program_map.md) if live roadmap truth changed
- update [10_architecture/promotion_frontier.md](10_architecture/promotion_frontier.md) if promotion-frontier truth changed
- update [doc_index.md](doc_index.md) if reading order, canonical locations, or active surfaces changed
- move completed task briefs out of `active/`
- move resolved question packets out of `active/`
- move accepted reviews out of `active/`
- mark replaced docs as superseded or archive them
- verify that canonical links still resolve
- verify that top-level control docs still agree with the active contract layer
- run [`../scripts/validate_docs.py`](../scripts/validate_docs.py) if present and maintained

## Sync Rules For Common Change Types

### If mission meaning changes

Update together as needed:

- `endgame.md`
- `docs/00_mission/project_brief.md`
- `docs/00_mission/end_state.md`
- `docs/00_mission/success_criteria.md`
- relevant ADRs
- `doc_index.md`

### If artifact semantics change

Update together as needed:

- relevant contract docs in `docs/20_contracts/`
- `docs/10_architecture/artifact_lineage.md`
- `docs/20_contracts/typed_ids.md`
- `docs/20_contracts/lineage_registry.md`
- `doc_index.md` if reading order changes

### If live control changes

Update together:

- `docs/10_architecture/current_control_state.md`
- `docs/10_architecture/program_map.md`
- `docs/10_architecture/promotion_frontier.md`
- active task brief
- active review
- `roadmap.md` only if historical phase-order interpretation changed materially

### If repo structure changes

Update together:

- `repo_map.md`
- `doc_index.md`
- this file if lifecycle rules changed

## Smells That Indicate Hygiene Failure

Treat the following as repo hygiene failures:

- two active docs describing the same subject differently
- active files still referring to retired placeholders or obsolete stubs
- review docs holding truths not reflected in canonical docs
- broken repo-relative links
- absolute local filesystem paths in repo docs
- active folders containing historical or superseded work
- contract semantics drifting away from architecture docs
- top-level control docs describing a different phase than the active task brief

## Minimum Review Checklist

Before considering a doc slice clean, confirm:

- is there one canonical home for each changed subject
- did I update all linked control surfaces that changed meaning
- did I move stale docs out of active folders
- did I preserve supersession links where useful
- did I keep links repo-relative
- did I avoid duplicating semantic truth in support docs
- does `doc_index.md` still point readers to the right place

## Enforcement Posture

Hygiene violations should be treated as real defects.

They are less visible than code bugs, but in a docs-first repo they create the same class of failure:

- bad assumptions
- wrong starting points
- inconsistent contracts
- wasted implementation work

## Related Docs

- [10_architecture/current_control_state.md](10_architecture/current_control_state.md)
- [10_architecture/program_map.md](10_architecture/program_map.md)
- [10_architecture/promotion_frontier.md](10_architecture/promotion_frontier.md)
- [doc_index.md](doc_index.md)
- [../repo_map.md](../repo_map.md)
- [../method.md](../method.md)
- [../roadmap.md](../roadmap.md)
- [70_decisions/adr_0001_ml_first_project_center.md](70_decisions/adr_0001_ml_first_project_center.md)
