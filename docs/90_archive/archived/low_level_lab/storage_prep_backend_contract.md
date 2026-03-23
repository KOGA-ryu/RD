- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Storage Prep Backend Contract

## Purpose

This seam asks:

> how should canonical rows be shaped into DB-ready parameters?

## Contract

Input:

- canonical rows

Output:

- DB-ready parameter tuples or batch structures

The storage-prep seam does not:

- execute SQL
- own duplicate policy

## First Implementations

1. row-by-row tuple building
2. prebuilt batch list preparation

Later:

3. packed or serialized representations

## What It Teaches

- data shaping cost
- batch allocation behavior
- serialization overhead

## Priority

This is a useful seam, but it should follow the first four lab seams unless profiling makes it more important sooner.
