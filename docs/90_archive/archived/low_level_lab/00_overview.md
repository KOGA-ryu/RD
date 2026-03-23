- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Low-Level Lab Overview

## Purpose

This repo is now narrow enough at its hot paths to be used as a learning surface for lower-level programming.

The point of this lab is not "port Python to C++."

The point is to identify narrow, stable, data-heavy seams where lower-level code might:

- teach something useful
- improve performance
- reveal data-structure tradeoffs

## Real Candidate Seams

The current core suggests five sensible experiment seams:

1. parse backend
2. normalize backend
3. validate backend
4. index backend
5. storage prep backend

## Best Learning Order

Recommended order:

1. index backend
2. parse backend
3. normalize backend
4. validate backend
5. storage prep backend

Why:

- indexing is easiest to isolate
- parsing has the strongest low-level programming value
- normalization and validation become clearer once row flow is stable
- storage prep is useful, but usually less educational at the start

## Stable Rule

This lab should answer:

- where lower-level code is sensible
- where Python is already good enough
- how to isolate low-level components behind stable contracts

It should not drift into:

- broad architecture toys
- fake service layers
- rewriting orchestration just because it is possible
