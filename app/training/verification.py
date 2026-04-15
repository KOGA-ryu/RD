from __future__ import annotations

import json
from pathlib import Path

from app.artifact_paths import get_artifact_root
from app.db.connection import get_connection
from app.hash_utils import sha256_json
from app.training.artifact_models import TrainingRunVerification
from app.training.artifacts import (
    build_model_artifact_hash,
    get_model_artifact_manifest,
    get_training_run_diagnostics,
    get_training_run_manifest,
    get_training_run_summary,
)
from app.training.ids import _validate_prefixed_id


def verify_training_run(db_path: str, training_run_id: str) -> TrainingRunVerification | None:
    _validate_prefixed_id(training_run_id, "trun_", "training_run_id")
    try:
        manifest = get_training_run_manifest(db_path, training_run_id)
    except FileNotFoundError:
        return None

    summary = get_training_run_summary(db_path, training_run_id)
    issues: list[str] = []
    metrics_payload = _read_metrics_payload(db_path, training_run_id)
    diagnostics_payload = get_training_run_diagnostics(db_path, training_run_id)
    model_artifact_manifests = [get_model_artifact_manifest(db_path, model_artifact_id) for model_artifact_id in manifest["model_artifact_ids"]]

    computed_hash = sha256_json(
        {
            "dataset_build_id": manifest["dataset_build_id"],
            "training_spec_id": manifest["training_spec_id"],
            "executed_fold_list": manifest["executed_fold_list"],
            "target_column_list": manifest["target_column_list"],
            "feature_column_list": manifest["feature_column_list"],
            "algorithm_family": manifest["algorithm_family"],
            "implementation_library": manifest["implementation_library"],
            "implementation_version": manifest["implementation_version"],
            "fold_execution_mode": manifest["fold_execution_mode"],
            "refit_policy": manifest["refit_policy"],
            "random_seed_policy": manifest["random_seed_policy"],
            "determinism_mode": manifest["determinism_mode"],
            "train_transform_chain": manifest["train_transform_chain"],
            "selection_metric": manifest["selection_metric"],
            "metric_list": manifest["metric_list"],
            "row_count_by_fold_and_split": manifest["row_count_by_fold_and_split"],
            "dropped_row_count_by_fold_and_reason": manifest["dropped_row_count_by_fold_and_reason"],
            "model_artifact_ids": manifest["model_artifact_ids"],
            "metrics": metrics_payload,
            "diagnostics": diagnostics_payload,
        }
    )
    if computed_hash != manifest["content_hash"]:
        issues.append("training_run manifest content_hash does not match computed payload hash")
    if summary.training_spec_id != manifest["training_spec_id"]:
        issues.append("training run summary training_spec_id does not match manifest")
    if tuple(sorted(summary.model_artifact_ids)) != tuple(sorted(manifest["model_artifact_ids"])):
        issues.append("training run summary model_artifact_ids do not match manifest")

    db_metrics = _list_metric_payloads_from_db(db_path, training_run_id)
    if _sorted_metric_payloads(metrics_payload) != _sorted_metric_payloads(db_metrics):
        issues.append("training run metrics payload does not match db training_metrics")
    if manifest.get("diagnostics_path") is not None and diagnostics_payload is None:
        issues.append("training run diagnostics payload is missing")

    parent_map = _get_parent_map(db_path, training_run_id)
    if parent_map.get("dataset_build_id") != manifest["dataset_build_id"]:
        issues.append("training run lineage dataset_build_id does not match manifest")
    if parent_map.get("training_spec_id") != manifest["training_spec_id"]:
        issues.append("training run lineage training_spec_id does not match manifest")

    for model_manifest in model_artifact_manifests:
        if model_manifest["training_run_id"] != training_run_id:
            issues.append("model artifact training_run_id does not match requested training run")
        model_payload = _read_model_payload(db_path, model_manifest["model_artifact_id"])
        if model_payload is None:
            issues.append("model artifact payload is missing")
            continue
        if build_model_artifact_hash(model_payload) != model_manifest["artifact_hash"]:
            issues.append("model artifact payload does not match manifest artifact_hash")
        model_parent_map = _get_parent_map(db_path, model_manifest["model_artifact_id"])
        if model_parent_map.get("training_run_id") != training_run_id:
            issues.append("model artifact lineage training_run_id does not match manifest")

    return TrainingRunVerification(training_run_id=training_run_id, ok=not issues, issues=tuple(issues))


def _read_metrics_payload(db_path: str, training_run_id: str) -> list[dict[str, object]]:
    path = (
        get_artifact_root(db_path, "training_artifacts")
        / "training_runs"
        / training_run_id
        / "metrics.json"
    )
    return json.loads(path.read_text(encoding="utf-8"))["metrics"]


def _read_model_payload(db_path: str, model_artifact_id: str) -> dict[str, object] | None:
    path = (
        get_artifact_root(db_path, "training_artifacts")
        / "model_artifacts"
        / model_artifact_id
        / "model.json"
    )
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _list_metric_payloads_from_db(db_path: str, training_run_id: str) -> list[dict[str, object]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT training_run_id, fold_id, split_name, metric_name, metric_value
            FROM training_metrics
            WHERE training_run_id = ?
            ORDER BY fold_id ASC, split_name ASC, metric_name ASC
            """,
            (training_run_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def _sorted_metric_payloads(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    return sorted(
        rows,
        key=lambda row: (
            str(row["fold_id"]),
            str(row["split_name"]),
            str(row["metric_name"]),
        ),
    )


def _get_parent_map(db_path: str, typed_id: str) -> dict[str, str]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT parent_role, parent_typed_id
            FROM parent_edges
            WHERE child_typed_id = ?
            ORDER BY parent_role ASC
            """,
            (typed_id,),
        ).fetchall()
    return {row["parent_role"]: row["parent_typed_id"] for row in rows}


__all__ = ["verify_training_run"]
