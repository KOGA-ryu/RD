- status: archived
- canonical_for: none
- supersedes: none
- superseded_by: none
- last_updated: 2026-03-21
- owner: shared

# Lock Order

These questions should be answered before coding the first lab seam.

## Lock First

1. Which seam is first?
   - index backend

2. What exact contract is locked?

3. What is the canonical key shape?
   - `(ticker, timeframe, ts)`

4. What is the trusted production path during the experiment?

5. What counts as correctness proof?

## Lock Second

6. Which alternate implementations are in scope for slice 1?

7. What benchmark input sizes should be compared?

8. What output metrics should be collected?
   - lookup time
   - build time
   - complexity notes

## Lock Last

9. What is explicitly out of scope for the slice?

10. Where should the experiment code live relative to production code?
