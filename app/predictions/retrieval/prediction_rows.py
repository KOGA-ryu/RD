from __future__ import annotations

from app.db.connection import get_connection
from app.predictions.artifact_models import PredictionRow
from app.predictions.artifacts import get_prediction_artifact_summary, get_prediction_run_summary
from app.predictions.ids import _validate_prefixed_id


def get_prediction_run(db_path: str, prediction_run_id: str):
    _validate_prefixed_id(prediction_run_id, "prun_", "prediction_run_id")
    try:
        return get_prediction_run_summary(db_path, prediction_run_id)
    except FileNotFoundError:
        return None


def get_prediction_artifact(db_path: str, prediction_artifact_id: str):
    _validate_prefixed_id(prediction_artifact_id, "part_", "prediction_artifact_id")
    try:
        return get_prediction_artifact_summary(db_path, prediction_artifact_id)
    except FileNotFoundError:
        return None


def get_prediction_row(
    db_path: str,
    prediction_artifact_id: str,
    observation_id: str,
    fold_id: str,
    split_name: str,
) -> PredictionRow | None:
    _validate_prefixed_id(prediction_artifact_id, "part_", "prediction_artifact_id")
    if not observation_id.startswith("obs_"):
        raise ValueError("observation_id is required")
    if not fold_id.strip():
        raise ValueError("fold_id is required")
    if not split_name.strip():
        raise ValueError("split_name is required")
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                prediction_artifact_id,
                prediction_run_id,
                model_artifact_id,
                training_run_id,
                dataset_build_id,
                observation_id,
                fold_id,
                split_name,
                source_fold_id,
                source_training_run_id,
                source_prediction_artifact_id,
                ticker,
                timeframe,
                as_of_ts,
                decision_ts,
                prediction_available_ts,
                pred__forward_return_5,
                pred__forward_return_20,
                pred__action_hold_monthly_return,
                rank__momentum_score,
                regime__benchmark_trend_gate
            FROM prediction_rows
            WHERE prediction_artifact_id = ? AND observation_id = ? AND fold_id = ? AND split_name = ?
            """,
            (prediction_artifact_id, observation_id, fold_id, split_name),
        ).fetchone()
    return None if row is None else PredictionRow(**dict(row))


def get_prediction_rows(
    db_path: str,
    prediction_artifact_id: str,
    fold_id: str,
    split_name: str,
    *,
    start_ts: str | None = None,
    end_ts: str | None = None,
    limit: int | None = None,
) -> list[PredictionRow]:
    _validate_prefixed_id(prediction_artifact_id, "part_", "prediction_artifact_id")
    if not fold_id.strip():
        raise ValueError("fold_id is required")
    if not split_name.strip():
        raise ValueError("split_name is required")
    query = """
    SELECT
        prediction_artifact_id,
        prediction_run_id,
        model_artifact_id,
        training_run_id,
        dataset_build_id,
        observation_id,
        fold_id,
        split_name,
        source_fold_id,
        source_training_run_id,
        source_prediction_artifact_id,
        ticker,
        timeframe,
        as_of_ts,
        decision_ts,
        prediction_available_ts,
        pred__forward_return_5,
        pred__forward_return_20,
        pred__action_hold_monthly_return,
        rank__momentum_score,
        regime__benchmark_trend_gate
    FROM prediction_rows
    WHERE prediction_artifact_id = ? AND fold_id = ? AND split_name = ?
    """
    params: list[object] = [prediction_artifact_id, fold_id, split_name]
    if start_ts is not None:
        query += " AND decision_ts >= ?"
        params.append(start_ts)
    if end_ts is not None:
        query += " AND decision_ts <= ?"
        params.append(end_ts)
    query += " ORDER BY decision_ts ASC, ticker ASC, observation_id ASC"
    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be > 0")
        query += " LIMIT ?"
        params.append(limit)
    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
    return [PredictionRow(**dict(row)) for row in rows]


def list_prediction_runs_for_model_artifact(
    db_path: str,
    model_artifact_id: str,
    *,
    limit: int | None = None,
):
    _validate_prefixed_id(model_artifact_id, "mart_", "model_artifact_id")
    query = """
    SELECT prediction_run_id
    FROM prediction_runs
    WHERE model_artifact_id = ?
    ORDER BY run_completed_at DESC, prediction_run_id DESC
    """
    params: list[object] = [model_artifact_id]
    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be > 0")
        query += " LIMIT ?"
        params.append(limit)
    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
    return [get_prediction_run_summary(db_path, row["prediction_run_id"]) for row in rows]


def list_prediction_runs_for_prediction_spec(
    db_path: str,
    prediction_spec_id: str,
    *,
    limit: int | None = None,
):
    _validate_prefixed_id(prediction_spec_id, "pspec_", "prediction_spec_id")
    query = """
    SELECT prediction_run_id
    FROM prediction_runs
    WHERE prediction_spec_id = ?
    ORDER BY run_completed_at DESC, prediction_run_id DESC
    """
    params: list[object] = [prediction_spec_id]
    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be > 0")
        query += " LIMIT ?"
        params.append(limit)
    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
    return [get_prediction_run_summary(db_path, row["prediction_run_id"]) for row in rows]


__all__ = [
    "get_prediction_artifact",
    "get_prediction_row",
    "get_prediction_rows",
    "get_prediction_run",
    "list_prediction_runs_for_model_artifact",
    "list_prediction_runs_for_prediction_spec",
]
