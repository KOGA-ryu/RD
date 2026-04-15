from __future__ import annotations

from app.dataset_builder.artifact_models import DatasetFoldMembership, DatasetRow
from app.db.connection import get_connection


def get_dataset_row(
    db_path: str,
    dataset_build_id: str,
    observation_id: str,
) -> DatasetRow | None:
    _validate_dataset_build_id(dataset_build_id)
    _validate_observation_id(observation_id)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT *
            FROM dataset_primary_rows
            WHERE dataset_build_id = ? AND observation_id = ?
            """,
            (dataset_build_id, observation_id),
        ).fetchone()
    return None if row is None else _row_to_dataset_row(row)


def get_dataset_rows_for_split(
    db_path: str,
    dataset_build_id: str,
    fold_id: str,
    split_name: str,
) -> list[DatasetRow]:
    _validate_dataset_build_id(dataset_build_id)
    if not fold_id.strip():
        raise ValueError("fold_id is required")
    if not split_name.strip():
        raise ValueError("split_name is required")
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT dataset_primary_rows.*
            FROM dataset_primary_rows
            JOIN dataset_fold_memberships
              ON dataset_fold_memberships.dataset_build_id = dataset_primary_rows.dataset_build_id
             AND dataset_fold_memberships.observation_id = dataset_primary_rows.observation_id
            WHERE dataset_fold_memberships.dataset_build_id = ?
              AND dataset_fold_memberships.fold_id = ?
              AND dataset_fold_memberships.split_name = ?
            ORDER BY dataset_primary_rows.as_of_ts ASC, dataset_primary_rows.ticker ASC
            """,
            (dataset_build_id, fold_id, split_name),
        ).fetchall()
    return [_row_to_dataset_row(row) for row in rows]


def get_dataset_fold_memberships(
    db_path: str,
    dataset_build_id: str,
    *,
    observation_id: str | None = None,
    fold_id: str | None = None,
    split_name: str | None = None,
) -> list[DatasetFoldMembership]:
    _validate_dataset_build_id(dataset_build_id)
    query = """
    SELECT *
    FROM dataset_fold_memberships
    WHERE dataset_build_id = ?
    """
    params: list[object] = [dataset_build_id]
    if observation_id is not None:
        _validate_observation_id(observation_id)
        query += " AND observation_id = ?"
        params.append(observation_id)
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
    query += " ORDER BY fold_id ASC, split_name ASC, as_of_ts ASC, ticker ASC"
    with get_connection(db_path) as conn:
        rows = conn.execute(query, tuple(params)).fetchall()
    return [_row_to_membership(row) for row in rows]


def _row_to_dataset_row(row: object) -> DatasetRow:
    return DatasetRow(
        dataset_build_id=row["dataset_build_id"],
        observation_id=row["observation_id"],
        ticker=row["ticker"],
        timeframe=row["timeframe"],
        as_of_ts=row["as_of_ts"],
        label_window_start_ts=row["label_window_start_ts"],
        label_window_end_ts=row["label_window_end_ts"],
        f__close_lag_1=row["f__close_lag_1"],
        f__close_lag_5=row["f__close_lag_5"],
        f__return_1=row["f__return_1"],
        f__return_5=row["f__return_5"],
        f__rolling_mean_5=row["f__rolling_mean_5"],
        f__rolling_std_5=row["f__rolling_std_5"],
        y__forward_return_5=row["y__forward_return_5"],
        y__forward_return_20=row["y__forward_return_20"],
        y__action_hold_monthly_return=row["y__action_hold_monthly_return"],
    )


def _row_to_membership(row: object) -> DatasetFoldMembership:
    return DatasetFoldMembership(
        dataset_build_id=row["dataset_build_id"],
        observation_id=row["observation_id"],
        fold_id=row["fold_id"],
        split_name=row["split_name"],
        ticker=row["ticker"],
        timeframe=row["timeframe"],
        as_of_ts=row["as_of_ts"],
    )


def _validate_dataset_build_id(dataset_build_id: str) -> None:
    if not isinstance(dataset_build_id, str) or not dataset_build_id.startswith("dbld_"):
        raise ValueError("dataset_build_id is required")


def _validate_observation_id(observation_id: str) -> None:
    if not isinstance(observation_id, str) or not observation_id.startswith("obs_"):
        raise ValueError("observation_id is required")


__all__ = [
    "get_dataset_fold_memberships",
    "get_dataset_row",
    "get_dataset_rows_for_split",
]
