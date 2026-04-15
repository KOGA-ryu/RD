from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from app.db.connection import get_connection
from app.feature_store.artifacts import write_feature_set_artifact
from app.feature_store.feature_spec import FeatureSpec, get_default_feature_spec, get_feature_spec
from app.feature_store.serialization import canonicalize_feature_float
from app.lineage import register_feature_set, register_feature_spec
from app.market_state import simple_returns


def materialize_feature_set(
    *,
    db_path: str,
    market_data_parent_id: str | None = None,
    canonical_bar_set_id: str | None = None,
    feature_spec_id: str | None = None,
) -> dict[str, Any]:
    if bool(market_data_parent_id) == bool(canonical_bar_set_id):
        raise ValueError("exactly one of market_data_parent_id or canonical_bar_set_id is required")
    resolved_market_data_parent_id = (
        canonical_bar_set_id if canonical_bar_set_id is not None else market_data_parent_id
    )
    feature_spec = (
        get_default_feature_spec()
        if feature_spec_id is None
        else get_feature_spec(feature_spec_id)
    )
    from app.market_data.artifacts import (
        get_market_data_parent_manifest_by_id,
        list_market_data_parent_rows_by_id,
    )
    parent_manifest = get_market_data_parent_manifest_by_id(db_path, resolved_market_data_parent_id)
    _validate_canonical_parent(parent_manifest, feature_spec)

    canonical_rows = list_market_data_parent_rows_by_id(db_path, resolved_market_data_parent_id)
    semantic_row_payloads, excluded_row_count_total = _build_feature_row_payloads(canonical_rows, feature_spec)
    excluded_row_count_by_reason = (
        {} if excluded_row_count_total == 0 else {"insufficient_history": excluded_row_count_total}
    )
    null_count_by_feature = {column_name: 0 for column_name in feature_spec.feature_column_list}

    artifact = write_feature_set_artifact(
        db_path=db_path,
        market_data_parent_id=resolved_market_data_parent_id,
        canonical_bar_set_id=None if resolved_market_data_parent_id.startswith("mhs_") else resolved_market_data_parent_id,
        feature_spec_id=feature_spec.feature_spec_id,
        feature_spec_version=feature_spec.version,
        timeframe=feature_spec.timeframe,
        feature_column_list=list(feature_spec.feature_column_list),
        anchor_convention=feature_spec.payload["anchor_convention"],
        window_type=feature_spec.payload["window_type"],
        max_lookback_bars=feature_spec.payload["max_lookback_bars"],
        warmup_policy=feature_spec.payload["warmup_policy"],
        null_policy=feature_spec.payload["null_policy"],
        missing_input_policy=feature_spec.payload["missing_input_policy"],
        source_observation_count=len(canonical_rows),
        emitted_row_count=len(semantic_row_payloads),
        excluded_row_count_total=excluded_row_count_total,
        excluded_row_count_by_reason=excluded_row_count_by_reason,
        null_count_by_feature=null_count_by_feature,
        semantic_row_payloads=semantic_row_payloads,
    )

    with get_connection(db_path) as conn:
        _persist_feature_rows(conn, artifact["stored_rows"])
        register_feature_spec(
            conn,
            feature_spec_id=feature_spec.feature_spec_id,
            version=feature_spec.version,
            content_hash=feature_spec.content_hash,
            registered_at=artifact["manifest"]["created_at"],
        )
        register_feature_set(
            conn,
            manifest=artifact["manifest"],
            materialized_at=artifact["manifest"]["created_at"],
            manifest_path=artifact["manifest_path"],
            rows_path=artifact["rows_path"],
        )
        conn.commit()

    return artifact


def _validate_canonical_parent(canonical_manifest: dict[str, Any], feature_spec: FeatureSpec) -> None:
    if canonical_manifest["artifact_type"] not in {"canonical_bar_set", "market_history_slice"}:
        raise ValueError("market-data parent must be a canonical_bar_set or market_history_slice")

    expected_fields = feature_spec.payload["required_canonical_bar_manifest_fields"]
    for field_name, expected_value in expected_fields.items():
        actual_value = canonical_manifest.get(field_name)
        if actual_value != expected_value:
            raise ValueError(f"canonical parent field {field_name} must be {expected_value}")

    timeframe_list = canonical_manifest.get("timeframe_list")
    if timeframe_list != [feature_spec.timeframe]:
        raise ValueError("canonical parent timeframe_list is incompatible with feature spec")


def _build_feature_row_payloads(
    canonical_rows: list[dict[str, Any]],
    feature_spec: FeatureSpec,
) -> tuple[list[dict[str, str]], int]:
    _validate_required_columns(canonical_rows, feature_spec)
    _validate_unique_observation_keys(canonical_rows)
    grouped_rows: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in canonical_rows:
        _validate_close_value(row["close"], ticker=row["ticker"], ts=row["ts"])
        grouped_rows[(row["ticker"], row["timeframe"])].append(row)

    semantic_payloads: list[dict[str, str]] = []
    excluded_row_count_total = 0
    for ticker_timeframe in sorted(grouped_rows):
        rows = sorted(grouped_rows[ticker_timeframe], key=lambda row: row["ts"])
        one_step_returns = simple_returns([row["close"] for row in rows])
        for row_index, current_row in enumerate(rows):
            if row_index < feature_spec.payload["max_lookback_bars"]:
                excluded_row_count_total += 1
                continue

            lag_1_row = rows[row_index - 1]
            lag_5_row = rows[row_index - 5]
            rolling_rows = rows[row_index - 4 : row_index + 1]

            close_lag_1 = lag_1_row["close"]
            close_lag_5 = lag_5_row["close"]
            current_close = current_row["close"]
            rolling_closes = [row["close"] for row in rolling_rows]
            rolling_mean_5 = sum(rolling_closes) / 5
            rolling_std_5 = math.sqrt(sum((value - rolling_mean_5) ** 2 for value in rolling_closes) / 5)

            semantic_payloads.append(
                {
                    "ticker": current_row["ticker"],
                    "timeframe": current_row["timeframe"],
                    "as_of_ts": current_row["ts"],
                    "feature_window_start_ts": lag_5_row["ts"],
                    "feature_window_end_ts": current_row["ts"],
                    "feature_spec_id": feature_spec.feature_spec_id,
                    "feature_spec_version": feature_spec.version,
                    "close_lag_1": canonicalize_feature_float(close_lag_1),
                    "close_lag_5": canonicalize_feature_float(close_lag_5),
                    "return_1": canonicalize_feature_float(float(one_step_returns[row_index])),
                    "return_5": canonicalize_feature_float((current_close / close_lag_5) - 1),
                    "rolling_mean_5": canonicalize_feature_float(rolling_mean_5),
                    "rolling_std_5": canonicalize_feature_float(rolling_std_5),
                }
            )

    return semantic_payloads, excluded_row_count_total


def _persist_feature_rows(conn, stored_rows: list[dict[str, str]]) -> None:
    for row in stored_rows:
        conn.execute(
            """
            INSERT OR IGNORE INTO feature_rows (
                feature_set_id,
                ticker,
                timeframe,
                as_of_ts,
                feature_window_start_ts,
                feature_window_end_ts,
                feature_spec_id,
                feature_spec_version,
                close_lag_1,
                close_lag_5,
                return_1,
                return_5,
                rolling_mean_5,
                rolling_std_5
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["feature_set_id"],
                row["ticker"],
                row["timeframe"],
                row["as_of_ts"],
                row["feature_window_start_ts"],
                row["feature_window_end_ts"],
                row["feature_spec_id"],
                row["feature_spec_version"],
                float(row["close_lag_1"]),
                float(row["close_lag_5"]),
                float(row["return_1"]),
                float(row["return_5"]),
                float(row["rolling_mean_5"]),
                float(row["rolling_std_5"]),
            ),
        )


def _validate_required_columns(
    canonical_rows: list[dict[str, Any]],
    feature_spec: FeatureSpec,
) -> None:
    required_columns = set(feature_spec.payload["required_canonical_bar_columns"])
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
        raise ValueError(f"close must be numeric for feature materialization: {ticker} {ts}")
    if not math.isfinite(close_value):
        raise ValueError(f"close must be finite for feature materialization: {ticker} {ts}")
    if close_value <= 0:
        raise ValueError(f"close must be > 0 for feature materialization: {ticker} {ts}")


__all__ = ["materialize_feature_set"]
