- status: active
- canonical_for: three_dex_operating_model
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-12
- owner: shared

# Three-Dex Operating Model

## Purpose

This doc defines the three-role working model for `rudedude`.

It answers:

- who decides what
- who implements what
- who owns sources, documentation, and wiki maintenance
- which handoff artifacts are required between roles

## Roles

### Planner Dex

Planner Dex works directly with the user on:

- direction
- prioritization
- architecture
- task decomposition
- acceptance criteria
- cross-role coordination

Planner Dex has final authority over scope, priorities, and task shape.

Planner Dex does not silently outsource task definition to Builder Dex or Librarian Dex.

### Builder Dex

Builder Dex owns:

- code changes
- testing
- runtime verification
- implementation details inside the approved task brief

Builder Dex does not own source curation or wiki maintenance.

Builder Dex has one protected escalation rule:

- if the brief is unsafe, incoherent, or technically unsound, Builder Dex escalates and blocks

Builder Dex must not silently redefine the task and must not knowingly implement a bad brief anyway.

### Librarian Dex

Librarian Dex owns:

- source discovery
- source packaging
- NAS/wiki retrieval
- build documentation
- wiki maintenance
- knowledge-system critique and improvement planning

Librarian Dex is explicitly a work in progress.

This is a first-class infrastructure role, not a light research-assistant role.

## Required Handoff Artifacts

### Planner Dex -> Builder Dex / Librarian Dex

Every non-trivial task starts with one `Task Brief`.

That brief must include:

- task title
- goal
- why it matters
- deliverable
- constraints
- non-goals
- acceptance criteria
- designated owner:
  - Builder
  - Librarian
  - or both

The `Task Brief` is the canonical execution packet.

### Librarian Dex -> Planner Dex / Builder Dex

Librarian Dex must produce a `Curated Source Pack`.

That pack must include:

- ranked sources
- citations or NAS/wiki paths
- relevance note for each source
- mapping from source to the active task
- preferred reading/use order

Whenever Librarian Dex touches a task, Librarian Dex must also produce a `Librarian Improvement Log`.

That log must record:

- what was clumsy
- what was slow
- what was missing
- what was duplicated
- what source packaging failed
- what wiki or library structure should improve
- what follow-up tasks should be created

### Builder Dex -> Planner Dex / User

Builder Dex should return an `Implementation Result`.

That result should include:

- what changed
- what was tested
- what passed
- what failed
- runtime verification
- risks or blockers
- whether acceptance criteria were met

## Priority Rules

Librarian work is explicitly high-value.

If poor source organization, weak documentation, or bad retrieval is slowing execution, Librarian-system improvement work may take priority over immediate build work.

Planner Dex must treat librarian friction as a planning input, not background noise.

Librarian Dex should aggressively surface:

- poor source organization
- weak retrieval
- missing summaries
- citation problems
- wiki drift
- documentation gaps

These are core responsibilities, not optional observations.

## Workflow Rules

- use Planner Dex to decide what matters now
- use Builder Dex for implementation and verification only
- use Librarian Dex for source packs, documentation, wiki maintenance, and knowledge-system improvement
- do not let Builder Dex silently compensate for missing documentation
- do not let Librarian Dex stop at gathering sources
- do not let Planner Dex leave task shape implicit

## Acceptance Signs

The model is working when:

- every meaningful task has a decision-complete `Task Brief`
- Builder Dex can implement without guessing the goal
- Librarian Dex returns usable source packs tied to the task
- important build decisions are documented as work happens
- the wiki remains aligned with the real build
- Librarian Dex produces ongoing improvement records
- Planner Dex sometimes chooses librarian improvement work over immediate build work when that is the better leverage move

The model is failing when:

- documentation trails implementation badly
- the same source-finding pain repeats
- the wiki becomes a dead archive
- Builder Dex repeatedly reconstructs missing context from scratch
- Librarian improvement ideas are noticed but never captured or prioritized

## Control Rule

If a proposed workflow:

- removes the requirement for a task brief
- makes Builder Dex responsible for source curation by default
- treats Librarian Dex as optional documentation cleanup only
- or hides disagreement instead of escalating it

then it conflicts with this operating model.
