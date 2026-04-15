from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.artifact_paths import get_artifact_root
from app.feature_store.artifact_models import FeatureRow, FeatureSetSummary
from app.feature_store.feature_spec import get_feature_spec
from app.feature_store.ids import build_feature_set_id, feature_set_content_hash_from_id
from app.hash_utils import sha256_json


def get_feature_store_artifact_root(db_path: str) -> Path:
    return get_artifact_root(db_path, "feature_store_artifacts")


def get_feature_set_manifest(
    db_path: str,
    feature_set_id: str,
) -> dict[str, Any]:
    content_hash = feature_set_content_hash_from_id(feature_set_id)
    return _read_json(get_feature_store_artifact_root(db_path) / "feature_sets" / content_hash / "manifest.json")


def get_feature_set_summary(
    db_path: str,
    feature_set_id: str,
) -> FeatureSetSummary:
    manifest = get_feature_set_manifest(db_path, feature_set_id)
    feature_spec = get_feature_spec(manifest["feature_spec_id"])
    return FeatureSetSummary(
        feature_set_id=manifest["feature_set_id"],
        feature_spec_id=manifest["feature_spec_id"],
        feature_spec=feature_spec,
        market_data_parent_id=manifest.get("market_data_parent_id", manifest["canonical_bar_set_id"]),
        canonical_bar_set_id=manifest.get("canonical_bar_set_id"),
        timeframe=manifest["timeframe"],
        feature_column_list=tuple(manifest["feature_column_list"]),
        source_observation_count=manifest["source_observation_count"],
        emitted_row_count=manifest["emitted_row_count"],
        excluded_row_count_total=manifest["excluded_row_count_total"],
        excluded_row_count_by_reason=manifest["excluded_row_count_by_reason"],
        null_count_by_feature=manifest["null_count_by_feature"],
        content_hash=manifest["content_hash"],
    )


def list_feature_set_artifact_rows(
    db_path: str,
    feature_set_id: str,
) -> list[FeatureRow]:
    return [
        FeatureRow(
            feature_set_id=row_payload["feature_set_id"],
            ticker=row_payload["ticker"],
            timeframe=row_payload["timeframe"],
            as_of_ts=row_payload["as_of_ts"],
            feature_window_start_ts=row_payload["feature_window_start_ts"],
            feature_window_end_ts=row_payload["feature_window_end_ts"],
            feature_spec_id=row_payload["feature_spec_id"],
            feature_spec_version=row_payload["feature_spec_version"],
            close_lag_1=float(row_payload["close_lag_1"]),
            close_lag_5=float(row_payload["close_lag_5"]),
            return_1=float(row_payload["return_1"]),
            return_5=float(row_payload["return_5"]),
            rolling_mean_5=float(row_payload["rolling_mean_5"]),
            rolling_std_5=float(row_payload["rolling_std_5"]),
        )
        for row_payload in _list_feature_set_row_payloads(db_path, feature_set_id)
    ]


def _list_feature_set_row_payloads(
    db_path: str,
    feature_set_id: str,
) -> list[dict[str, Any]]:
    content_hash = feature_set_content_hash_from_id(feature_set_id)
    rows_path = get_feature_store_artifact_root(db_path) / "feature_sets" / content_hash / "rows.jsonl"
    return _read_jsonl(rows_path)


def write_feature_set_artifact(
    *,
    db_path: str,
    market_data_parent_id: str,
    canonical_bar_set_id: str | None,
    feature_spec_id: str,
    feature_spec_version: str,
    timeframe: str,
    feature_column_list: list[str],
    anchor_convention: str,
    window_type: str,
    max_lookback_bars: int,
    warmup_policy: str,
    null_policy: str,
    missing_input_policy: str,
    source_observation_count: int,
    emitted_row_count: int,
    excluded_row_count_total: int,
    excluded_row_count_by_reason: dict[str, int],
    null_count_by_feature: dict[str, int],
    semantic_row_payloads: list[dict[str, str]],
) -> dict[str, Any]:
    created_at = _utc_now()
    manifest = {
        "artifact_type": "feature_set",
        "feature_spec_id": feature_spec_id,
        "feature_spec_version": feature_spec_version,
        "market_data_parent_id": market_data_parent_id,
        "canonical_bar_set_id": canonical_bar_set_id,
        "timeframe": timeframe,
        "feature_column_list": feature_column_list,
        "anchor_convention": anchor_convention,
        "window_type": window_type,
        "max_lookback_bars": max_lookback_bars,
        "warmup_policy": warmup_policy,
        "null_policy": null_policy,
        "missing_input_policy": missing_input_policy,
        "source_observation_count": source_observation_count,
        "emitted_row_count": emitted_row_count,
        "excluded_row_count_total": excluded_row_count_total,
        "excluded_row_count_by_reason": excluded_row_count_by_reason,
        "null_count_by_feature": null_count_by_feature,
        "created_at": created_at,
        "code_version": None,
        "environment_reference": None,
        "build_started_at": created_at,
        "build_completed_at": created_at,
    }
    manifest["content_hash"] = sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "feature_spec_id": feature_spec_id,
            "market_data_parent_id": market_data_parent_id,
            "canonical_bar_set_id": canonical_bar_set_id,
            "timeframe": timeframe,
            "feature_column_list": feature_column_list,
            "anchor_convention": anchor_convention,
            "window_type": window_type,
            "max_lookback_bars": max_lookback_bars,
            "warmup_policy": warmup_policy,
            "null_policy": null_policy,
            "missing_input_policy": missing_input_policy,
            "source_observation_count": source_observation_count,
            "emitted_row_count": emitted_row_count,
            "excluded_row_count_total": excluded_row_count_total,
            "excluded_row_count_by_reason": excluded_row_count_by_reason,
            "null_count_by_feature": null_count_by_feature,
            "rows": semantic_row_payloads,
        }
    )
    manifest["feature_set_id"] = build_feature_set_id(manifest["content_hash"])

    stored_rows = [
        {
            "feature_set_id": manifest["feature_set_id"],
            **row_payload,
        }
        for row_payload in semantic_row_payloads
    ]

    artifact_dir = get_feature_store_artifact_root(db_path) / "feature_sets" / manifest["content_hash"]
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    rows_path = artifact_dir / "rows.jsonl"

    if not manifest_path.exists():
        _write_json(manifest_path, manifest)
    else:
        manifest = _read_json(manifest_path)

    if not rows_path.exists():
        _write_jsonl(rows_path, stored_rows)
    else:
        stored_rows = _read_jsonl(rows_path)

    return {
        "manifest": manifest,
        "feature_set_id": manifest["feature_set_id"],
        "content_hash": manifest["content_hash"],
        "artifact_dir": str(artifact_dir),
        "manifest_path": str(manifest_path),
        "rows_path": str(rows_path),
        "stored_rows": stored_rows,
    }


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line:
            rows.append(json.loads(line))
    return rows


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "get_feature_set_manifest",
    "get_feature_set_summary",
    "get_feature_store_artifact_root",
    "list_feature_set_artifact_rows",
    "write_feature_set_artifact",
]
