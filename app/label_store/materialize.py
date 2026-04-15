from __future__ import annotations

import math
from collections import defaultdict
from datetime import date
from typing import Any

from app.db.connection import get_connection
from app.label_store.artifacts import write_label_set_artifact
from app.label_store.label_spec import LabelSpec, get_default_label_spec, get_label_spec
from app.label_store.serialization import canonicalize_label_float
from app.lineage import register_label_set, register_label_spec


def materialize_label_set(
    *,
    db_path: str,
    market_data_parent_id: str | None = None,
    canonical_bar_set_id: str | None = None,
    label_spec_id: str | None = None,
) -> dict[str, Any]:
    if bool(market_data_parent_id) == bool(canonical_bar_set_id):
        raise ValueError("exactly one of market_data_parent_id or canonical_bar_set_id is required")
    resolved_market_data_parent_id = (
        canonical_bar_set_id if canonical_bar_set_id is not None else market_data_parent_id
    )
    label_spec = get_default_label_spec() if label_spec_id is None else get_label_spec(label_spec_id)
    from app.market_data.artifacts import (
        get_market_data_parent_manifest_by_id,
        list_market_data_parent_rows_by_id,
    )
    canonical_manifest = get_market_data_parent_manifest_by_id(db_path, resolved_market_data_parent_id)
    _validate_canonical_parent(canonical_manifest, label_spec)

    canonical_rows = list_market_data_parent_rows_by_id(db_path, resolved_market_data_parent_id)
    semantic_row_payloads, excluded_row_count_by_reason = _build_label_row_payloads(canonical_rows, label_spec)
    excluded_row_count_total = sum(excluded_row_count_by_reason.values())
    null_count_by_label = {column_name: 0 for column_name in label_spec.label_column_list}

    artifact = write_label_set_artifact(
        db_path=db_path,
        market_data_parent_id=resolved_market_data_parent_id,
        canonical_bar_set_id=None if resolved_market_data_parent_id.startswith("mhs_") else resolved_market_data_parent_id,
        label_spec_id=label_spec.label_spec_id,
        label_spec_version=label_spec.version,
        timeframe=label_spec.timeframe,
        label_column_list=list(label_spec.label_column_list),
        anchor_convention=label_spec.payload["anchor_convention"],
        horizon_descriptor={
            "horizon_family": label_spec.payload["horizon_family"],
            "horizon_parameters": label_spec.payload["horizon_parameters"],
        },
        resolution_policy=label_spec.payload["resolution_policy"],
        incomplete_horizon_policy=label_spec.payload["incomplete_horizon_policy"],
        missing_input_policy=label_spec.payload["missing_input_policy"],
        source_observation_count=len(canonical_rows),
        emitted_row_count=len(semantic_row_payloads),
        excluded_row_count_total=excluded_row_count_total,
        excluded_row_count_by_reason=excluded_row_count_by_reason,
        null_count_by_label=null_count_by_label,
        semantic_row_payloads=semantic_row_payloads,
    )

    with get_connection(db_path) as conn:
        _persist_label_rows(conn, artifact["stored_rows"])
        register_label_spec(
            conn,
            label_spec_id=label_spec.label_spec_id,
            version=label_spec.version,
            content_hash=label_spec.content_hash,
            registered_at=artifact["manifest"]["created_at"],
        )
        register_label_set(
            conn,
            manifest=artifact["manifest"],
            materialized_at=artifact["manifest"]["created_at"],
            manifest_path=artifact["manifest_path"],
            rows_path=artifact["rows_path"],
        )
        conn.commit()

    return artifact


def _validate_canonical_parent(canonical_manifest: dict[str, Any], label_spec: LabelSpec) -> None:
    if canonical_manifest["artifact_type"] not in {"canonical_bar_set", "market_history_slice"}:
        raise ValueError("market-data parent must be a canonical_bar_set or market_history_slice")

    expected_fields = label_spec.payload["required_canonical_bar_manifest_fields"]
    for field_name, expected_value in expected_fields.items():
        actual_value = canonical_manifest.get(field_name)
        if actual_value != expected_value:
            raise ValueError(f"canonical parent field {field_name} must be {expected_value}")

    timeframe_list = canonical_manifest.get("timeframe_list")
    if timeframe_list != [label_spec.timeframe]:
        raise ValueError("canonical parent timeframe_list is incompatible with label spec")
    if label_spec.target_family == "action_hold_monthly":
        if canonical_manifest.get("adjusted_verification_status") != "verified":
            raise ValueError("action-aligned monthly labels require adjusted_verification_status=verified")
        if canonical_manifest.get("adjusted_open_provenance_status") != "verified":
            raise ValueError("action-aligned monthly labels require adjusted_open_provenance_status=verified")


def _build_label_row_payloads(
    canonical_rows: list[dict[str, Any]],
    label_spec: LabelSpec,
) -> tuple[list[dict[str, str]], dict[str, int]]:
    _validate_required_columns(canonical_rows, label_spec)
    _validate_unique_observation_keys(canonical_rows)
    if label_spec.target_family == "action_hold_monthly":
        return _build_action_hold_monthly_label_row_payloads(canonical_rows, label_spec)
    grouped_rows: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in canonical_rows:
        _validate_close_value(row["close"], ticker=row["ticker"], ts=row["ts"])
        grouped_rows[(row["ticker"], row["timeframe"])].append(row)

    semantic_payloads: list[dict[str, str]] = []
    excluded_row_count_total = 0
    future_bars = label_spec.payload["horizon_parameters"]["future_bars"]

    for ticker_timeframe in sorted(grouped_rows):
        rows = sorted(grouped_rows[ticker_timeframe], key=lambda row: row["ts"])
        for row_index, current_row in enumerate(rows):
            if row_index + future_bars >= len(rows):
                excluded_row_count_total += 1
                continue

            future_start_row = rows[row_index + 1]
            future_end_row = rows[row_index + future_bars]
            current_close = current_row["close"]
            future_close = future_end_row["close"]
            _validate_close_value(future_close, ticker=current_row["ticker"], ts=future_end_row["ts"])

            semantic_payloads.append(
                {
                    "ticker": current_row["ticker"],
                    "timeframe": current_row["timeframe"],
                    "as_of_ts": current_row["ts"],
                    "label_window_start_ts": future_start_row["ts"],
                    "label_window_end_ts": future_end_row["ts"],
                    "label_spec_id": label_spec.label_spec_id,
                    "label_spec_version": label_spec.version,
                    **_build_label_value_payload(
                        label_spec=label_spec,
                        value=canonicalize_label_float((future_close / current_close) - 1),
                    ),
                }
            )

    return semantic_payloads, {} if excluded_row_count_total == 0 else {"incomplete_horizon": excluded_row_count_total}


def _build_action_hold_monthly_label_row_payloads(
    canonical_rows: list[dict[str, Any]],
    label_spec: LabelSpec,
) -> tuple[list[dict[str, str]], dict[str, int]]:
    trading_dates = sorted({_iso_ts_to_date(str(row["ts"])) for row in canonical_rows})
    month_end_dates = _list_month_end_dates(trading_dates)
    grouped_rows: dict[tuple[str, str], dict[date, dict[str, Any]]] = defaultdict(dict)
    for row in canonical_rows:
        _validate_open_value(row["open"], ticker=row["ticker"], ts=row["ts"])
        grouped_rows[(row["ticker"], row["timeframe"])][_iso_ts_to_date(str(row["ts"]))] = row

    semantic_payloads: list[dict[str, str]] = []
    excluded_row_count_by_reason: dict[str, int] = defaultdict(int)
    for ticker_timeframe in sorted(grouped_rows):
        row_by_date = grouped_rows[ticker_timeframe]
        for decision_index, decision_date in enumerate(month_end_dates[:-1]):
            current_row = row_by_date.get(decision_date)
            if current_row is None:
                continue
            next_decision_date = month_end_dates[decision_index + 1]
            action_entry_date = _find_next_trading_date(trading_dates, decision_date)
            action_exit_date = _find_next_trading_date(trading_dates, next_decision_date)
            if action_entry_date is None or row_by_date.get(action_entry_date) is None:
                excluded_row_count_by_reason["missing_exact_entry_open"] += 1
                continue
            if action_exit_date is None or row_by_date.get(action_exit_date) is None:
                excluded_row_count_by_reason["missing_exact_exit_open"] += 1
                continue
            entry_row = row_by_date[action_entry_date]
            exit_row = row_by_date[action_exit_date]
            _validate_open_value(entry_row["open"], ticker=current_row["ticker"], ts=entry_row["ts"])
            _validate_open_value(exit_row["open"], ticker=current_row["ticker"], ts=exit_row["ts"])
            semantic_payloads.append(
                {
                    "ticker": current_row["ticker"],
                    "timeframe": current_row["timeframe"],
                    "as_of_ts": current_row["ts"],
                    "label_window_start_ts": entry_row["ts"],
                    "label_window_end_ts": exit_row["ts"],
                    "label_spec_id": label_spec.label_spec_id,
                    "label_spec_version": label_spec.version,
                    **_build_label_value_payload(
                        label_spec=label_spec,
                        value=canonicalize_label_float((float(exit_row["open"]) / float(entry_row["open"])) - 1.0),
                    ),
                }
            )

    return semantic_payloads, dict(excluded_row_count_by_reason)


def _persist_label_rows(conn, stored_rows: list[dict[str, str]]) -> None:
    for row in stored_rows:
        conn.execute(
            """
            INSERT OR IGNORE INTO label_rows (
                label_set_id,
                ticker,
                timeframe,
                as_of_ts,
                label_window_start_ts,
                label_window_end_ts,
                label_spec_id,
                label_spec_version,
                forward_return_5,
                forward_return_20,
                action_hold_monthly_return
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["label_set_id"],
                row["ticker"],
                row["timeframe"],
                row["as_of_ts"],
                row["label_window_start_ts"],
                row["label_window_end_ts"],
                row["label_spec_id"],
                row["label_spec_version"],
                None if row.get("forward_return_5") is None else float(row["forward_return_5"]),
                None if row.get("forward_return_20") is None else float(row["forward_return_20"]),
                None if row.get("action_hold_monthly_return") is None else float(row["action_hold_monthly_return"]),
            ),
        )


def _build_label_value_payload(*, label_spec: LabelSpec, value: float) -> dict[str, float | None]:
    payload = {
        "forward_return_5": None,
        "forward_return_20": None,
        "action_hold_monthly_return": None,
    }
    target_column = label_spec.label_column_list[0]
    payload[target_column] = value
    return payload


def _validate_required_columns(canonical_rows: list[dict[str, Any]], label_spec: LabelSpec) -> None:
    required_columns = set(label_spec.payload["required_canonical_bar_columns"])
    for row in canonical_rows:
        missing = sorted(required_columns.difference(row))
        if missing:
            raise ValueError(f"canonical parent row is missing required columns: {', '.join(missing)}")


def _validate_unique_observation_keys(canonical_rows: list[dict[str, Any]]) -> None:
    seen_keys: set[tuple[str, str, str]] = set()
    for row in canonical_rows:
        observation_key = (row["ticker"], row["timeframe"], row["ts"])
        if observation_key in seen_keys:
            ticker, timeframe, ts = observation_key
            raise ValueError(
                "duplicate parent rows make the observation key ambiguous: "
                f"{ticker} {timeframe} {ts}"
            )
        seen_keys.add(observation_key)


def _validate_close_value(close_value: Any, *, ticker: str, ts: str) -> None:
    if not isinstance(close_value, (int, float)) or isinstance(close_value, bool):
        raise ValueError(f"close must be numeric for label materialization: {ticker} {ts}")
    if not math.isfinite(close_value):
        raise ValueError(f"close must be finite for label materialization: {ticker} {ts}")
    if close_value <= 0:
        raise ValueError(f"close must be > 0 for label materialization: {ticker} {ts}")


def _validate_open_value(open_value: Any, *, ticker: str, ts: str) -> None:
    if not isinstance(open_value, (int, float)) or isinstance(open_value, bool):
        raise ValueError(f"open must be numeric for label materialization: {ticker} {ts}")
    if not math.isfinite(open_value):
        raise ValueError(f"open must be finite for label materialization: {ticker} {ts}")
    if open_value <= 0:
        raise ValueError(f"open must be > 0 for label materialization: {ticker} {ts}")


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


def _find_next_trading_date(trading_dates: list[date], current_date: date) -> date | None:
    try:
        index = trading_dates.index(current_date)
    except ValueError:
        return None
    next_index = index + 1
    if next_index >= len(trading_dates):
        return None
    return trading_dates[next_index]


def _iso_ts_to_date(ts_value: str) -> date:
    return date.fromisoformat(ts_value[:10])


__all__ = ["materialize_label_set"]
