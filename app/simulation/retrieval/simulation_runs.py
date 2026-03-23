from __future__ import annotations

from app.db.connection import get_connection
from app.simulation.artifact_models import (
    SimulationDecisionRow,
    SimulationFillRow,
    SimulationPositionRow,
    SimulationSummaryMetric,
)
from app.simulation.artifacts import get_simulation_run_summary
from app.simulation.ids import _validate_prefixed_id


def get_simulation_run(db_path: str, simulation_run_id: str):
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT simulation_run_id FROM simulation_runs WHERE simulation_run_id = ?",
            (simulation_run_id,),
        ).fetchone()
    if row is None:
        return None
    return get_simulation_run_summary(db_path, simulation_run_id)


def get_simulation_summary_metrics(db_path: str, simulation_run_id: str) -> list[SimulationSummaryMetric]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT simulation_run_id, metric_name, metric_value
            FROM simulation_summary_metrics
            WHERE simulation_run_id = ?
            ORDER BY metric_name ASC
            """,
            (simulation_run_id,),
        ).fetchall()
    return [SimulationSummaryMetric(**dict(row)) for row in rows]


def get_simulation_decision_rows(
    db_path: str,
    simulation_run_id: str,
    *,
    fold_id: str | None = None,
    split_name: str | None = None,
) -> list[SimulationDecisionRow]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    query = """
    SELECT
        simulation_run_id,
        decision_id,
        origin_type,
        origin_observation_id,
        origin_fold_id,
        origin_split_name,
        ticker,
        timeframe,
        decision_ts,
        first_actionable_ts,
        intended_side,
        intended_quantity,
        suppression_reason
    FROM simulation_decision_rows
    WHERE simulation_run_id = ?
    """
    params: list[object] = [simulation_run_id]
    if fold_id is not None:
        query += " AND origin_fold_id = ?"
        params.append(fold_id)
    if split_name is not None:
        query += " AND origin_split_name = ?"
        params.append(split_name)
    query += " ORDER BY decision_ts ASC, decision_id ASC"
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [SimulationDecisionRow(**dict(row)) for row in rows]


def get_simulation_fill_rows(
    db_path: str,
    simulation_run_id: str,
    *,
    fold_id: str | None = None,
    split_name: str | None = None,
) -> list[SimulationFillRow]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    query = """
    SELECT
        simulation_run_id,
        fill_id,
        order_id,
        decision_id,
        origin_type,
        origin_observation_id,
        origin_fold_id,
        origin_split_name,
        ticker,
        timeframe,
        fill_ts,
        side,
        fill_price,
        fill_quantity,
        fill_notional
    FROM simulation_fill_rows
    WHERE simulation_run_id = ?
    """
    params: list[object] = [simulation_run_id]
    if fold_id is not None:
        query += " AND origin_fold_id = ?"
        params.append(fold_id)
    if split_name is not None:
        query += " AND origin_split_name = ?"
        params.append(split_name)
    query += " ORDER BY fill_ts ASC, fill_id ASC"
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [SimulationFillRow(**dict(row)) for row in rows]


def get_simulation_position_rows(
    db_path: str,
    simulation_run_id: str,
    *,
    limit: int | None = None,
) -> list[SimulationPositionRow]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    query = """
    SELECT
        simulation_run_id,
        event_ts,
        ticker,
        timeframe,
        quantity,
        market_price,
        position_value,
        cash_balance,
        equity
    FROM simulation_position_rows
    WHERE simulation_run_id = ?
    ORDER BY event_ts ASC
    """
    params: list[object] = [simulation_run_id]
    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be > 0")
        query += " LIMIT ?"
        params.append(limit)
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [SimulationPositionRow(**dict(row)) for row in rows]


def list_simulation_runs_for_prediction_artifact(
    db_path: str,
    prediction_artifact_id: str,
    *,
    limit: int | None = None,
):
    if not isinstance(prediction_artifact_id, str) or not prediction_artifact_id.startswith("part_"):
        raise ValueError("prediction_artifact_id is required")
    query = """
    SELECT simulation_run_id
    FROM simulation_runs
    WHERE prediction_artifact_id = ?
    ORDER BY run_completed_at DESC, simulation_run_id DESC
    """
    params: list[object] = [prediction_artifact_id]
    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be > 0")
        query += " LIMIT ?"
        params.append(limit)
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [get_simulation_run_summary(db_path, row["simulation_run_id"]) for row in rows]


def list_simulation_runs_for_simulation_spec(
    db_path: str,
    simulation_spec_id: str,
    *,
    limit: int | None = None,
):
    if not isinstance(simulation_spec_id, str) or not simulation_spec_id.startswith("sspec_"):
        raise ValueError("simulation_spec_id is required")
    query = """
    SELECT simulation_run_id
    FROM simulation_runs
    WHERE simulation_spec_id = ?
    ORDER BY run_completed_at DESC, simulation_run_id DESC
    """
    params: list[object] = [simulation_spec_id]
    if limit is not None:
        if limit <= 0:
            raise ValueError("limit must be > 0")
        query += " LIMIT ?"
        params.append(limit)
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [get_simulation_run_summary(db_path, row["simulation_run_id"]) for row in rows]


__all__ = [
    "get_simulation_decision_rows",
    "get_simulation_fill_rows",
    "get_simulation_position_rows",
    "get_simulation_run",
    "get_simulation_summary_metrics",
    "list_simulation_runs_for_prediction_artifact",
    "list_simulation_runs_for_simulation_spec",
]
