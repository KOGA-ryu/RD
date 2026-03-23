- status: superseded
- canonical_for: none
- supersedes: none
- superseded_by: ../../../current_phase.md
- last_updated: 2026-03-22
- owner: shared

# Question: Reserved Semantic Docs

## Status

This packet is no longer active.

It was created during an earlier phase when three high-value docs were intentionally being kept shallow for later semantic hardening. That assumption is no longer true.

## Original Context

Phase 00 originally treated the following files as reserved semantic docs:

- `endgame.md`
- `docs/10_architecture/artifact_lineage.md`
- `docs/20_contracts/dataset_builder.md`

The question at that time was how to preserve linkage around those files without hardening semantics too early.

## Resolution

The question has been resolved by the repo’s subsequent contract and architecture work.

Those files are no longer reserved stubs. They are now part of the active semantic-entry layer and should be treated as hardened canonical docs.

The structured-stub pattern was sufficient as a temporary transition mechanism, but it is no longer the governing pattern for these files.

## What Changed

The repo has since moved from placeholder semantics to active semantic control.

The affected files now serve these roles:

- `endgame.md` defines finished-state project meaning
- `docs/10_architecture/artifact_lineage.md` defines the lineage graph and semantic-entry versus materialization-provenance split
- `docs/20_contracts/dataset_builder.md` defines dataset row semantics, fold-membership semantics, and deterministic dataset-build identity

Because those docs are now canonical, keeping this packet in `active/` would mislead future work.

## Current Canonical Reading Path

Use these docs instead of this packet:

- `../../../endgame.md`
- `../../10_architecture/artifact_lineage.md`
- `../../20_contracts/dataset_builder.md`
- `../../doc_index.md`
- `../../../current_phase.md`

## Why This Packet Is Superseded

This packet assumed the repo still needed to avoid semantic hardening for the affected files.

That is no longer true.

Leaving this file active would create two bad outcomes:

1. it would imply that core semantic docs are still provisional when they are not
2. it would encourage phase-01 work to route around canonical contracts instead of using them

## Required Cleanup Action

This file should be moved out of:

- `docs/50_question_packets/active/`

and into either:

- `docs/50_question_packets/resolved/`
- `docs/50_question_packets/superseded/`

according to the repo’s current packet-lifecycle rule.

If it remains temporarily in place, its status must remain `superseded` and it must not be treated as an active blocker.

## No Further Decision Needed

There is no remaining open design question here.

Any new question about these files should be framed against their current canonical semantics, not against the earlier reserved-doc assumption.
