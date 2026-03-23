- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Validate Backend Contract

## Purpose

This seam asks:

> how should canonical rows be classified as valid or invalid?

## Contract

Input:

- canonical rows or candidate rows

Output:

- valid / invalid classification
- diagnostics for invalid rows

## First Implementations

1. straightforward Python checks
2. tighter loop / vectorized-style pass

Later:

3. compiled validation loop

## What It Teaches

- branch-heavy validation
- diagnostics versus speed
- row-state collection
- error-buffer strategy
