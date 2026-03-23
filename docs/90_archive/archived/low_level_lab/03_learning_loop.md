- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Learning Loop

This file defines how to use this repo as a learning lab without letting the repo become random.

## The Rule

Every experiment should have four parts:

1. trusted path
2. experiment path
3. benchmark path
4. lesson note

If one of those is missing, the experiment is probably drifting.

## Trusted Path

The trusted path is the implementation the repo currently relies on.

It should:

- stay correct
- stay test-backed
- remain the default path unless an experiment proves otherwise

Do not casually break the trusted path just because the experiment is interesting.

## Experiment Path

The experiment path is where messy learning is allowed.

It may be:

- ugly
- overcomplicated
- slower than expected
- wrong on the first try

That is acceptable.

What matters is that the mess is isolated.

## Benchmark Path

Every serious experiment should have a way to compare:

- baseline implementation
- alternate implementation
- correctness
- speed
- complexity tradeoffs

Without a benchmark path, it is too easy to confuse "interesting code" with "useful result."

## Lesson Note

Every experiment should end with one short note:

- what was tried
- what happened
- what was learned
- whether it should be kept, revised, or discarded

The lesson note matters more than the experiment code surviving.

## Practical Working Rule

When learning:

- make the mess in the experiment path
- keep the trusted path alive
- compare against the baseline
- write down the lesson

That is how this repo stays useful while still being a lab.
