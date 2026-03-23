- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Index Backend Contract

## Purpose

This seam asks:

> how should exact-key lookup over already-fetched `PriceBar` rows be represented?

It is the best first low-level lab seam because it is narrow, measurable, and directly related to retrieval.

## Contract

Input:

```text
list[PriceBar]
```

Key:

```text
(ticker, timeframe, ts)
```

Output behavior:

- build a lookup structure from rows
- support exact-key lookup
- preserve correctness across all implementations

## First Implementations

1. linear scan
2. dict-based identity map
3. sorted list + binary search

Later:

4. custom hash table experiment

## What It Teaches

- lookup complexity
- memory overhead
- tuple-key cost
- hashing tradeoffs
- locality versus convenience

## Production Rule

One implementation remains the trusted production path.

Alternates are experiment modules until proven otherwise.

## Suggested Minimal API

```python
build(rows: list[PriceBar]) -> IndexBackend
get(key: tuple[str, str, str]) -> PriceBar | None
contains(key: tuple[str, str, str]) -> bool
```

Keep it tiny.
