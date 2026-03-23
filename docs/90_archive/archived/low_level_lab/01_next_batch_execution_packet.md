- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Next Batch Execution Packet

This file narrows the first low-level lab build so the work stays focused and measurable.

## Recommended First Slice

Build the first experiment seam around indexing.

Target question:

> given a `list[PriceBar]`, what exact-key lookup structure is best for this workload?

## Why Indexing First

Indexing is the cleanest first lab seam because it directly exposes:

- list scan
- tuple keys
- dict/hash-map lookup
- sorted-list plus binary search
- later custom hash table ideas

It also aligns directly with the current retrieval scope.

## Exact First Vertical Slice

The first indexing experiment should compare:

1. linear scan
2. dict-based identity map
3. sorted list plus binary search

All over the same canonical key:

```text
(ticker, timeframe, ts)
```

## First-Pass Outcome

The first slice should produce:

- one tiny index backend contract
- one trusted baseline path
- one or more alternate implementations
- correctness tests
- one benchmark harness
- notes on:
  - speed
  - complexity
  - memory tradeoffs

## Hard Rules

- no broad cache system
- no global mutable index layer
- no replacing SQLite retrieval
- no changing the retrieval contract yet

This is a lab seam, not a storage redesign.

## Success Criteria

The first slice is successful if:

- all index backends return the same lookup result
- the benchmark harness compares them on the same rows
- the code clearly teaches why one strategy wins for exact-key retrieval

## Deferrals

Do not add in the first lab slice:

- custom C/C++ code
- sharding
- process-wide caches
- multiple-key indexes
- tree implementations beyond simple experiments
