from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from datetime import date
from typing import Any

from app.market_data.classification_registry import list_classification_registry_provenance_issues
from app.market_data.ids import sha256_json
from app.market_data.truth_constants import CLASSIFICATION_TRUTH_STATUS
from app.market_data.universe_reporting import iso_ts_to_date
from app.rule_strategy_registry import strategy_variant_uses_regime_gate

ADJUSTED_VERIFICATION_STATUS_VERIFIED = "verified"
ADJUSTED_VERIFICATION_STATUS_BLOCKED = "blocked"
PROMOTION_READINESS_READY = "ready"
PROMOTION_READINESS_BLOCKED = "blocked"
BENCHMARK_ACTIONABILITY_READY = "ready"
BENCHMARK_ACTIONABILITY_BLOCKED = "blocked"
PROMOTION_STATUS_COMPLETED = "completed_promotion_mode"
PROMOTION_STATUS_BLOCKED_SEMANTIC_DOWNGRADE = "blocked_semantic_downgrade"
PROMOTION_STATUS_BLOCKED_PARENT_READINESS = "blocked_parent_readiness"
PROMOTION_PROVENANCE_REQUIRED = "explicit"

TRAIN_MONTH_COUNT = 36
TEST_MONTH_COUNT = 12
STEP_MONTH_COUNT = 1


def build_rule_strategy_fold_manifest(
    *,
    parent_rows: list[dict[str, object]],
    evaluation_rows: list[dict[str, object]],
    strategy_variant: str,
    benchmark_symbol: str,
    decision_clock: str = "market_calendar_month_end_close",
    action_timing_policy: str = "next_bar_open",
) -> dict[str, Any]:
    row_by_ticker_and_date: dict[str, dict[date, dict[str, object]]] = defaultdict(dict)
    decision_ts_by_date: dict[date, str] = {}
    trading_ts_values: list[str] = []
    for row in parent_rows:
        ticker = str(row["ticker"])
        trade_date = iso_ts_to_date(str(row["ts"]))
        row_by_ticker_and_date[ticker][trade_date] = row
        decision_ts_by_date.setdefault(trade_date, str(row["ts"]))
        trading_ts_values.append(str(row["ts"]))
    trading_ts_values = sorted(set(trading_ts_values))

    eligible_by_date: dict[date, set[str]] = defaultdict(set)
    evaluation_dates: set[date] = set()
    for row in evaluation_rows:
        trading_date = iso_ts_to_date(str(row["trading_date"]))
        evaluation_dates.add(trading_date)
        if bool(row["eligible"]):
            eligible_by_date[trading_date].add(str(row["ticker"]))

    month_end_dates = list_month_end_dates(sorted(evaluation_dates))
    benchmark_by_date = row_by_ticker_and_date.get(str(benchmark_symbol), {})
    folds: list[dict[str, Any]] = []
    while month_end_dates:
        trailing_decision_ts = decision_ts_by_date.get(month_end_dates[-1])
        if trailing_decision_ts is None or _find_next_ts(trading_ts_values, trailing_decision_ts) is not None:
            break
        month_end_dates.pop()

    candidate_fold_indices = list(
        range(
            12,
            max(12, len(month_end_dates) - TRAIN_MONTH_COUNT - TEST_MONTH_COUNT + 1),
            STEP_MONTH_COUNT,
        )
    )
    for fold_start_index in candidate_fold_indices:
        train_start_index = fold_start_index
        train_end_index = train_start_index + TRAIN_MONTH_COUNT
        test_end_index = train_end_index + TEST_MONTH_COUNT
        if test_end_index > len(month_end_dates):
            continue
        fold_id = f"fold_{fold_start_index:03d}"
        fold_blockers: set[str] = set()
        for decision_index in range(train_end_index, test_end_index):
            decision_date = month_end_dates[decision_index]
            decision_ts = decision_ts_by_date.get(decision_date)
            if decision_ts is None:
                fold_blockers.add("missing_decision_ts")
                continue
            if decision_index < 12:
                fold_blockers.add("momentum_lookback_unavailable")
            if strategy_variant_uses_regime_gate(strategy_variant):
                if decision_index < 9:
                    fold_blockers.add("benchmark_regime_warmup_unavailable")
                else:
                    regime_window_dates = month_end_dates[decision_index - 9 : decision_index + 1]
                    if any(benchmark_by_date.get(window_date) is None for window_date in regime_window_dates):
                        fold_blockers.add("benchmark_missing_decision_bar")
            eligible_tickers = sorted(eligible_by_date.get(decision_date, set()))
            if not eligible_tickers:
                fold_blockers.add("no_scorable_eligible_symbols")
            else:
                lookback_start_date = month_end_dates[decision_index - 12]
                lookback_end_date = month_end_dates[decision_index - 1]
                has_scorable_symbol = False
                for ticker in eligible_tickers:
                    ticker_rows = row_by_ticker_and_date.get(ticker, {})
                    start_row = ticker_rows.get(lookback_start_date)
                    end_row = ticker_rows.get(lookback_end_date)
                    if start_row is None or end_row is None:
                        continue
                    if float(start_row["close"]) <= 0:
                        continue
                    has_scorable_symbol = True
                    break
                if not has_scorable_symbol:
                    fold_blockers.add("no_scorable_eligible_symbols")
            if benchmark_by_date.get(decision_date) is None:
                fold_blockers.add("benchmark_missing_decision_bar")
            action_ts = _find_next_ts(trading_ts_values, decision_ts)
            if action_ts is None:
                fold_blockers.add("benchmark_missing_next_action_bar")
            else:
                action_date = iso_ts_to_date(action_ts)
                benchmark_action_row = benchmark_by_date.get(action_date)
                if benchmark_action_row is None or str(benchmark_action_row["ts"]) != action_ts:
                    fold_blockers.add("benchmark_missing_next_action_bar")
        folds.append(
            {
                "fold_id": fold_id,
                "train_start_decision_ts": decision_ts_by_date[month_end_dates[train_start_index]],
                "train_end_decision_ts_exclusive": decision_ts_by_date[month_end_dates[train_end_index]],
                "test_start_decision_ts": decision_ts_by_date[month_end_dates[train_end_index]],
                "test_end_decision_ts_exclusive": (
                    f"{decision_ts_by_date[month_end_dates[test_end_index - 1]]}~"
                    if test_end_index == len(month_end_dates)
                    else decision_ts_by_date[month_end_dates[test_end_index]]
                ),
                "fold_status": "realized" if not fold_blockers else "blocked",
                "fold_blockers": sorted(fold_blockers),
            }
        )

    summary = summarize_rule_strategy_fold_manifest(folds)
    manifest = {
        "decision_clock": decision_clock,
        "action_timing_policy": action_timing_policy,
        "benchmark_symbol": benchmark_symbol,
        "rule_strategy_variant": strategy_variant,
        "train_month_count": TRAIN_MONTH_COUNT,
        "test_month_count": TEST_MONTH_COUNT,
        "step_month_count": STEP_MONTH_COUNT,
        "candidate_fold_count": summary["candidate_fold_count"],
        "realized_fold_count": summary["realized_fold_count"],
        "first_realized_fold_id": summary["first_realized_fold_id"],
        "benchmark_actionability_status": (
            summary["benchmark_actionability_status"]
        ),
        "benchmark_actionability_reason": (
            summary["benchmark_actionability_reason"]
        ),
        "promotion_blockers": summary["promotion_blockers"],
        "promotion_readiness_status": (
            summary["promotion_readiness_status"]
        ),
        "folds": folds,
    }
    manifest["walk_forward_fold_policy_hash"] = build_rule_strategy_fold_policy_hash(
        strategy_variant=strategy_variant,
        benchmark_symbol=benchmark_symbol,
        decision_clock=decision_clock,
        action_timing_policy=action_timing_policy,
    )
    manifest["walk_forward_fold_manifest_content_hash"] = build_rule_strategy_fold_manifest_content_hash(manifest)
    return manifest


def summarize_rule_strategy_fold_manifest(
    folds: list[dict[str, Any]],
) -> dict[str, Any]:
    benchmark_blockers = sorted(
        {
            str(blocker)
            for fold in folds
            for blocker in fold.get("fold_blockers", [])
            if blocker in {"benchmark_missing_decision_bar", "benchmark_missing_next_action_bar"}
        }
    )
    all_fold_blockers = sorted(
        {
            str(blocker)
            for fold in folds
            for blocker in fold.get("fold_blockers", [])
        }
    )
    candidate_fold_count = len(folds)
    realized_fold_count = sum(1 for fold in folds if fold.get("fold_status") == "realized")
    first_realized_fold_id = next((str(fold["fold_id"]) for fold in folds if fold.get("fold_status") == "realized"), None)
    promotion_blockers = [] if candidate_fold_count > 0 and realized_fold_count == candidate_fold_count and not all_fold_blockers else (
        all_fold_blockers or ["no_candidate_folds"]
    )
    return {
        "candidate_fold_count": candidate_fold_count,
        "realized_fold_count": realized_fold_count,
        "first_realized_fold_id": first_realized_fold_id,
        "benchmark_actionability_status": (
            BENCHMARK_ACTIONABILITY_READY if not benchmark_blockers else BENCHMARK_ACTIONABILITY_BLOCKED
        ),
        "benchmark_actionability_reason": None if not benchmark_blockers else benchmark_blockers[0],
        "promotion_blockers": promotion_blockers,
        "promotion_readiness_status": (
            PROMOTION_READINESS_READY if not promotion_blockers else PROMOTION_READINESS_BLOCKED
        ),
    }


def build_rule_strategy_fold_policy_hash(
    *,
    strategy_variant: str,
    benchmark_symbol: str,
    decision_clock: str,
    action_timing_policy: str,
) -> str:
    return sha256_json(
        {
            "strategy_variant": strategy_variant,
            "benchmark_symbol": benchmark_symbol,
            "decision_clock": decision_clock,
            "action_timing_policy": action_timing_policy,
            "train_month_count": TRAIN_MONTH_COUNT,
            "test_month_count": TEST_MONTH_COUNT,
            "step_month_count": STEP_MONTH_COUNT,
        }
    )


def build_rule_strategy_fold_manifest_content_hash(payload: dict[str, Any]) -> str:
    return sha256_json(
        {
            "decision_clock": payload["decision_clock"],
            "action_timing_policy": payload["action_timing_policy"],
            "benchmark_symbol": payload["benchmark_symbol"],
            "rule_strategy_variant": payload["rule_strategy_variant"],
            "train_month_count": payload["train_month_count"],
            "test_month_count": payload["test_month_count"],
            "step_month_count": payload["step_month_count"],
            "candidate_fold_count": payload["candidate_fold_count"],
            "realized_fold_count": payload["realized_fold_count"],
            "first_realized_fold_id": payload["first_realized_fold_id"],
            "benchmark_actionability_status": payload["benchmark_actionability_status"],
            "benchmark_actionability_reason": payload["benchmark_actionability_reason"],
            "promotion_blockers": payload["promotion_blockers"],
            "promotion_readiness_status": payload["promotion_readiness_status"],
            "folds": payload["folds"],
        }
    )


def build_rule_strategy_promotion_state(
    *,
    parent_adjusted_verification_status: str | None,
    parent_adjusted_verification_reason: str | None,
    classification_truth_status: str | None,
    classification_registry_version: str | None,
    classification_registry_mode: str | None,
    classification_registry_hash: str | None,
    fold_manifest: dict[str, Any],
) -> dict[str, Any]:
    blockers = list(fold_manifest.get("promotion_blockers", []))
    if parent_adjusted_verification_status != ADJUSTED_VERIFICATION_STATUS_VERIFIED:
        blockers.append(parent_adjusted_verification_reason or "adjusted_verification_blocked")
    blockers.extend(
        list_classification_registry_provenance_issues(
            {
                "classification_truth_status": classification_truth_status,
                "classification_registry_version": classification_registry_version,
                "classification_registry_mode": classification_registry_mode,
                "classification_registry_hash": classification_registry_hash,
            }
        )
    )
    blockers = sorted(set(str(blocker) for blocker in blockers))
    return {
        "promotion_readiness_status": (
            PROMOTION_READINESS_READY if not blockers else PROMOTION_READINESS_BLOCKED
        ),
        "promotion_blockers": blockers,
        "benchmark_actionability_status": fold_manifest.get("benchmark_actionability_status"),
        "benchmark_actionability_reason": fold_manifest.get("benchmark_actionability_reason"),
    }


def list_month_end_dates(trading_dates: list[date]) -> list[date]:
    if not trading_dates:
        return []
    month_end_dates: list[date] = []
    current_month = (trading_dates[0].year, trading_dates[0].month)
    current_last = trading_dates[0]
    for trade_date in trading_dates[1:]:
        month_key = (trade_date.year, trade_date.month)
        if month_key != current_month:
            month_end_dates.append(current_last)
            current_month = month_key
        current_last = trade_date
    month_end_dates.append(current_last)
    return month_end_dates


def resolve_promotion_status(
    *,
    temporal_evaluation_mode: str | None,
    provenance_resolution: str,
    promotion_readiness_status: str | None,
) -> str | None:
    if temporal_evaluation_mode != "rolling_walk_forward_36m_train_12m_test_1m":
        return None
    if provenance_resolution != PROMOTION_PROVENANCE_REQUIRED:
        return PROMOTION_STATUS_BLOCKED_SEMANTIC_DOWNGRADE
    if promotion_readiness_status == PROMOTION_READINESS_BLOCKED:
        return PROMOTION_STATUS_BLOCKED_PARENT_READINESS
    return PROMOTION_STATUS_COMPLETED


def _find_next_ts(trading_ts_values: list[str], decision_ts: str) -> str | None:
    index = bisect_right(trading_ts_values, decision_ts)
    if index >= len(trading_ts_values):
        return None
    return trading_ts_values[index]


__all__ = [
    "ADJUSTED_VERIFICATION_STATUS_BLOCKED",
    "ADJUSTED_VERIFICATION_STATUS_VERIFIED",
    "BENCHMARK_ACTIONABILITY_BLOCKED",
    "BENCHMARK_ACTIONABILITY_READY",
    "CLASSIFICATION_TRUTH_STATUS",
    "PROMOTION_PROVENANCE_REQUIRED",
    "PROMOTION_READINESS_BLOCKED",
    "PROMOTION_READINESS_READY",
    "PROMOTION_STATUS_BLOCKED_PARENT_READINESS",
    "PROMOTION_STATUS_BLOCKED_SEMANTIC_DOWNGRADE",
    "PROMOTION_STATUS_COMPLETED",
    "build_rule_strategy_promotion_state",
    "build_rule_strategy_fold_manifest",
    "build_rule_strategy_fold_manifest_content_hash",
    "build_rule_strategy_fold_policy_hash",
    "list_month_end_dates",
    "resolve_promotion_status",
    "summarize_rule_strategy_fold_manifest",
]
