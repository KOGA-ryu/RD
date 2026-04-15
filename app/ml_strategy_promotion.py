from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from datetime import date
from typing import Any, Iterable, Mapping

from app.market_data.truth_constants import (
    classification_truth_is_operational_ticker_keyed_not_historical,
)
from app.market_data.universe_reporting import iso_ts_to_date
from app.ml_strategy_registry import (
    PROVENANCE_RESOLUTION_EXPLICIT,
    MLStrategyProfile,
    payload_matches_ml_strategy_profile,
)


PROMOTION_READINESS_NOT_READY = "not_promotion_ready"
PROMOTION_READINESS_BLOCKED = "blocked"
PROMOTION_READINESS_READY = "ready"
BENCHMARK_ACTIONABILITY_READY = "ready"
BENCHMARK_ACTIONABILITY_BLOCKED = "blocked"

BLOCKER_FAMILY_ORDER = (
    "research_validity_blocked",
    "evaluation_truth_blocked",
    "market_data_truth_blocked",
    "benchmark_actionability_blocked",
    "provenance_blocked",
)
BENCHMARK_REASON_ORDER = (
    "benchmark_anchor_mismatch",
    "benchmark_valuation_convention_mismatch",
    "benchmark_parent_truth_mismatch",
    "benchmark_missing_decision_bar",
    "benchmark_missing_next_action_bar",
    "benchmark_missing_entry_open",
    "benchmark_missing_exit_open",
)


def build_ml_strategy_benchmark_preflight(
    *,
    parent_rows: list[dict[str, object]],
    decision_ts_values: Iterable[str],
    benchmark_symbol: str,
    expected_decision_clock: str,
    expected_action_timing_policy: str,
    expected_valuation_convention: str,
    observed_decision_clock: str | None,
    observed_action_timing_policy: str | None,
    observed_valuation_convention: str | None,
    target_horizon_family: str | None = None,
    parent_adjusted_open_provenance_status: str | None = None,
) -> dict[str, Any]:
    reasons: set[str] = set()
    if observed_decision_clock != expected_decision_clock or observed_action_timing_policy != expected_action_timing_policy:
        reasons.add("benchmark_anchor_mismatch")
    if observed_valuation_convention != expected_valuation_convention:
        reasons.add("benchmark_valuation_convention_mismatch")
    if (
        target_horizon_family == "monthly_rebalance_action_aligned"
        and parent_adjusted_open_provenance_status != "verified"
    ):
        reasons.add("benchmark_parent_truth_mismatch")

    row_by_ticker_and_date: dict[str, dict[date, dict[str, object]]] = defaultdict(dict)
    trading_ts_values: list[str] = []
    for row in parent_rows:
        ticker = str(row["ticker"])
        trade_date = iso_ts_to_date(str(row["ts"]))
        row_by_ticker_and_date[ticker][trade_date] = row
        trading_ts_values.append(str(row["ts"]))
    trading_ts_values = sorted(set(trading_ts_values))
    benchmark_by_date = row_by_ticker_and_date.get(benchmark_symbol, {})
    month_end_decision_ts_values = list_month_end_decision_ts_values(parent_rows)
    next_month_end_by_decision_ts = {
        month_end_decision_ts_values[index]: month_end_decision_ts_values[index + 1]
        for index in range(len(month_end_decision_ts_values) - 1)
    }

    for decision_ts in sorted(set(decision_ts_values)):
        decision_date = iso_ts_to_date(decision_ts)
        benchmark_decision_row = benchmark_by_date.get(decision_date)
        if benchmark_decision_row is None or str(benchmark_decision_row["ts"]) != decision_ts:
            reasons.add("benchmark_missing_decision_bar")
        action_ts = _find_next_ts(trading_ts_values, decision_ts)
        if action_ts is None:
            reasons.add("benchmark_missing_next_action_bar")
            continue
        action_date = iso_ts_to_date(action_ts)
        benchmark_action_row = benchmark_by_date.get(action_date)
        if benchmark_action_row is None or str(benchmark_action_row["ts"]) != action_ts:
            reasons.add("benchmark_missing_next_action_bar")
        if target_horizon_family == "monthly_rebalance_action_aligned":
            if benchmark_action_row is None:
                reasons.add("benchmark_missing_entry_open")
            next_decision_ts = next_month_end_by_decision_ts.get(decision_ts)
            if next_decision_ts is None:
                reasons.add("benchmark_missing_exit_open")
                continue
            exit_action_ts = _find_next_ts(trading_ts_values, next_decision_ts)
            if exit_action_ts is None:
                reasons.add("benchmark_missing_exit_open")
                continue
            exit_action_row = benchmark_by_date.get(iso_ts_to_date(exit_action_ts))
            if exit_action_row is None or str(exit_action_row["ts"]) != exit_action_ts:
                reasons.add("benchmark_missing_exit_open")

    ordered_reasons = [reason for reason in BENCHMARK_REASON_ORDER if reason in reasons]
    return {
        "benchmark_actionability_status": (
            BENCHMARK_ACTIONABILITY_READY
            if not ordered_reasons
            else BENCHMARK_ACTIONABILITY_BLOCKED
        ),
        "benchmark_actionability_reason": None if not ordered_reasons else ordered_reasons[0],
        "benchmark_actionability_reasons": ordered_reasons,
    }


def build_ml_strategy_promotion_state(
    *,
    profile: MLStrategyProfile,
    parent_adjusted_verification_status: str | None,
    parent_adjusted_verification_reason: str | None,
    parent_adjusted_open_provenance_status: str | None = None,
    parent_adjusted_open_provenance_reason: str | None = None,
    classification_truth_status: str | None = None,
    provenance_resolution: str,
    semantic_payload_matches: bool,
    benchmark_preflight: Mapping[str, Any],
) -> dict[str, Any]:
    families: dict[str, list[str]] = {family: [] for family in BLOCKER_FAMILY_ORDER}

    if profile.strategy_validity_truth == "harness_compatibility_only_not_monthly_research_validated":
        families["research_validity_blocked"].append("bridge_variant_not_monthly_research_validated")
    if profile.target_alignment_truth == "bridge_only_not_monthly_aligned":
        families["research_validity_blocked"].append("target_horizon_not_monthly_aligned")
    if profile.evaluation_family == "latest_holdout_single_fold_only":
        families["evaluation_truth_blocked"].append("evaluation_family_latest_holdout_only")
    if parent_adjusted_verification_status != "verified":
        families["market_data_truth_blocked"].append(
            str(parent_adjusted_verification_reason or "adjusted_verification_blocked")
        )
    if (
        profile.target_horizon_family == "monthly_rebalance_action_aligned"
        and parent_adjusted_open_provenance_status != "verified"
    ):
        families["market_data_truth_blocked"].append(
            str(parent_adjusted_open_provenance_reason or "adjusted_open_provenance_blocked")
        )
    if not classification_truth_is_operational_ticker_keyed_not_historical(classification_truth_status):
        families["market_data_truth_blocked"].append(
            "classification_truth_not_operational_ticker_keyed_not_historical"
        )
    if benchmark_preflight["benchmark_actionability_status"] != BENCHMARK_ACTIONABILITY_READY:
        families["benchmark_actionability_blocked"].extend(
            str(reason)
            for reason in benchmark_preflight.get("benchmark_actionability_reasons", [])
        )
    if provenance_resolution != PROVENANCE_RESOLUTION_EXPLICIT:
        families["provenance_blocked"].append("provenance_resolution_unresolved")
    if not semantic_payload_matches:
        families["provenance_blocked"].append("ml_strategy_payload_mismatch")

    ordered_families = [family for family in BLOCKER_FAMILY_ORDER if families[family]]
    ordered_by_family = {
        family: sorted(set(families[family]))
        for family in ordered_families
    }
    ordered_blockers = [
        blocker
        for family in BLOCKER_FAMILY_ORDER
        for blocker in ordered_by_family.get(family, [])
    ]
    readiness_status = resolve_ml_promotion_readiness_status(
        profile=profile,
        blockers=ordered_blockers,
        provenance_resolution=provenance_resolution,
        semantic_payload_matches=semantic_payload_matches,
        benchmark_actionability_status=str(benchmark_preflight["benchmark_actionability_status"]),
        market_data_truth_ready=(
            parent_adjusted_verification_status == "verified"
            and (
                profile.target_horizon_family != "monthly_rebalance_action_aligned"
                or parent_adjusted_open_provenance_status == "verified"
            )
            and classification_truth_is_operational_ticker_keyed_not_historical(classification_truth_status)
        ),
    )
    return {
        "promotion_readiness_status": readiness_status,
        "promotion_blocker_families": ordered_families,
        "promotion_blockers_by_family": ordered_by_family,
        "promotion_blockers": ordered_blockers,
    }


def resolve_ml_promotion_readiness_status(
    *,
    profile: MLStrategyProfile,
    blockers: list[str],
    provenance_resolution: str,
    semantic_payload_matches: bool,
    benchmark_actionability_status: str,
    market_data_truth_ready: bool,
) -> str:
    if profile.promotion_readiness_status == PROMOTION_READINESS_NOT_READY:
        return PROMOTION_READINESS_NOT_READY
    if (
        not blockers
        and provenance_resolution == PROVENANCE_RESOLUTION_EXPLICIT
        and semantic_payload_matches
        and benchmark_actionability_status == BENCHMARK_ACTIONABILITY_READY
        and market_data_truth_ready
    ):
        return PROMOTION_READINESS_READY
    return PROMOTION_READINESS_BLOCKED


def build_ml_strategy_decision_ts_values(payload: Mapping[str, Any]) -> list[str]:
    coverage_rows = payload.get("decision_coverage_rows", [])
    projected_decision_ts_values = {
        str(row["decision_ts"])
        for row in coverage_rows
        if row.get("decision_ts") is not None and int(row.get("projected_owner_row_count", 0) or 0) > 0
    }
    if projected_decision_ts_values:
        return sorted(projected_decision_ts_values)
    predicted_decision_ts_values = {
        str(row["decision_ts"])
        for row in coverage_rows
        if row.get("decision_ts") is not None and int(row.get("predicted_symbol_count", 0) or 0) > 0
    }
    if predicted_decision_ts_values:
        return sorted(predicted_decision_ts_values)
    return sorted(
        {
            str(row["decision_ts"])
            for row in coverage_rows
            if row.get("decision_ts") is not None
        }
    )


def payload_matches_profile_for_variant(payload: Mapping[str, Any], profile: MLStrategyProfile) -> bool:
    return payload_matches_ml_strategy_profile(payload, ml_strategy_variant=profile.ml_strategy_variant)


def list_month_end_decision_ts_values(parent_rows: list[dict[str, object]]) -> list[str]:
    decision_ts_by_date: dict[date, str] = {}
    trading_dates: list[date] = []
    for row in parent_rows:
        trade_date = iso_ts_to_date(str(row["ts"]))
        decision_ts_by_date.setdefault(trade_date, str(row["ts"]))
        trading_dates.append(trade_date)
    return [
        decision_ts_by_date[trade_date]
        for trade_date in _list_month_end_dates(sorted(set(trading_dates)))
    ]


def _list_month_end_dates(trading_dates: list[date]) -> list[date]:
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


def _find_next_ts(trading_ts_values: list[str], decision_ts: str) -> str | None:
    index = bisect_right(trading_ts_values, decision_ts)
    if index >= len(trading_ts_values):
        return None
    return trading_ts_values[index]


__all__ = [
    "BENCHMARK_ACTIONABILITY_BLOCKED",
    "BENCHMARK_ACTIONABILITY_READY",
    "BLOCKER_FAMILY_ORDER",
    "PROMOTION_READINESS_BLOCKED",
    "PROMOTION_READINESS_NOT_READY",
    "PROMOTION_READINESS_READY",
    "build_ml_strategy_benchmark_preflight",
    "build_ml_strategy_decision_ts_values",
    "build_ml_strategy_promotion_state",
    "list_month_end_decision_ts_values",
    "payload_matches_profile_for_variant",
    "resolve_ml_promotion_readiness_status",
]
