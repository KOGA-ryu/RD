- status: active
- canonical_for: current_control_state
- supersedes: none
- superseded_by: none
- last_updated: 2026-04-15
- owner: shared

# Current Control State

## Active Now

- active implementation/control slice:
  - `execution v1 cli-first paper-first code slice 3`
  - current work implements the execution journal, deterministic execution identities, nested `execute` CLI, `fake_paper`, Alpaca paper, and IBKR paper adapters, plus broker snapshots, instrument mapping cache, broker-native order identity, append-only fill/event projection, and the copied-DB `execute smoke-local` harness
- active reviews:
  - [../60_reviews/active/review_execution_v1_cli_first_paper_first.md](../60_reviews/active/review_execution_v1_cli_first_paper_first.md)
  - [../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md](../60_reviews/active/review_backtesting_ml_strategy_promotion_hardening.md)

## Major Lanes In Flight

- market-data truth
- rule-strategy lane
- ML-strategy lane
- promotion/hardening lane
- execution lane

## Blocked Now

- `data/db/stock_data.sqlite3` smoke completion is blocked by insufficient month-end anchors in feasible parents; this is a data-readiness blocker, not an execution-engine failure
- live broker integration
- fractional/notional sizing, fees, and streaming execution updates

## Must Not Widen

- no live trading claims
- no strategy reinterpretation
- no new rule or ML variants
- no target redesign or model-family expansion
- no historical control-model rewrites
