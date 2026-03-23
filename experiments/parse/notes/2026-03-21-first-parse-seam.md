- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: codex

# First Parse Seam Note

## Goal

Add the first parse seam experiment beside the trusted production parser, without replacing it.

## Choice

Implemented:

- `csv.DictReader` experiment path as the trusted baseline shape
- manual `splitlines()` plus `split(",")` parser for the narrow fixture format

## Why This Shape

- keeps the contract tiny: bytes or file path in, row dicts out
- makes row allocation and delimiter handling explicit
- exposes the first hard boundary quickly: the manual parser is only correct for simple CSV without quoted commas

## What It Teaches

- decoding and buffer-to-line flow are easy to isolate
- manual tokenization is simple for narrow data and easy to benchmark
- general CSV correctness is more complicated than a fast happy-path loop suggests

## Rule Preserved

Python remains the trusted production path.

The manual parser is a lab variant for controlled inputs, not a production replacement.
