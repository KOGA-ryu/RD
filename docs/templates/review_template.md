- status: active
- canonical_for: review_template
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Review Template

## Purpose

Use this template to review one bounded slice of work in `rudedude`.

A review is not a change log and not a planning note.
Its job is to record:
- what the slice claimed to do
- what actually changed
- whether the change respected the active control boundary and controlling docs
- what risks remain
- what cleanup is still required
- what should happen next

A review should make it possible for another reader to decide whether the slice is ready to accept, still active, or needs remediation.

## Review Metadata

- review_id:
- status:
- owner:
- current_control_state:
- related_program_map:
- related_promotion_frontier:
- related_task_brief:
- related_question_packet:
- reviewed_on:
- reviewer:
- change_window:

## Review Status

State whether this review is:
- preparatory
- active
- accepted
- blocked
- needs remediation
- archived

Then state, in plain language, what that status means for the current slice.

Examples:
- the slice is still being implemented and this review is the live control surface
- the slice is complete enough to review but not yet accepted
- the slice exposed contradictions that must be fixed before acceptance
- the slice is accepted and should move out of `active/`

## Reviewed Slice

Describe the bounded slice being reviewed.

Include:
- the concrete outcome the slice was supposed to produce
- the files or subsystems it was allowed to touch
- the boundary it was supposed to protect

Do not describe a whole phase if the actual slice was narrower.

## Control And Task Alignment

- current control state: `[path]`
- live roadmap, if relevant: `[path or none]`
- promotion frontier, if relevant: `[path or none]`
- task brief: `[path]`
- related question packet: `[path or none]`
- endgame: `[path]`

State whether the reviewed slice remained inside the active control boundary and task brief.

If it did not, say exactly where it widened.

## Review Class

Mark the dominant kind of slice being reviewed:
- docs-only
- code-bearing
- cleanup/synchronization
- contract hardening
- review/remediation

If the slice mixed classes, state the dominant class and the allowed secondary work.

## Claimed Change

State what the slice claimed it would do.

This should usually come from the task brief, not from memory.

Good form:
- align `prediction_artifacts.md` to `training_runs v2` fold-membership semantics
- implement the first bounded canonical-bar ingestion path under the active market-data lane
- clean and synchronize live control docs after a control-surface rewrite

## What Actually Changed

Record what actually changed.

Separate this into:

### Canonical docs changed

List any architecture, contract, live-control, or mission docs that changed.

### Materialization-provenance docs changed

List any reviews, run-oriented docs, storage/materialization notes, or other execution-facing surfaces that changed.

### Implementation files changed

List any code, tests, fixtures, migrations, or scripts that changed.

If expected files did not change, note that explicitly.

## Files Touched

List exact file paths where possible.

Group by type if useful:
- control docs
- architecture docs
- contract docs
- templates
- code
- tests
- fixtures

If a whole folder moved, explain why a folder-level listing is appropriate.

## Semantic-Entry Versus Materialization-Provenance Impact

State which truth class the slice changed.

### Semantic-entry surfaces changed

List any files that define what an artifact, spec, config, phase, or boundary *is*.

Examples:
- contract docs
- architecture docs
- typed-ID rules
- lineage rules
- live control docs

### Materialization-provenance surfaces changed

List any files that define how one concrete build, run, or review is recorded.

Examples:
- run-record contracts
- review docs
- storage references
- per-slice cleanup notes
- runtime metadata handling

### Review check

Confirm whether the slice kept semantic-entry rules separate from materialization-provenance facts.

If it did not, describe the leak precisely.

## Contract Impact

List the contract docs this slice relied on or changed.

For each materially affected contract, state whether the slice:
- relied on the contract as written
- clarified wording only
- fixed a contradiction
- changed semantics
- exposed a missing contract surface

If a contract gap was exposed, state whether it was fixed in the same slice or deferred.

## Architecture Impact

List the architecture docs this slice relied on or changed.

Typical examples:
- `system_overview.md`
- `artifact_lineage.md`
- `data_flow.md`
- `module_responsibilities.md`
- `storage_strategy.md`
- `hot_paths_vs_orchestration.md`

State whether the slice remained consistent with the architecture layer.

## Validation Checked

Record the checks actually performed.

For docs-only slices, this may include:
- control docs agree on scope and status
- canonical links resolve
- stale active docs were moved correctly
- no active doc still carries outdated placeholder language
- canonical reading order is still valid

For code-bearing slices, this should include the exact checks run, such as:
- named tests
- fixture checks
- retrieval checks
- contract assertions
- failure-mode checks
- benchmark or lint steps, if required by the task

Do not list checks that were expected but not actually performed.

## Missing Tests Or Validation

List the checks that should have existed for safe acceptance but are still missing.

Be concrete.

Examples:
- no test covers conflicting duplicate handling
- range retrieval works manually but has no fixture-locked test
- review did not verify that runtime provenance stayed out of deterministic identity
- active docs were changed but `doc_index.md` was not rechecked

If nothing is missing, say why that conclusion is justified.

## Risks

List the main remaining risks after the slice.

Prefer specific risks over generic caution.

Examples:
- semantic-entry change was made but one downstream contract was not yet synced
- slice remained within phase scope but left a naming inconsistency in active docs
- implementation works on fixtures but does not yet prove partition-boundary behavior
- review found one contract ambiguity that has not yet been converted into a question packet

## Acceptance Checks

List the exact conditions that must be true before this review can be accepted.

These should be phrased as verifiable conditions.

Good examples:
- active control docs agree on phase scope
- no active doc still describes core v2 contracts as placeholders
- exact-key and ordered-range retrieval both pass fixture-backed tests
- deterministic artifact identity is not influenced by runtime timestamps or local paths
- cleanup moves have been completed and recorded

## Acceptance Decision

State one of the following:
- accepted
- not yet accepted
- blocked
- needs remediation

Then explain why.

If the slice is not accepted, say exactly what must change before acceptance.

## Deferred Scope To Defend

List the nearby work that should remain deferred.

This section prevents the review from quietly reopening the slice.

Examples:
- do not expand from canonical bars into feature generation
- do not expand from contract sync into broad platform rewrites
- do not widen the live control boundary before control docs move
- do not add optimization work while correctness checks are still missing

## Cleanup Needed

Record the cleanup still required before this review can move out of `active/`.

Examples:
- move replaced docs to `superseded/`
- move this review to `accepted/` once conditions are satisfied
- resolve or archive question packets opened by this slice
- update `doc_index.md` after a canonical doc move
- remove stale references from phase or task files

Cleanup is part of completion, not a future courtesy.

## Follow-On Work

State the most likely next slice if this review is accepted.

This should be narrow and phase-aware.

Examples:
- tighten the next downstream contract that now depends on this slice
- open the next bounded code-bearing market-data task
- repair one exposed contract gap before new implementation begins

## Review Control Rule

If the reviewed slice:
- weakens artifact lineage
- makes timing semantics less explicit
- blurs semantic-entry rules with materialization-provenance facts
- expands beyond the active control boundary or task brief without updating the controlling docs
- leaves required validation absent while implying acceptance
- or leaves cleanup undone in a way that confuses the next slice

then this review should not be marked accepted.

## Usage Notes

- one review should focus on one bounded slice
- the review should be updated as work advances, not rewritten from scratch each time
- a review should describe reality, not just restate task intent
- if the slice exposed a real unresolved design fork, open or update a question packet instead of hiding the issue in review prose
- when a review becomes accepted, move it out of `active/` according to `repo_hygiene.md`
