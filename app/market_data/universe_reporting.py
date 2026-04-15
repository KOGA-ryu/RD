from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import median
from typing import Any

from app.market_data.artifacts import (
    get_artifact_root,
    get_market_data_parent_manifest_by_id,
    list_market_data_parent_rows_by_id,
)
from app.market_data.backtesting_policy import (
    ACTIVE_CANDIDATE_GRACE_TRADING_DAYS,
    ANOMALY_COOLDOWN_TRADING_DAYS,
    MIN_CLOSE,
    MIN_PRIOR_BAR_COUNT,
    MIN_TRAILING_COVERAGE_RATIO,
    MIN_TRAILING_MEDIAN_DOLLAR_VOLUME_60,
    classify_classification_overlay_status,
    classify_instrument_eligibility_reason,
    get_classification_registry_provenance,
    resolve_instrument_classification,
)
from app.market_data.market_calendar import is_trading_day
from app.market_data.market_parent import market_data_parent_sort_key


def list_known_market_data_parent_ids(db_path: str) -> list[str]:
    parent_ids: set[str] = set()
    artifact_root = get_artifact_root(db_path)
    for manifest_path in sorted((artifact_root / "canonical_bar_sets").glob("*/manifest.json")):
        manifest = _read_json(manifest_path)
        canonical_bar_set_id = manifest.get("canonical_bar_set_id")
        if isinstance(canonical_bar_set_id, str):
            parent_ids.add(canonical_bar_set_id)
    for manifest_path in sorted((artifact_root / "market_history_slices").glob("*/manifest.json")):
        manifest = _read_json(manifest_path)
        market_history_slice_id = manifest.get("market_history_slice_id")
        if isinstance(market_history_slice_id, str):
            parent_ids.add(market_history_slice_id)
    return sorted(parent_ids)


def build_daily_universe_evaluation_rows(
    *,
    db_path: str,
    market_data_parent_id: str,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    if not rows:
        return []
    rows_by_ticker = _group_parent_rows_by_ticker(rows)
    trading_dates = _trading_date_spine(rows)
    classification_overlay_status = classify_classification_overlay_status(
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    registry_provenance = get_classification_registry_provenance(
        classification_registry_path=classification_registry_path,
    )
    evaluation_rows: list[dict[str, Any]] = []
    for trading_date_index, trading_date in enumerate(trading_dates):
        trailing_coverage_window = trading_dates[
            max(0, trading_date_index - MIN_PRIOR_BAR_COUNT + 1) : trading_date_index + 1
        ]
        trailing_cooldown_window = trading_dates[
            max(0, trading_date_index - ANOMALY_COOLDOWN_TRADING_DAYS + 1) : trading_date_index + 1
        ]
        # The active-candidate window is inclusive of today. A symbol is active on t iff
        # its last_seen_date is on or after the trading-spine date at index t-19.
        active_candidate_window_start = trading_dates[
            max(0, trading_date_index - ACTIVE_CANDIDATE_GRACE_TRADING_DAYS + 1)
        ]
        coverage_window_start = trailing_coverage_window[0]
        cooldown_window_start = trailing_cooldown_window[0]
        for ticker, symbol_rows in rows_by_ticker.items():
            observed_dates = symbol_rows["observed_dates"]
            first_observed_date = observed_dates[0]
            if first_observed_date > trading_date:
                continue

            last_seen_index = bisect_right(observed_dates, trading_date) - 1
            if last_seen_index < 0:
                continue
            last_seen_date = observed_dates[last_seen_index]
            active_candidate = last_seen_date >= active_candidate_window_start
            current_row = symbol_rows["row_by_date"].get(trading_date)
            prior_bar_count = bisect_left(observed_dates, trading_date)
            current_index = bisect_right(observed_dates, trading_date)
            classification = resolve_instrument_classification(
                ticker,
                classification_registry_path=classification_registry_path,
                classification_overrides=classification_overrides,
            )

            close_value = None if current_row is None else float(current_row["close"])
            dollar_volume = None if current_row is None else float(current_row["close"]) * float(current_row["volume"])
            trailing_median_dollar_volume = None
            if current_index > 0:
                trailing_dollar_volumes = symbol_rows["dollar_volumes"][max(0, current_index - 60) : current_index]
                if trailing_dollar_volumes:
                    trailing_median_dollar_volume = float(median(trailing_dollar_volumes))
            trailing_coverage_ratio = None
            if trailing_coverage_window:
                observed_in_window = bisect_right(observed_dates, trading_date) - bisect_left(
                    observed_dates,
                    coverage_window_start,
                )
                trailing_coverage_ratio = observed_in_window / len(trailing_coverage_window)
            anomaly_cooldown_active = False
            anomaly_dates = symbol_rows["anomaly_dates"]
            if anomaly_dates:
                anomaly_cooldown_active = (
                    bisect_right(anomaly_dates, trading_date)
                    - bisect_left(anomaly_dates, cooldown_window_start)
                ) > 0

            exclusion_reason = None
            if active_candidate:
                exclusion_reason = classify_instrument_eligibility_reason(classification)
                if exclusion_reason is None and current_row is None:
                    exclusion_reason = "missing_current_bar"
                if exclusion_reason is None and anomaly_cooldown_active:
                    exclusion_reason = "anomaly_cooldown_active"
                if exclusion_reason is None and close_value is not None and close_value < MIN_CLOSE:
                    exclusion_reason = "close_below_5"
                if exclusion_reason is None and prior_bar_count < MIN_PRIOR_BAR_COUNT:
                    exclusion_reason = "insufficient_prior_bars"
                if (
                    exclusion_reason is None
                    and trailing_median_dollar_volume is not None
                    and trailing_median_dollar_volume < MIN_TRAILING_MEDIAN_DOLLAR_VOLUME_60
                ):
                    exclusion_reason = "insufficient_trailing_median_dollar_volume"
                if (
                    exclusion_reason is None
                    and trailing_coverage_ratio is not None
                    and trailing_coverage_ratio < MIN_TRAILING_COVERAGE_RATIO
                ):
                    exclusion_reason = "insufficient_trailing_coverage"

            evaluation_rows.append(
                {
                    "market_data_parent_id": market_data_parent_id,
                    "artifact_type": manifest["artifact_type"],
                    "trading_date": trading_date.isoformat(),
                    "ticker": ticker,
                    "classification": classification,
                    "classification_overlay_status": classification_overlay_status,
                    **registry_provenance,
                    "classification_truth_status": registry_provenance["classification_truth_status"],
                    "active_candidate": active_candidate,
                    "inactive_stale": not active_candidate,
                    "last_seen_trading_date": last_seen_date.isoformat(),
                    "has_current_bar": current_row is not None,
                    "current_close": close_value,
                    "current_dollar_volume": dollar_volume,
                    "prior_bar_count": prior_bar_count,
                    "trailing_median_dollar_volume_60": trailing_median_dollar_volume,
                    "trailing_coverage_ratio": trailing_coverage_ratio,
                    "anomaly_cooldown_active": anomaly_cooldown_active,
                    "eligible": active_candidate and exclusion_reason is None,
                    "exclusion_reason": exclusion_reason,
                }
            )
    return evaluation_rows


def build_daily_universe_summary_rows(
    evaluation_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if not evaluation_rows:
        return []
    rows_by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in evaluation_rows:
        rows_by_date[str(row["trading_date"])].append(row)
    summary_rows: list[dict[str, Any]] = []
    for trading_date in sorted(rows_by_date):
        current_rows = rows_by_date[trading_date]
        active_rows = [row for row in current_rows if bool(row["active_candidate"])]
        eligible_tickers = sorted(
            str(row["ticker"])
            for row in active_rows
            if bool(row["eligible"])
        )
        exclusion_counts = Counter(
            str(row["exclusion_reason"])
            for row in active_rows
            if row["exclusion_reason"] is not None
        )
        summary_rows.append(
            {
                "market_data_parent_id": str(current_rows[0]["market_data_parent_id"]),
                "artifact_type": str(current_rows[0]["artifact_type"]),
                "trading_date": trading_date,
                "classification_overlay_status": str(current_rows[0]["classification_overlay_status"]),
                "classification_registry_version": str(current_rows[0]["classification_registry_version"]),
                "classification_registry_mode": str(current_rows[0]["classification_registry_mode"]),
                "classification_registry_hash": str(current_rows[0]["classification_registry_hash"]),
                "classification_truth_status": str(current_rows[0]["classification_truth_status"]),
                "candidate_symbol_count": len(active_rows),
                "inactive_stale_symbol_count": sum(
                    1 for row in current_rows if bool(row["inactive_stale"])
                ),
                "present_bar_symbol_count": sum(
                    1 for row in active_rows if bool(row["has_current_bar"])
                ),
                "eligible_symbol_count": len(eligible_tickers),
                "excluded_symbol_count": len(active_rows) - len(eligible_tickers),
                "unresolved_symbol_count": sum(
                    1 for row in active_rows if row["classification"] is None
                ),
                "eligible_tickers": eligible_tickers,
                "exclusion_reason_counts": dict(sorted(exclusion_counts.items())),
            }
        )
    return summary_rows


def group_daily_universe_rows_by_date(
    evaluation_rows: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    rows_by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in evaluation_rows:
        rows_by_date[str(row["trading_date"])].append(row)
    return dict(rows_by_date)


def row_has_universe_anomaly(row: dict[str, Any]) -> bool:
    return float(row["volume"]) == 0 or not ohlcv_row_is_valid(row)


def ohlcv_row_is_valid(row: dict[str, Any]) -> bool:
    open_value = float(row["open"])
    high_value = float(row["high"])
    low_value = float(row["low"])
    close_value = float(row["close"])
    volume = float(row["volume"])
    if any(
        value != value or value in (float("inf"), float("-inf"))
        for value in (open_value, high_value, low_value, close_value, volume)
    ):
        return False
    if high_value < max(open_value, close_value, low_value):
        return False
    if low_value > min(open_value, close_value, high_value):
        return False
    if volume < 0:
        return False
    if open_value <= 0 or close_value <= 0:
        return False
    return True


def iso_ts_to_date(ts: str) -> date:
    return date.fromisoformat(ts[:10])


def _group_parent_rows_by_ticker(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[str(row["ticker"])].append(row)
    grouped_rows: dict[str, dict[str, Any]] = {}
    for ticker, ticker_rows in grouped.items():
        ordered_rows = sorted(ticker_rows, key=market_data_parent_sort_key)
        observed_dates = [iso_ts_to_date(str(row["ts"])) for row in ordered_rows]
        grouped_rows[ticker] = {
            "rows": ordered_rows,
            "row_by_date": {
                observed_date: row
                for observed_date, row in zip(observed_dates, ordered_rows, strict=True)
            },
            "observed_dates": observed_dates,
            "dollar_volumes": [float(row["close"]) * float(row["volume"]) for row in ordered_rows],
            "anomaly_dates": [
                observed_date
                for observed_date, row in zip(observed_dates, ordered_rows, strict=True)
                if row_has_universe_anomaly(row)
            ],
        }
    return grouped_rows


def _trading_date_spine(rows: list[dict[str, Any]]) -> list[date]:
    observed_dates = sorted({iso_ts_to_date(str(row["ts"])) for row in rows})
    current = observed_dates[0]
    end = observed_dates[-1]
    trading_dates: list[date] = []
    while current <= end:
        if is_trading_day(current):
            trading_dates.append(current)
        current += timedelta(days=1)
    return trading_dates


def _read_json(path):
    import json

    return json.loads(path.read_text(encoding="utf-8"))


__all__ = [
    "build_daily_universe_evaluation_rows",
    "build_daily_universe_summary_rows",
    "group_daily_universe_rows_by_date",
    "iso_ts_to_date",
    "list_known_market_data_parent_ids",
    "ohlcv_row_is_valid",
    "row_has_universe_anomaly",
]
