- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Normalize Backend Contract

## Purpose

This seam asks:

> how should parsed raw rows be converted into canonical candidate rows?

## Contract

Input:

- raw parsed rows

Output:

- canonical rows or candidate rows

The normalizer does not:

- validate business rules
- write to the database

## First Implementations

1. direct Python conversion
2. batch conversion path

Later:

3. lower-level conversion routine

## What It Teaches

- type conversion cost
- date parsing
- branch-heavy loops
- batch-processing tradeoffs
