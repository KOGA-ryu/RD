from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.artifact_paths import get_artifact_root
from app.hash_utils import sha256_json
from app.training.artifact_models import ModelArtifactSummary, TrainingRunSummary
from app.training.training_spec import get_training_spec


def get_training_artifact_root(db_path: str) -> Path:
    return get_artifact_root(db_path, "training_artifacts")


def get_training_run_manifest(db_path: str, training_run_id: str) -> dict[str, Any]:
    return _read_json(get_training_artifact_root(db_path) / "training_runs" / training_run_id / "manifest.json")


def get_training_run_diagnostics(db_path: str, training_run_id: str) -> dict[str, Any] | None:
    diagnostics_path = get_training_artifact_root(db_path) / "training_runs" / training_run_id / "diagnostics.json"
    if not diagnostics_path.exists():
        return None
    return _read_json(diagnostics_path)


def get_model_artifact_manifest(db_path: str, model_artifact_id: str) -> dict[str, Any]:
    return _read_json(get_training_artifact_root(db_path) / "model_artifacts" / model_artifact_id / "manifest.json")


def get_training_run_summary(db_path: str, training_run_id: str) -> TrainingRunSummary:
    manifest = get_training_run_manifest(db_path, training_run_id)
    training_spec = get_training_spec(manifest["training_spec_id"])
    return TrainingRunSummary(
        training_run_id=manifest["training_run_id"],
        dataset_build_id=manifest["dataset_build_id"],
        training_spec_id=manifest["training_spec_id"],
        training_spec=training_spec,
        executed_fold_list=tuple(manifest["executed_fold_list"]),
        target_column_list=tuple(manifest["target_column_list"]),
        feature_column_list=tuple(manifest["feature_column_list"]),
        algorithm_family=manifest["algorithm_family"],
        implementation_library=manifest["implementation_library"],
        implementation_version=manifest["implementation_version"],
        fold_execution_mode=manifest["fold_execution_mode"],
        refit_policy=manifest["refit_policy"],
        random_seed_policy=manifest["random_seed_policy"],
        determinism_mode=manifest["determinism_mode"],
        train_transform_chain=tuple(manifest["train_transform_chain"]),
        selection_metric=manifest["selection_metric"],
        metric_list=tuple(manifest["metric_list"]),
        row_count_by_fold_and_split=manifest["row_count_by_fold_and_split"],
        dropped_row_count_by_fold_and_reason=manifest["dropped_row_count_by_fold_and_reason"],
        model_artifact_ids=tuple(manifest["model_artifact_ids"]),
        content_hash=manifest["content_hash"],
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
        hardware_profile=manifest["hardware_profile"],
        run_started_at=manifest["run_started_at"],
        run_completed_at=manifest["run_completed_at"],
    )


def get_model_artifact_summary(db_path: str, model_artifact_id: str) -> ModelArtifactSummary:
    manifest = get_model_artifact_manifest(db_path, model_artifact_id)
    return ModelArtifactSummary(
        model_artifact_id=manifest["model_artifact_id"],
        training_run_id=manifest["training_run_id"],
        dataset_build_id=manifest["dataset_build_id"],
        training_spec_id=manifest["training_spec_id"],
        fold_id=manifest["fold_id"],
        model_role=manifest["model_role"],
        artifact_format=manifest["artifact_format"],
        artifact_hash=manifest["artifact_hash"],
        target_column_list=tuple(manifest["target_column_list"]),
        feature_column_list=tuple(manifest["feature_column_list"]),
        fitted_transform_chain=tuple(manifest["fitted_transform_chain"]),
        selected_hyperparameters=manifest["selected_hyperparameters"],
        fit_split_names=tuple(manifest["fit_split_names"]),
        selection_metric_value=manifest["selection_metric_value"],
        created_at=manifest["created_at"],
    )


def write_model_artifact(
    *,
    db_path: str,
    manifest: dict[str, Any],
    model_payload: dict[str, object],
) -> dict[str, Any]:
    artifact_dir = get_training_artifact_root(db_path) / "model_artifacts" / manifest["model_artifact_id"]
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    model_path = artifact_dir / "model.json"
    if not manifest_path.exists():
        _write_json(manifest_path, manifest)
    else:
        manifest = _read_json(manifest_path)
    if not model_path.exists():
        _write_json(model_path, model_payload)
    else:
        model_payload = _read_json(model_path)
    return {
        "manifest": manifest,
        "manifest_path": str(manifest_path),
        "model_path": str(model_path),
        "model_payload": model_payload,
    }


def write_training_run_artifact(
    *,
    db_path: str,
    manifest: dict[str, Any],
    metrics_payload: list[dict[str, object]],
    diagnostics_payload: dict[str, object] | None = None,
) -> dict[str, Any]:
    artifact_dir = get_training_artifact_root(db_path) / "training_runs" / manifest["training_run_id"]
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    metrics_path = artifact_dir / "metrics.json"
    diagnostics_path = artifact_dir / "diagnostics.json"
    if not manifest_path.exists():
        _write_json(manifest_path, manifest)
    else:
        manifest = _read_json(manifest_path)
    if not metrics_path.exists():
        _write_json(metrics_path, {"metrics": metrics_payload})
    else:
        metrics_payload = _read_json(metrics_path)["metrics"]
    stored_diagnostics_payload = None
    if diagnostics_payload is not None:
        if not diagnostics_path.exists():
            _write_json(diagnostics_path, diagnostics_payload)
        stored_diagnostics_payload = _read_json(diagnostics_path)
    return {
        "manifest": manifest,
        "manifest_path": str(manifest_path),
        "metrics_path": str(metrics_path),
        "metrics_payload": metrics_payload,
        "diagnostics_path": str(diagnostics_path) if stored_diagnostics_payload is not None else None,
        "diagnostics_payload": stored_diagnostics_payload,
    }


def build_model_artifact_hash(model_payload: dict[str, object]) -> str:
    return sha256_json(model_payload)


def build_training_run_content_hash(
    *,
    dataset_build_id: str,
    training_spec_id: str,
    executed_fold_list: list[str],
    target_column_list: list[str],
    feature_column_list: list[str],
    algorithm_family: str,
    implementation_library: str,
    implementation_version: str,
    fold_execution_mode: str,
    refit_policy: str | None,
    random_seed_policy: str,
    determinism_mode: str,
    train_transform_chain: list[dict[str, object]],
    selection_metric: str,
    metric_list: list[str],
    row_count_by_fold_and_split: dict[str, dict[str, int]],
    dropped_row_count_by_fold_and_reason: dict[str, dict[str, int]],
    model_artifact_ids: list[str],
    metrics_payload: list[dict[str, object]],
    diagnostics_payload: dict[str, object] | None = None,
) -> str:
    return sha256_json(
        {
            "dataset_build_id": dataset_build_id,
            "training_spec_id": training_spec_id,
            "executed_fold_list": executed_fold_list,
            "target_column_list": target_column_list,
            "feature_column_list": feature_column_list,
            "algorithm_family": algorithm_family,
            "implementation_library": implementation_library,
            "implementation_version": implementation_version,
            "fold_execution_mode": fold_execution_mode,
            "refit_policy": refit_policy,
            "random_seed_policy": random_seed_policy,
            "determinism_mode": determinism_mode,
            "train_transform_chain": train_transform_chain,
            "selection_metric": selection_metric,
            "metric_list": metric_list,
            "row_count_by_fold_and_split": row_count_by_fold_and_split,
            "dropped_row_count_by_fold_and_reason": dropped_row_count_by_fold_and_reason,
            "model_artifact_ids": model_artifact_ids,
            "metrics": metrics_payload,
            "diagnostics": diagnostics_payload,
        }
    )


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "build_model_artifact_hash",
    "build_training_run_content_hash",
    "get_model_artifact_manifest",
    "get_model_artifact_summary",
    "get_training_artifact_root",
    "get_training_run_diagnostics",
    "get_training_run_manifest",
    "get_training_run_summary",
    "utc_now",
    "write_model_artifact",
    "write_training_run_artifact",
]
