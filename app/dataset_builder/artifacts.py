from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.artifact_paths import get_artifact_root
from app.dataset_builder.artifact_models import DatasetBuildSummary, DatasetFoldMembership, DatasetRow
from app.dataset_builder.dataset_spec import get_dataset_spec
from app.dataset_builder.ids import build_dataset_build_id, dataset_build_content_hash_from_id
from app.dataset_builder.split_config import get_split_config, split_config_from_payload
from app.hash_utils import sha256_json


def get_dataset_builder_artifact_root(db_path: str) -> Path:
    return get_artifact_root(db_path, "dataset_builder_artifacts")


def get_dataset_artifact_root(db_path: str) -> Path:
    return get_dataset_builder_artifact_root(db_path)


def get_dataset_build_manifest(db_path: str, dataset_build_id: str) -> dict[str, Any]:
    content_hash = dataset_build_content_hash_from_id(dataset_build_id)
    return _read_json(get_dataset_builder_artifact_root(db_path) / "dataset_builds" / content_hash / "manifest.json")


def get_dataset_build_summary(db_path: str, dataset_build_id: str) -> DatasetBuildSummary:
    manifest = get_dataset_build_manifest(db_path, dataset_build_id)
    dataset_spec = get_dataset_spec(manifest["dataset_spec_id"])
    split_config = (
        split_config_from_payload(manifest["split_config"], version=manifest["split_config_version"])
        if "split_config" in manifest
        else get_split_config(manifest["split_config_id"])
    )
    return DatasetBuildSummary(
        dataset_build_id=manifest["dataset_build_id"],
        dataset_spec_id=manifest["dataset_spec_id"],
        dataset_spec=dataset_spec,
        split_config_id=manifest["split_config_id"],
        split_config=split_config,
        feature_set_id=manifest["feature_set_id"],
        label_set_id=manifest["label_set_id"],
        market_data_parent_id=manifest.get("market_data_parent_id", manifest["canonical_bar_set_id"]),
        canonical_bar_set_id=manifest.get("canonical_bar_set_id"),
        timeframe=manifest["timeframe"],
        feature_column_list=tuple(manifest["feature_column_list"]),
        label_column_list=tuple(manifest["label_column_list"]),
        row_count_total=manifest["row_count_total"],
        membership_count_total=manifest["membership_count_total"],
        excluded_row_count_total=manifest["excluded_row_count_total"],
        excluded_row_count_by_reason=manifest["excluded_row_count_by_reason"],
        excluded_membership_count_total=manifest["excluded_membership_count_total"],
        excluded_membership_count_by_reason=manifest["excluded_membership_count_by_reason"],
        membership_count_by_fold_and_split=manifest["membership_count_by_fold_and_split"],
        content_hash=manifest["content_hash"],
    )


def list_dataset_build_primary_rows(db_path: str, dataset_build_id: str) -> list[DatasetRow]:
    return [
        DatasetRow(
            dataset_build_id=row["dataset_build_id"],
            observation_id=row["observation_id"],
            ticker=row["ticker"],
            timeframe=row["timeframe"],
            as_of_ts=row["as_of_ts"],
            label_window_start_ts=row["label_window_start_ts"],
            label_window_end_ts=row["label_window_end_ts"],
            f__close_lag_1=float(row["f__close_lag_1"]),
            f__close_lag_5=float(row["f__close_lag_5"]),
            f__return_1=float(row["f__return_1"]),
            f__return_5=float(row["f__return_5"]),
            f__rolling_mean_5=float(row["f__rolling_mean_5"]),
            f__rolling_std_5=float(row["f__rolling_std_5"]),
            y__forward_return_5=(
                None if row.get("y__forward_return_5") is None else float(row["y__forward_return_5"])
            ),
            y__forward_return_20=(
                None if row.get("y__forward_return_20") is None else float(row["y__forward_return_20"])
            ),
            y__action_hold_monthly_return=(
                None
                if row.get("y__action_hold_monthly_return") is None
                else float(row["y__action_hold_monthly_return"])
            ),
        )
        for row in _list_dataset_build_primary_row_payloads(db_path, dataset_build_id)
    ]


def list_dataset_build_fold_memberships(db_path: str, dataset_build_id: str) -> list[DatasetFoldMembership]:
    return [
        DatasetFoldMembership(
            dataset_build_id=row["dataset_build_id"],
            observation_id=row["observation_id"],
            fold_id=row["fold_id"],
            split_name=row["split_name"],
            ticker=row["ticker"],
            timeframe=row["timeframe"],
            as_of_ts=row["as_of_ts"],
        )
        for row in _list_dataset_build_membership_payloads(db_path, dataset_build_id)
    ]


def _list_dataset_build_primary_row_payloads(db_path: str, dataset_build_id: str) -> list[dict[str, Any]]:
    content_hash = dataset_build_content_hash_from_id(dataset_build_id)
    rows_path = get_dataset_builder_artifact_root(db_path) / "dataset_builds" / content_hash / "primary_rows.jsonl"
    return _read_jsonl(rows_path)


def _list_dataset_build_membership_payloads(db_path: str, dataset_build_id: str) -> list[dict[str, Any]]:
    content_hash = dataset_build_content_hash_from_id(dataset_build_id)
    rows_path = get_dataset_builder_artifact_root(db_path) / "dataset_builds" / content_hash / "fold_memberships.jsonl"
    return _read_jsonl(rows_path)


def write_dataset_build_artifact(
    *,
    db_path: str,
    dataset_spec_id: str,
    dataset_spec_version: str,
    split_config_id: str,
    split_config_version: str,
    split_config: dict[str, object],
    feature_set_id: str,
    label_set_id: str,
    market_data_parent_id: str,
    canonical_bar_set_id: str | None,
    timeframe: str,
    feature_column_list: list[str],
    label_column_list: list[str],
    null_policy: str,
    row_eligibility_policy: str,
    row_count_total: int,
    membership_count_total: int,
    membership_count_by_fold_and_split: dict[str, dict[str, int]],
    excluded_row_count_total: int,
    excluded_row_count_by_reason: dict[str, int],
    excluded_membership_count_total: int,
    excluded_membership_count_by_reason: dict[str, int],
    primary_row_payloads: list[dict[str, object]],
    fold_membership_payloads: list[dict[str, object]],
) -> dict[str, Any]:
    created_at = _utc_now()
    manifest = {
        "artifact_type": "dataset_build",
        "dataset_spec_id": dataset_spec_id,
        "dataset_spec_version": dataset_spec_version,
        "split_config_id": split_config_id,
        "split_config_version": split_config_version,
        "split_config": split_config,
        "feature_set_id": feature_set_id,
        "label_set_id": label_set_id,
        "market_data_parent_id": market_data_parent_id,
        "canonical_bar_set_id": canonical_bar_set_id,
        "timeframe": timeframe,
        "feature_column_list": feature_column_list,
        "label_column_list": label_column_list,
        "null_policy": null_policy,
        "row_eligibility_policy": row_eligibility_policy,
        "row_count_total": row_count_total,
        "membership_count_total": membership_count_total,
        "membership_count_by_fold_and_split": membership_count_by_fold_and_split,
        "excluded_row_count_total": excluded_row_count_total,
        "excluded_row_count_by_reason": excluded_row_count_by_reason,
        "excluded_membership_count_total": excluded_membership_count_total,
        "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
        "created_at": created_at,
        "code_version": None,
        "environment_reference": None,
        "build_started_at": created_at,
        "build_completed_at": created_at,
    }
    manifest["content_hash"] = sha256_json(
        {
            "artifact_type": manifest["artifact_type"],
            "dataset_spec_id": dataset_spec_id,
            "split_config_id": split_config_id,
            "feature_set_id": feature_set_id,
            "label_set_id": label_set_id,
            "market_data_parent_id": market_data_parent_id,
            "canonical_bar_set_id": canonical_bar_set_id,
            "timeframe": timeframe,
            "feature_column_list": feature_column_list,
            "label_column_list": label_column_list,
            "null_policy": null_policy,
            "row_eligibility_policy": row_eligibility_policy,
            "row_count_total": row_count_total,
            "membership_count_total": membership_count_total,
            "membership_count_by_fold_and_split": membership_count_by_fold_and_split,
            "excluded_row_count_total": excluded_row_count_total,
            "excluded_row_count_by_reason": excluded_row_count_by_reason,
            "excluded_membership_count_total": excluded_membership_count_total,
            "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
            "primary_rows": [_semantic_primary_row_payload(row) for row in primary_row_payloads],
            "fold_memberships": [_semantic_fold_membership_payload(row) for row in fold_membership_payloads],
        }
    )
    manifest["dataset_build_id"] = build_dataset_build_id(manifest["content_hash"])

    stored_primary_rows = [
        {
            "dataset_build_id": manifest["dataset_build_id"],
            **row,
        }
        for row in primary_row_payloads
    ]
    stored_fold_memberships = [
        {
            "dataset_build_id": manifest["dataset_build_id"],
            **row,
        }
        for row in fold_membership_payloads
    ]

    artifact_dir = get_dataset_builder_artifact_root(db_path) / "dataset_builds" / manifest["content_hash"]
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    primary_rows_path = artifact_dir / "primary_rows.jsonl"
    fold_memberships_path = artifact_dir / "fold_memberships.jsonl"

    if not manifest_path.exists():
        _write_json(manifest_path, manifest)
    else:
        manifest = _read_json(manifest_path)

    if not primary_rows_path.exists():
        _write_jsonl(primary_rows_path, stored_primary_rows)
    else:
        stored_primary_rows = _read_jsonl(primary_rows_path)

    if not fold_memberships_path.exists():
        _write_jsonl(fold_memberships_path, stored_fold_memberships)
    else:
        stored_fold_memberships = _read_jsonl(fold_memberships_path)

    return {
        "manifest": manifest,
        "dataset_build_id": manifest["dataset_build_id"],
        "content_hash": manifest["content_hash"],
        "artifact_dir": str(artifact_dir),
        "manifest_path": str(manifest_path),
        "primary_rows_path": str(primary_rows_path),
        "fold_memberships_path": str(fold_memberships_path),
        "stored_primary_rows": stored_primary_rows,
        "stored_fold_memberships": stored_fold_memberships,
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


def _semantic_primary_row_payload(row: dict[str, object]) -> dict[str, object]:
    return {
        key: value
        for key, value in row.items()
        if key not in {"dataset_build_id", "observation_id"}
    }


def _semantic_fold_membership_payload(row: dict[str, object]) -> dict[str, object]:
    return {
        key: value
        for key, value in row.items()
        if key not in {"dataset_build_id", "observation_id"}
    }


__all__ = [
    "get_dataset_artifact_root",
    "get_dataset_build_manifest",
    "get_dataset_build_summary",
    "get_dataset_builder_artifact_root",
    "list_dataset_build_fold_memberships",
    "list_dataset_build_primary_rows",
    "write_dataset_build_artifact",
]
