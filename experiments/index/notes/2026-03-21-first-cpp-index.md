- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: codex

# First C++ Index Note

## Goal

Show what a lower-level exact-key index looks like beside the Python path, without replacing the Python path.

## Choice

Implemented:

- `std::vector<PriceBar>` for contiguous row storage
- `PriceBarKey` as an explicit key struct
- `std::unordered_map<PriceBarKey, std::size_t, PriceBarKeyHash>` as the index

## Why This Shape

- rows stay contiguous
- the hash map stores offsets, not duplicate row objects
- `get(...)` can return a pointer-like nullable result with `const PriceBar*`

## What It Teaches

- struct layout
- ownership of row storage
- explicit key hashing
- pointer-style lookup result
- why exact-key workloads map naturally to hash structures

## Rule Preserved

Python remains the trusted path.

C++ is an experiment path beside it, not a replacement.
