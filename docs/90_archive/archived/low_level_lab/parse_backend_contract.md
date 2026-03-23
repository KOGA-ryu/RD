- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Parse Backend Contract

## Purpose

This seam asks:

> how should raw CSV input be turned into parsed row data before normalization?

## Contract

Input:

- file path or raw bytes

Output:

- parsed raw row dicts or row objects

The parser does not:

- normalize types
- validate business rules
- touch the database

## First Implementations

1. standard-library `csv`
2. manual string-split parser

Later:

3. lower-level parser experiment

## What It Teaches

- tokenization
- delimiter handling
- buffer scanning
- row allocation patterns

## Notes

This is one of the strongest low-level seams, but it should come after indexing because indexing is easier to isolate first.
