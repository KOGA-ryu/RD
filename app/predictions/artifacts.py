from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.market_data.ids import sha256_json
from app.predictions.artifact_models import PredictionArtifactSummary, PredictionRow, PredictionRunSummary
from app.predictions.ids import build_prediction_artifact_id
from app.predictions.prediction_spec import get_prediction_spec


def get_prediction_artifact_root(db_path: str) -> Path:
    return Path(db_path).resolve().parent / "prediction_artifacts"


def get_prediction_run_manifest(db_path: str, prediction_run_id: str) -> dict[str, Any]:
    return _read_json(get_prediction_artifact_root(db_path) / "prediction_runs" / prediction_run_id / "manifest.json")


def get_prediction_artifact_manifest(db_path: str, prediction_artifact_id: str) -> dict[str, Any]:
    return _read_json(get_prediction_artifact_root(db_path) / "prediction_artifacts" / prediction_artifact_id / "manifest.json")


def get_prediction_run_summary(db_path: str, prediction_run_id: str) -> PredictionRunSummary:
    manifest = get_prediction_run_manifest(db_path, prediction_run_id)
    prediction_spec = get_prediction_spec(manifest["prediction_spec_id"])
    return PredictionRunSummary(
        prediction_run_id=manifest["prediction_run_id"],
        model_artifact_id=manifest["model_artifact_id"],
        dataset_build_id=manifest["dataset_build_id"],
        prediction_spec_id=manifest["prediction_spec_id"],
        prediction_spec=prediction_spec,
        selected_fold_list=tuple(manifest["selected_fold_list"]),
        selected_split_list=tuple(manifest["selected_split_list"]),
        feature_column_list=tuple(manifest["feature_column_list"]),
        output_column_list=tuple(manifest["output_column_list"]),
        row_count_by_fold_and_split=manifest["row_count_by_fold_and_split"],
        excluded_membership_count_total=manifest["excluded_membership_count_total"],
        excluded_membership_count_by_reason=manifest["excluded_membership_count_by_reason"],
        prediction_artifact_ids=tuple(manifest["prediction_artifact_ids"]),
        content_hash=manifest["content_hash"],
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
        run_started_at=manifest["run_started_at"],
        run_completed_at=manifest["run_completed_at"],
    )


def get_prediction_artifact_summary(db_path: str, prediction_artifact_id: str) -> PredictionArtifactSummary:
    manifest = get_prediction_artifact_manifest(db_path, prediction_artifact_id)
    prediction_spec = get_prediction_spec(manifest["prediction_spec_id"])
    return PredictionArtifactSummary(
        prediction_artifact_id=manifest["prediction_artifact_id"],
        prediction_run_id=manifest["prediction_run_id"],
        model_artifact_id=manifest["model_artifact_id"],
        training_run_id=manifest["training_run_id"],
        dataset_build_id=manifest["dataset_build_id"],
        prediction_spec_id=manifest["prediction_spec_id"],
        prediction_spec=prediction_spec,
        model_role=manifest["model_role"],
        input_membership_selector=manifest["input_membership_selector"],
        feature_column_list=tuple(manifest["feature_column_list"]),
        output_column_list=tuple(manifest["output_column_list"]),
        class_ordering=manifest["class_ordering"],
        missing_input_policy=manifest["missing_input_policy"],
        deployability_policy=manifest["deployability_policy"],
        determinism_mode=manifest["determinism_mode"],
        row_count_total=manifest["row_count_total"],
        row_count_by_fold_and_split=manifest["row_count_by_fold_and_split"],
        excluded_membership_count_total=manifest["excluded_membership_count_total"],
        excluded_membership_count_by_reason=manifest["excluded_membership_count_by_reason"],
        content_hash=manifest["content_hash"],
        created_at=manifest["created_at"],
    )


def list_prediction_artifact_rows(db_path: str, prediction_artifact_id: str) -> list[PredictionRow]:
    return [
        PredictionRow(
            prediction_artifact_id=row["prediction_artifact_id"],
            prediction_run_id=row["prediction_run_id"],
            model_artifact_id=row["model_artifact_id"],
            training_run_id=row["training_run_id"],
            dataset_build_id=row["dataset_build_id"],
            observation_id=row["observation_id"],
            fold_id=row["fold_id"],
            split_name=row["split_name"],
            ticker=row["ticker"],
            timeframe=row["timeframe"],
            as_of_ts=row["as_of_ts"],
            prediction_available_ts=row["prediction_available_ts"],
            pred__forward_return_5=float(row["pred__forward_return_5"]),
        )
        for row in _read_jsonl(
            get_prediction_artifact_root(db_path)
            / "prediction_artifacts"
            / prediction_artifact_id
            / "rows.jsonl"
        )
    ]


def build_prediction_artifact_content_hash(
    *,
    model_artifact_id: str,
    training_run_id: str,
    dataset_build_id: str,
    prediction_spec_id: str,
    model_role: str,
    input_membership_selector: dict[str, object],
    feature_column_list: list[str],
    output_column_list: list[str],
    class_ordering: str | None,
    missing_input_policy: str,
    deployability_policy: str,
    determinism_mode: str,
    row_count_total: int,
    row_count_by_fold_and_split: dict[str, dict[str, int]],
    excluded_membership_count_total: int,
    excluded_membership_count_by_reason: dict[str, int],
    semantic_row_payloads: list[dict[str, object]],
) -> str:
    return sha256_json(
        {
            "model_artifact_id": model_artifact_id,
            "training_run_id": training_run_id,
            "dataset_build_id": dataset_build_id,
            "prediction_spec_id": prediction_spec_id,
            "model_role": model_role,
            "input_membership_selector": input_membership_selector,
            "feature_column_list": feature_column_list,
            "output_column_list": output_column_list,
            "class_ordering": class_ordering,
            "missing_input_policy": missing_input_policy,
            "deployability_policy": deployability_policy,
            "determinism_mode": determinism_mode,
            "row_count_total": row_count_total,
            "row_count_by_fold_and_split": row_count_by_fold_and_split,
            "excluded_membership_count_total": excluded_membership_count_total,
            "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
            "rows": semantic_row_payloads,
        }
    )


def build_prediction_run_content_hash(
    *,
    model_artifact_id: str,
    dataset_build_id: str,
    prediction_spec_id: str,
    selected_fold_list: list[str],
    selected_split_list: list[str],
    feature_column_list: list[str],
    output_column_list: list[str],
    row_count_by_fold_and_split: dict[str, dict[str, int]],
    excluded_membership_count_total: int,
    excluded_membership_count_by_reason: dict[str, int],
    prediction_artifact_content_hashes: list[str],
) -> str:
    return sha256_json(
        {
            "model_artifact_id": model_artifact_id,
            "dataset_build_id": dataset_build_id,
            "prediction_spec_id": prediction_spec_id,
            "selected_fold_list": selected_fold_list,
            "selected_split_list": selected_split_list,
            "feature_column_list": feature_column_list,
            "output_column_list": output_column_list,
            "row_count_by_fold_and_split": row_count_by_fold_and_split,
            "excluded_membership_count_total": excluded_membership_count_total,
            "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
            "prediction_artifact_content_hashes": prediction_artifact_content_hashes,
        }
    )


def write_prediction_artifact(
    *,
    db_path: str,
    prediction_run_id: str,
    model_artifact_id: str,
    training_run_id: str,
    dataset_build_id: str,
    prediction_spec_id: str,
    prediction_spec_version: str,
    model_role: str,
    input_membership_selector: dict[str, object],
    feature_column_list: list[str],
    output_column_list: list[str],
    class_ordering: str | None,
    missing_input_policy: str,
    deployability_policy: str,
    determinism_mode: str,
    excluded_membership_count_total: int,
    excluded_membership_count_by_reason: dict[str, int],
    semantic_row_payloads: list[dict[str, object]],
) -> dict[str, Any]:
    created_at = _utc_now()
    row_count_total = len(semantic_row_payloads)
    row_count_by_fold_and_split = _build_row_count_by_fold_and_split(semantic_row_payloads)
    content_hash = build_prediction_artifact_content_hash(
        model_artifact_id=model_artifact_id,
        training_run_id=training_run_id,
        dataset_build_id=dataset_build_id,
        prediction_spec_id=prediction_spec_id,
        model_role=model_role,
        input_membership_selector=input_membership_selector,
        feature_column_list=feature_column_list,
        output_column_list=output_column_list,
        class_ordering=class_ordering,
        missing_input_policy=missing_input_policy,
        deployability_policy=deployability_policy,
        determinism_mode=determinism_mode,
        row_count_total=row_count_total,
        row_count_by_fold_and_split=row_count_by_fold_and_split,
        excluded_membership_count_total=excluded_membership_count_total,
        excluded_membership_count_by_reason=excluded_membership_count_by_reason,
        semantic_row_payloads=semantic_row_payloads,
    )
    prediction_artifact_id = build_prediction_artifact_id(
        prediction_run_id=prediction_run_id,
        content_hash=content_hash,
    )
    manifest = {
        "artifact_type": "prediction_artifact",
        "prediction_artifact_id": prediction_artifact_id,
        "prediction_run_id": prediction_run_id,
        "model_artifact_id": model_artifact_id,
        "training_run_id": training_run_id,
        "dataset_build_id": dataset_build_id,
        "prediction_spec_id": prediction_spec_id,
        "prediction_spec_version": prediction_spec_version,
        "model_role": model_role,
        "input_membership_selector": input_membership_selector,
        "feature_column_list": feature_column_list,
        "output_column_list": output_column_list,
        "class_ordering": class_ordering,
        "missing_input_policy": missing_input_policy,
        "deployability_policy": deployability_policy,
        "determinism_mode": determinism_mode,
        "row_count_total": row_count_total,
        "row_count_by_fold_and_split": row_count_by_fold_and_split,
        "excluded_membership_count_total": excluded_membership_count_total,
        "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
        "content_hash": content_hash,
        "created_at": created_at,
    }
    stored_rows = [
        {
            "prediction_artifact_id": prediction_artifact_id,
            "prediction_run_id": prediction_run_id,
            **row_payload,
        }
        for row_payload in semantic_row_payloads
    ]
    artifact_dir = get_prediction_artifact_root(db_path) / "prediction_artifacts" / prediction_artifact_id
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
        "prediction_artifact_id": manifest["prediction_artifact_id"],
        "content_hash": manifest["content_hash"],
        "manifest_path": str(manifest_path),
        "rows_path": str(rows_path),
        "stored_rows": stored_rows,
    }


def write_prediction_run_artifact(
    *,
    db_path: str,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    artifact_dir = get_prediction_artifact_root(db_path) / "prediction_runs" / manifest["prediction_run_id"]
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    if not manifest_path.exists():
        _write_json(manifest_path, manifest)
    else:
        manifest = _read_json(manifest_path)
    return {
        "manifest": manifest,
        "manifest_path": str(manifest_path),
    }


def _build_row_count_by_fold_and_split(rows: list[dict[str, object]]) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    for row in rows:
        fold_counts = counts.setdefault(str(row["fold_id"]), {})
        split_name = str(row["split_name"])
        fold_counts[split_name] = fold_counts.get(split_name, 0) + 1
    return counts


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
    "build_prediction_artifact_content_hash",
    "build_prediction_run_content_hash",
    "get_prediction_artifact_manifest",
    "get_prediction_artifact_root",
    "get_prediction_artifact_summary",
    "get_prediction_run_manifest",
    "get_prediction_run_summary",
    "list_prediction_artifact_rows",
    "write_prediction_artifact",
    "write_prediction_run_artifact",
]

