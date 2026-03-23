- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Low-Level Lab

This folder exists to lock the next learning-focused build path for this ML-first market data platform.

The goal is not to rewrite the whole repo in lower-level code.

The goal is to answer:

> which parts of the artifact pipeline are sensible candidates for lower-level implementation, and what do those experiments teach?

## Read Order

Read these in order:

1. `00_overview.md`
2. `01_next_batch_execution_packet.md`
3. `02_lock_order.md`
4. the seam-specific docs

## Core Rule

Lower-level experiments must be organized around data movement and data shape:

- bytes -> raw fields
- raw fields -> candidate rows
- candidate rows -> canonical rows
- canonical rows -> indexed views
- canonical rows -> DB-ready params

Do not organize the lab around fake service abstractions.

## Current Recommendation

Start with:

1. index backend experiment
2. parse backend experiment
3. normalize backend experiment
4. validate backend experiment

Storage-prep experiments can follow after those seams are understood.

## Production Rule

Keep one trusted production path.

Alternative implementations belong in experiment modules and benchmark harnesses until they prove themselves.
