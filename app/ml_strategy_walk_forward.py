from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any

from app.market_data.ids import sha256_json
from app.market_data.universe_reporting import iso_ts_to_date
from app.ml_strategy_promotion import (
    BENCHMARK_ACTIONABILITY_BLOCKED,
    BENCHMARK_ACTIONABILITY_READY,
    build_ml_strategy_benchmark_preflight,
)
from app.rule_strategy_promotion import list_month_end_dates


TRAIN_MONTH_COUNT = 36
TEST_MONTH_COUNT = 12
STEP_MONTH_COUNT = 1


def build_ml_walk_forward_fold_manifest(
    *,
    parent_rows: list[dict[str, object]],
    ml_strategy_variant: str,
    benchmark_symbol: str,
    decision_clock: str,
    action_timing_policy: str,
    valuation_convention: str,
) -> dict[str, Any]:
    if not parent_rows:
        raise ValueError("ml walk-forward fold manifest requires parent rows")
    trading_dates = sorted({iso_ts_to_date(str(row["ts"])) for row in parent_rows})
    month_end_dates = list_month_end_dates(trading_dates)
    if not month_end_dates:
        raise ValueError("ml walk-forward fold manifest requires month-end trading dates")

    first_ts_by_month: dict[tuple[int, int], str] = {}
    month_end_ts_by_month: dict[tuple[int, int], str] = {}
    decision_ts_by_date: dict[date, str] = {}
    for row in sorted(parent_rows, key=lambda payload: (str(payload["ts"]), str(payload["ticker"]))):
        trade_date = iso_ts_to_date(str(row["ts"]))
        month_key = (trade_date.year, trade_date.month)
        first_ts_by_month.setdefault(month_key, str(row["ts"]))
        decision_ts_by_date.setdefault(trade_date, str(row["ts"]))
    month_sequence = [(trade_date.year, trade_date.month) for trade_date in month_end_dates]
    for trade_date in month_end_dates:
        month_end_ts_by_month[(trade_date.year, trade_date.month)] = decision_ts_by_date[trade_date]

    folds: list[dict[str, Any]] = []
    benchmark_blockers: set[str] = set()
    max_start_index = len(month_sequence) - TRAIN_MONTH_COUNT - TEST_MONTH_COUNT + 1
    for fold_start_index in range(0, max(0, max_start_index), STEP_MONTH_COUNT):
        train_month_keys = month_sequence[fold_start_index : fold_start_index + TRAIN_MONTH_COUNT]
        test_month_keys = month_sequence[
            fold_start_index + TRAIN_MONTH_COUNT : fold_start_index + TRAIN_MONTH_COUNT + TEST_MONTH_COUNT
        ]
        if len(test_month_keys) < TEST_MONTH_COUNT:
            continue
        fold_id = f"fold_{fold_start_index:03d}"
        train_start_month_key = train_month_keys[0]
        test_start_month_key = test_month_keys[0]
        test_end_month_index = fold_start_index + TRAIN_MONTH_COUNT + TEST_MONTH_COUNT
        next_month_key = (
            month_sequence[test_end_month_index]
            if test_end_month_index < len(month_sequence)
            else None
        )

        test_decision_ts_values = [month_end_ts_by_month[month_key] for month_key in test_month_keys]
        benchmark_preflight = build_ml_strategy_benchmark_preflight(
            parent_rows=parent_rows,
            decision_ts_values=test_decision_ts_values,
            benchmark_symbol=benchmark_symbol,
            expected_decision_clock=decision_clock,
            expected_action_timing_policy=action_timing_policy,
            expected_valuation_convention=valuation_convention,
            observed_decision_clock=decision_clock,
            observed_action_timing_policy=action_timing_policy,
            observed_valuation_convention=valuation_convention,
        )
        fold_blockers = list(benchmark_preflight.get("benchmark_actionability_reasons", []))
        benchmark_blockers.update(fold_blockers)
        folds.append(
            {
                "fold_id": fold_id,
                "train_start_ts": first_ts_by_month[train_start_month_key],
                "train_end_ts_exclusive": first_ts_by_month[test_start_month_key],
                "test_start_ts": first_ts_by_month[test_start_month_key],
                "test_end_ts_exclusive": (
                    first_ts_by_month[next_month_key]
                    if next_month_key is not None
                    else f"{month_end_ts_by_month[test_month_keys[-1]]}~"
                ),
                "train_start_decision_ts": month_end_ts_by_month[train_start_month_key],
                "train_end_decision_ts_exclusive": month_end_ts_by_month[test_start_month_key],
                "test_start_decision_ts": month_end_ts_by_month[test_start_month_key],
                "test_end_decision_ts_exclusive": (
                    month_end_ts_by_month[next_month_key]
                    if next_month_key is not None
                    else f"{month_end_ts_by_month[test_month_keys[-1]]}~"
                ),
                "fold_status": "realized" if not fold_blockers else "blocked",
                "fold_blockers": sorted(set(fold_blockers)),
            }
        )

    realized_folds = [fold for fold in folds if fold["fold_status"] == "realized"]
    manifest = {
        "ml_strategy_variant": ml_strategy_variant,
        "decision_clock": decision_clock,
        "action_timing_policy": action_timing_policy,
        "valuation_convention": valuation_convention,
        "benchmark_symbol": benchmark_symbol,
        "train_month_count": TRAIN_MONTH_COUNT,
        "test_month_count": TEST_MONTH_COUNT,
        "step_month_count": STEP_MONTH_COUNT,
        "candidate_fold_count": len(folds),
        "realized_fold_count": len(realized_folds),
        "first_realized_fold_id": None if not realized_folds else realized_folds[0]["fold_id"],
        "benchmark_actionability_status": (
            BENCHMARK_ACTIONABILITY_READY
            if not benchmark_blockers
            else BENCHMARK_ACTIONABILITY_BLOCKED
        ),
        "benchmark_actionability_reason": None if not benchmark_blockers else sorted(benchmark_blockers)[0],
        "folds": folds,
    }
    manifest["walk_forward_fold_policy_hash"] = build_ml_walk_forward_fold_policy_hash(
        ml_strategy_variant=ml_strategy_variant,
        benchmark_symbol=benchmark_symbol,
        decision_clock=decision_clock,
        action_timing_policy=action_timing_policy,
        valuation_convention=valuation_convention,
    )
    manifest["walk_forward_fold_manifest_content_hash"] = build_ml_walk_forward_fold_manifest_content_hash(manifest)
    return manifest


def build_ml_walk_forward_fold_policy_hash(
    *,
    ml_strategy_variant: str,
    benchmark_symbol: str,
    decision_clock: str,
    action_timing_policy: str,
    valuation_convention: str,
) -> str:
    return sha256_json(
        {
            "ml_strategy_variant": ml_strategy_variant,
            "benchmark_symbol": benchmark_symbol,
            "decision_clock": decision_clock,
            "action_timing_policy": action_timing_policy,
            "valuation_convention": valuation_convention,
            "train_month_count": TRAIN_MONTH_COUNT,
            "test_month_count": TEST_MONTH_COUNT,
            "step_month_count": STEP_MONTH_COUNT,
        }
    )


def build_ml_walk_forward_fold_manifest_content_hash(payload: dict[str, Any]) -> str:
    return sha256_json(
        {
            "ml_strategy_variant": payload["ml_strategy_variant"],
            "decision_clock": payload["decision_clock"],
            "action_timing_policy": payload["action_timing_policy"],
            "valuation_convention": payload["valuation_convention"],
            "benchmark_symbol": payload["benchmark_symbol"],
            "train_month_count": payload["train_month_count"],
            "test_month_count": payload["test_month_count"],
            "step_month_count": payload["step_month_count"],
            "candidate_fold_count": payload["candidate_fold_count"],
            "realized_fold_count": payload["realized_fold_count"],
            "first_realized_fold_id": payload["first_realized_fold_id"],
            "benchmark_actionability_status": payload["benchmark_actionability_status"],
            "benchmark_actionability_reason": payload["benchmark_actionability_reason"],
            "folds": payload["folds"],
        }
    )


__all__ = [
    "STEP_MONTH_COUNT",
    "TEST_MONTH_COUNT",
    "TRAIN_MONTH_COUNT",
    "build_ml_walk_forward_fold_manifest",
    "build_ml_walk_forward_fold_manifest_content_hash",
    "build_ml_walk_forward_fold_policy_hash",
]
