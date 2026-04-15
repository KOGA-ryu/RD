- status: active
- canonical_for: task_brief_template
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Task Brief Template

## Objective

State the bounded outcome this slice must produce.

Write this as a concrete result, not a vague intention.

Good examples:
- align `training_runs.md` to `dataset_builder v2` fold-membership semantics
- implement the first bounded canonical-bar ingestion path under the active market-data lane
- clean and synchronize live control docs after a control-surface rewrite

## Why This Task Exists

Explain why this slice is necessary now.

Include:
- what changed or was clarified upstream
- what risk or drift this task is preventing
- why this task belongs in the current live control state rather than later

## Control Context

- current control state: `[path]`
- live roadmap, if relevant: `[path or none]`
- promotion frontier, if relevant: `[path or none]`
- active review: `[path]`
- related question packet, if any: `[path or none]`

## Task Class

Mark which kind of slice this is:
- docs-only
- code-bearing
- cleanup/synchronization
- contract hardening
- review/remediation

If the slice mixes classes, name the dominant one and state the allowed secondary work explicitly.

## Designated Owner

Mark the primary owner for this task:

- `Builder Dex`
- `Librarian Dex`
- `Builder Dex` and `Librarian Dex`

If there is a secondary supporting role, state that explicitly.

## Required Handoff Artifacts

State which downstream artifacts this task must produce.

Typical examples:

- `Implementation Result`
- `Curated Source Pack`
- `Librarian Improvement Log`

If the task does not require one of these, say so explicitly.

## Scope

### In Scope

List the exact outcomes and file surfaces this task is allowed to touch.

### Out Of Scope

List nearby work this task must not expand into.

Be explicit. This section prevents accidental scope creep.

## Canonical Inputs

List the docs that control this task.

Include only the files that actually govern the work.

Typical inputs may include:
- `endgame.md`
- `docs/10_architecture/current_control_state.md`
- `docs/10_architecture/program_map.md`
- `docs/10_architecture/promotion_frontier.md`
- the relevant architecture docs
- the relevant contract docs
- the active review
- the relevant ADRs

## Semantic-Entry Versus Materialization-Provenance Impact

State which truth class this task changes.

### Semantic-entry surfaces touched

List any files that define what an artifact, spec, config, phase, or boundary *is*.

Examples:
- contract docs
- architecture docs
- phase definitions
- typed-ID rules
- lineage rules

### Materialization-provenance surfaces touched

List any files that define how one concrete build, run, or change instance was produced or recorded.

Examples:
- run records
- review docs
- storage references
- execution metadata
- per-slice cleanup notes

### Rule

If semantic-entry rules change, update those docs first and treat materialization-provenance docs as downstream consequences.

## Contracts Touched

List the contract files this task may modify or rely on.

For each touched contract, state whether the task is allowed to:
- rely only
- clarify wording
- fix contradictions
- make semantic changes

Do not leave that implicit.

## Architecture Touched

List any architecture docs this task may modify or depends on.

Examples:
- `system_overview.md`
- `artifact_lineage.md`
- `data_flow.md`
- `module_responsibilities.md`
- `storage_strategy.md`

## Files Expected To Change

List the exact files or file groups expected to change.

Prefer concrete paths.

If a folder is listed instead of files, explain why.

## Files Not Expected To Change

List the adjacent files or folders that should remain untouched.

This section matters most for code-bearing slices.

## Constraints

State the non-negotiable rules for this task.

Typical constraints may include:
- repo-relative links only
- no new source-of-truth docs
- no runtime metadata leaking into deterministic artifact identity
- no widening beyond the active control boundary
- no silent contract drift
- no duplicate mission or scope language

## Validation Required

Name the exact checks required before the task can be considered complete.

For a docs-only task, this may include:
- control docs agree on scope
- canonical links resolve
- stale active docs were moved correctly
- no active doc still carries outdated placeholder language

For a code-bearing task, this should include:
- named tests
- fixture checks
- contract assertions
- failure-mode checks
- any required benchmark or lint step

## Risks

List the main ways this task can go wrong.

Prefer concrete risks over generic caution.

Examples:
- scope expansion beyond the active control boundary
- semantic-entry changes being smuggled into review docs
- stale active docs remaining in place and confusing future work
- implementation changing behavior without contract updates

## Deliverables

List what must exist when this task is done.

Keep this concrete and reviewable.

Examples:
- one updated contract doc
- one aligned architecture doc
- one active review updated to match the slice
- one code path plus tests and fixtures
- one cleanup move from `active/` to `resolved/`

## Done Means

Define the exact completion condition for this task.

A good `Done Means` section is specific enough that another person could verify it without guessing.

Include:
- what must be true
- what must no longer be true
- what evidence should exist in the repo

## Handoff Output

State what the task should leave behind for the next slice.

Typical outputs:
- updated active review
- next recommended file or slice
- unresolved contradictions, if any
- moved/superseded doc paths
- tests added or still missing

## Cleanup Required

State the cleanup work that is part of completion.

Examples:
- move stale docs out of `active/`
- update `doc_index.md`
- update the live control trio if the slice changes control truth
- archive or supersede replaced docs
- remove outdated wording from top-level control files

## Control Rule

State the stop condition for the task.

Template text:

If a proposed change:
- weakens artifact lineage
- makes timing semantics less explicit
- expands the slice past the active control boundary
- introduces a new source of truth unnecessarily
- or changes semantic-entry rules without updating the canonical docs

then it is out of scope for this task.
