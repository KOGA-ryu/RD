from __future__ import annotations

import json

from app.db.connection import get_connection
from app.training.artifact_models import ModelArtifactSummary, TrainingDiagnostics, TrainingMetric, TrainingRunSummary
from app.training.artifacts import get_model_artifact_summary, get_training_run_diagnostics, get_training_run_summary


def get_training_run(db_path: str, training_run_id: str) -> TrainingRunSummary | None:
    _validate_training_run_id(training_run_id)
    try:
        return get_training_run_summary(db_path, training_run_id)
    except FileNotFoundError:
        return None


def get_training_run_metrics(
    db_path: str,
    training_run_id: str,
    *,
    fold_id: str | None = None,
    split_name: str | None = None,
) -> list[TrainingMetric]:
    _validate_training_run_id(training_run_id)
    query = """
    SELECT training_run_id, fold_id, split_name, metric_name, metric_value
    FROM training_metrics
    WHERE training_run_id = ?
    """
    params: list[object] = [training_run_id]
    if fold_id is not None:
        if not fold_id.strip():
            raise ValueError("fold_id is required")
        query += " AND fold_id = ?"
        params.append(fold_id)
    if split_name is not None:
        if not split_name.strip():
            raise ValueError("split_name is required")
        query += " AND split_name = ?"
        params.append(split_name)
    query += " ORDER BY fold_id ASC, split_name ASC, metric_name ASC"
    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
    return [TrainingMetric(**dict(row)) for row in rows]


def get_training_run_diagnostics_summary(db_path: str, training_run_id: str) -> TrainingDiagnostics | None:
    _validate_training_run_id(training_run_id)
    payload = get_training_run_diagnostics(db_path, training_run_id)
    if payload is None:
        return None
    return TrainingDiagnostics(training_run_id=training_run_id, payload=payload)


def get_model_artifact(db_path: str, model_artifact_id: str) -> ModelArtifactSummary | None:
    _validate_model_artifact_id(model_artifact_id)
    try:
        return get_model_artifact_summary(db_path, model_artifact_id)
    except FileNotFoundError:
        return None


def list_model_artifacts_for_training_run(db_path: str, training_run_id: str) -> list[ModelArtifactSummary]:
    _validate_training_run_id(training_run_id)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT model_artifact_id
            FROM model_artifacts
            WHERE training_run_id = ?
            ORDER BY created_at ASC, model_artifact_id ASC
            """,
            (training_run_id,),
        ).fetchall()
    return [get_model_artifact_summary(db_path, row["model_artifact_id"]) for row in rows]


def list_training_runs_for_dataset_build(
    db_path: str,
    dataset_build_id: str,
    *,
    limit: int | None = None,
) -> list[TrainingRunSummary]:
    if not isinstance(dataset_build_id, str) or not dataset_build_id.startswith("dbld_"):
        raise ValueError("dataset_build_id is required")
    query = """
    SELECT training_run_id
    FROM training_runs
    WHERE dataset_build_id = ?
    ORDER BY run_completed_at DESC, training_run_id DESC
    """
    params: list[object] = [dataset_build_id]
    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be > 0")
        query += " LIMIT ?"
        params.append(limit)
    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
    return [get_training_run_summary(db_path, row["training_run_id"]) for row in rows]


def list_training_runs_for_training_spec(
    db_path: str,
    training_spec_id: str,
    *,
    limit: int | None = None,
) -> list[TrainingRunSummary]:
    if not isinstance(training_spec_id, str) or not training_spec_id.startswith("tspec_"):
        raise ValueError("training_spec_id is required")
    query = """
    SELECT training_run_id
    FROM training_runs
    WHERE training_spec_id = ?
    ORDER BY run_completed_at DESC, training_run_id DESC
    """
    params: list[object] = [training_spec_id]
    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be > 0")
        query += " LIMIT ?"
        params.append(limit)
    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
    return [get_training_run_summary(db_path, row["training_run_id"]) for row in rows]


def _validate_training_run_id(training_run_id: str) -> None:
    if not isinstance(training_run_id, str) or not training_run_id.startswith("trun_"):
        raise ValueError("training_run_id is required")


def _validate_model_artifact_id(model_artifact_id: str) -> None:
    if not isinstance(model_artifact_id, str) or not model_artifact_id.startswith("mart_"):
        raise ValueError("model_artifact_id is required")


__all__ = [
    "get_model_artifact",
    "get_training_run",
    "get_training_run_diagnostics_summary",
    "get_training_run_metrics",
    "list_model_artifacts_for_training_run",
    "list_training_runs_for_dataset_build",
    "list_training_runs_for_training_spec",
]
