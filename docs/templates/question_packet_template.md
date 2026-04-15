- status: active
- canonical_for: question_packet_template
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-13
- owner: shared

# Question Packet Template

## Purpose

Use this template when a bounded slice is blocked by a real design, contract, lineage, timing, or scope question that should be answered before implementation continues.

A question packet is not a brainstorming note.

It should reduce an unresolved issue to one narrow, reviewable problem tied to specific files and the active slice.

## Packet Metadata

- packet_id:
- status:
- owner:
- current_phase:
- related_phase_doc:
- related_task_brief:
- related_review:
- requested_by:
- target_answerer:
- created_on:
- decision_needed_before:

## Context

Describe the active slice in motion.

State:
- what work is being attempted
- what has already been locked
- what changed recently that made this question necessary
- why this question exists now instead of later

Keep this section factual and bounded.

## Exact Problem

State one exact blocking problem.

Good forms:
- yes/no decision
- choose between two or three explicit contract shapes
- confirm one boundary rule
- resolve one contradiction between named docs

Bad forms:
- broad brainstorming
- “what should we do?” with no file or boundary context
- multiple unrelated questions in one packet

## Why An Answer Is Needed Now

Explain what cannot proceed safely until this question is answered.

State:
- what slice is blocked
- what risk appears if the answer is guessed
- whether the blockage is semantic-entry or materialization-provenance related

## Affected Files

### Semantic-Entry Files

List the files that define what the thing *is*.

Examples:
- contract docs
- spec docs
- typed-ID rules
- lineage architecture docs
- mission or live-control docs when scope is the issue

### Materialization-Provenance Files

List the files that define how one concrete build, run, or review is recorded.

Examples:
- run-record contracts
- review docs
- active task briefs
- implementation files tied to one runtime path
- storage or manifest materialization notes

### Implementation Files

List code files only if they are directly affected by the unanswered question.

If no code should move until the answer lands, state that explicitly.

## Controlling Docs Read Before Asking

List the canonical docs already checked before opening this packet.

At minimum, include:
- `docs/10_architecture/current_control_state.md`
- `docs/10_architecture/program_map.md`
- `docs/10_architecture/promotion_frontier.md`
- the active task brief
- the active review, if one exists
- the relevant architecture docs
- the relevant contract docs

The point of this section is to show that the packet exists because the repo still has a real unresolved choice, not because the existing docs were skipped.

## Constraints

List the rules the answer must respect.

Typical constraints include:
- active control scope
- already-locked contract boundaries
- timing or leakage rules
- lineage and typed-ID rules
- storage independence
- backward compatibility requirements
- “do not introduce a new artifact class”
- “do not turn runtime metadata into semantic identity”

## Known Facts

List the facts already established by the repo.

This section should contain only grounded statements, not guesses.

## Open Uncertainties

List what remains uncertain after reading the controlling docs.

Keep these narrow.

## Options Already Considered

### Option A

- shape:
- pros:
- cons:
- why it is not already accepted:

### Option B

- shape:
- pros:
- cons:
- why it is not already accepted:

### Option C

- shape:
- pros:
- cons:
- why it is not already accepted:

Remove unused options instead of leaving empty shells.

## Recommended Default If No Answer Arrives

State the safest temporary fallback, if one exists.

This is not the requested decision. It is the least harmful stopgap if the packet cannot be answered immediately.

If no safe fallback exists, say so directly.

## Decision Needed

State the exact decision the answerer must make.

This section should be short enough that someone can quote it back as the question being resolved.

## Acceptable Answer Shape

State what a good answer must include.

Typical requirements:
- chosen option or explicit rejection of all current options
- contract or boundary reasoning
- exact files that should change
- what must remain unchanged
- downstream consequences for the active slice
- whether the answer changes phase or task scope

## What A Successful Answer Must Resolve

A successful answer should resolve all of the following:
- the blocking decision itself
- which canonical docs must be updated
- whether any materialization-provenance docs must be updated afterward
- whether implementation may proceed immediately after the answer
- what should be recorded in the active review
- whether this packet should move to `resolved/` or `superseded/`

## After The Answer Lands

Document the expected follow-on actions.

Typical actions:
- update one or more canonical docs
- update the active task brief
- update the active review
- move this packet out of `active/`
- create a narrower follow-up packet if only part of the issue was resolved

## Usage Notes

- one packet should ask one bounded question
- prefer narrowing over combining multiple questions
- do not use a question packet when the answer already exists in canonical docs
- do not use a question packet as a substitute for updating stale docs
- if the issue is only cleanup or status drift, fix the control docs directly instead of opening a packet
