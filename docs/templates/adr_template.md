- status: active
- canonical_for: adr_template
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-22
- owner: shared

# ADR Template

## Purpose

Use this template for durable architectural decisions that change or clarify the long-lived shape of `rudedude`.

An ADR is required when a decision affects one or more of the following:

- project center of gravity
- artifact semantics
- lineage rules
- typed-ID rules
- semantic-entry versus materialization-provenance boundaries
- stage boundaries between ingest, features, labels, datasets, training, prediction, and simulation
- storage strategy when it changes contract meaning or registry behavior
- phase-gating rules with durable architectural consequences

Do not use an ADR for routine progress notes, cleanup-only work, or temporary execution details that belong in task briefs or reviews.

## Naming Rule

Create new ADR files in `docs/70_decisions/` using this pattern:

`adr_XXXX_short_snake_case_title.md`

Example:

`adr_0002_dataset_primary_rows_and_fold_memberships.md`

## Status Values

Use one of these values in the ADR body:

- `draft`
- `accepted`
- `superseded`
- `archived`

`accepted` means the ADR is active and authoritative unless later superseded.

## Copyable Template

Copy the block below into a new ADR file and replace all placeholders.

```md
- status: <draft | accepted | superseded | archived>
- canonical_for: <decision_subject_or_none>
- supersedes: <path_or_none>
- superseded_by: <path_or_none>
- last_updated: YYYY-MM-DD
- owner: <codex | user | shared>

# ADR XXXX: <Short Title>

## Status

<draft | accepted | superseded | archived>

## Decision Type

<semantic-entry | materialization-provenance | mixed>

## Context

Describe the problem this ADR resolves.

Include:
- what was ambiguous, unstable, or conflicting
- which files or subsystems were affected
- what phase or slice exposed the problem
- why the decision matters now rather than later

## Decision

State the decision directly and unambiguously.

Prefer concrete rules over general intent.

## Decision Scope

State exactly what this ADR governs.

List:
- included surfaces
- excluded surfaces
- boundaries this ADR does not cross

## Decision Drivers

List the forces that made this decision necessary.

Typical drivers may include:
- leakage safety
- deterministic identity
- lineage completeness
- auditability
- storage portability
- bounded-memory execution
- separation of training, prediction, and simulation
- semantic-entry versus materialization-provenance separation

## Alternatives Considered

For each rejected alternative, include:
- short name
- why it was considered
- why it was rejected

## Consequences

### Positive Consequences

Describe what becomes clearer, safer, or more maintainable because of this decision.

### Negative Consequences

Describe tradeoffs, complexity, migration costs, or constraints introduced by the decision.

## Impacted Docs And Surfaces

List the docs, contracts, architecture files, code areas, or templates that must align with this ADR.

At minimum, identify:
- canonical docs that must change now
- downstream docs that must stay consistent
- any reviews or task briefs that should mention the decision

## Semantic-Entry Impact

If this ADR changes what an artifact, spec, config, ID, or boundary *means*, describe that here.

If none, state `none`.

## Materialization-Provenance Impact

If this ADR changes how executions, run records, manifests, materialization paths, or runtime audit metadata are stored or interpreted, describe that here.

If none, state `none`.

## Migration / Adoption Plan

Describe how the repo should move from the old state to the new state.

Include:
- which docs must be updated first
- whether code changes are required
- whether stale docs must be superseded or archived
- whether existing artifacts or manifests need translation rules

## Validation

Explain how to tell whether the ADR has been correctly adopted.

Include:
- contract or architecture checks
- review checks
- test targets if applicable
- signs of partial or incorrect adoption

## Follow-On Work

List the next bounded actions that should happen because this ADR was accepted.

These should usually point to:
- a phase doc
- a task brief
- a review doc
- a question packet if something remains unresolved

## Related Docs

Link the canonical docs most directly affected by this decision.
```

## Writing Rules

When filling out an ADR:

- write the decision in present tense once accepted
- describe the rule, not just the motivation
- separate semantic meaning from runtime/materialization details
- avoid vague phrases such as `for now`, `probably`, or `should be fine`
- name the exact docs and boundaries affected
- be explicit about what is *not* changed by the ADR

## Review Rule

If an ADR is accepted, the same slice should also update:

- any canonical docs made stale by the decision
- `docs/doc_index.md` if canonical reading order changed
- the active review if the decision affected the current slice

## Non-Goals

This template should not be used for:

- routine cleanup summaries
- phase progress notes
- one-off bug fixes with no durable architectural consequence
- temporary experiments that have not yet changed the canonical shape of the repo
