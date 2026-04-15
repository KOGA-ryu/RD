from __future__ import annotations

from app.db.connection import get_connection
from app.lineage import list_lineage_parents
from app.ml_strategy_registry import resolve_ml_promotion_lane_fields
from app.rule_strategy_registry import resolve_rule_promotion_lane_fields
from app.simulation.artifact_models import SimulationRunVerification
from app.simulation.artifacts import (
    build_simulation_run_content_hash,
    get_simulation_run_manifest,
    get_simulation_summary_metrics_payload,
    list_simulation_decision_payloads,
    list_simulation_fill_payloads,
    list_simulation_order_payloads,
    list_simulation_portfolio_payloads,
    list_simulation_position_payloads,
    list_simulation_trade_payloads,
)
from app.simulation.ids import _validate_prefixed_id
from app.simulation.materialize import _simulation_manifest_extra_fields
from app.simulation.serialization import canonicalize_simulation_float


def verify_simulation_run(db_path: str, simulation_run_id: str) -> SimulationRunVerification | None:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    try:
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
    except FileNotFoundError:
        return None
    issues: list[str] = []
    computed_hash = build_simulation_run_content_hash(
        prediction_artifact_id=manifest["prediction_artifact_id"],
        prediction_run_id=manifest["prediction_run_id"],
        model_artifact_id=manifest["model_artifact_id"],
        training_run_id=manifest["training_run_id"],
        dataset_build_id=manifest["dataset_build_id"],
        simulation_spec_id=manifest["simulation_spec_id"],
        canonical_bar_set_id=manifest["canonical_bar_set_id"],
        market_data_parent_id=manifest.get("market_data_parent_id"),
        input_row_selector=manifest["input_row_selector"],
        fold_handling_mode=manifest["fold_handling_mode"],
        capital_reset_policy=manifest["capital_reset_policy"],
        prediction_column_list=manifest["prediction_column_list"],
        prediction_source_family=manifest.get("prediction_source_family"),
        score_semantics=manifest.get("score_semantics"),
        action_timing_policy=manifest["action_timing_policy"],
        decision_rule_family=manifest["decision_rule_family"],
        sizing_policy=manifest["sizing_policy"],
        order_model=manifest["order_model"],
        fill_model=manifest["fill_model"],
        fee_model=manifest["fee_model"],
        slippage_model=manifest["slippage_model"],
        mark_price_policy=manifest["mark_price_policy"],
        missing_market_data_policy=manifest["missing_market_data_policy"],
        determinism_mode=manifest["determinism_mode"],
        portfolio_base_currency=manifest["portfolio_base_currency"],
        initial_capital=manifest["initial_capital"],
        leverage_policy=manifest["leverage_policy"],
        shorting_policy=manifest["shorting_policy"],
        row_count_input=manifest["row_count_input"],
        row_count_selected=manifest["row_count_selected"],
        row_count_selected_by_fold_and_split=manifest["row_count_selected_by_fold_and_split"],
        excluded_row_count_total=manifest["excluded_row_count_total"],
        excluded_row_count_by_reason=manifest["excluded_row_count_by_reason"],
        decision_count_total=manifest["decision_count_total"],
        order_count_total=manifest["order_count_total"],
        rejected_order_count_total=manifest["rejected_order_count_total"],
        fill_count_total=manifest["fill_count_total"],
        trade_count_total=manifest["trade_count_total"],
        benchmark_symbol=manifest.get("benchmark_symbol"),
        basket_target_count=manifest.get("basket_target_count"),
        price_basis_truth=manifest.get("price_basis_truth"),
        temporal_evaluation_mode=manifest.get("temporal_evaluation_mode"),
        portfolio_start_ts=manifest["portfolio_start_ts"],
        portfolio_end_ts=manifest["portfolio_end_ts"],
        decision_payloads=list_simulation_decision_payloads(db_path, simulation_run_id),
        order_payloads=list_simulation_order_payloads(db_path, simulation_run_id),
        fill_payloads=list_simulation_fill_payloads(db_path, simulation_run_id),
        trade_payloads=list_simulation_trade_payloads(db_path, simulation_run_id),
        position_payloads=list_simulation_position_payloads(db_path, simulation_run_id),
        portfolio_payloads=list_simulation_portfolio_payloads(db_path, simulation_run_id),
        summary_metrics_payload=get_simulation_summary_metrics_payload(db_path, simulation_run_id),
        extra_manifest_fields=_simulation_manifest_extra_fields(manifest),
    )
    if computed_hash != manifest["content_hash"]:
        issues.append("simulation run payload does not match manifest content_hash")
    parent_map = {item["parent_role"]: item["parent_typed_id"] for item in list_lineage_parents(db_path, simulation_run_id)}
    if parent_map.get("prediction_artifact_id") != manifest["prediction_artifact_id"]:
        issues.append("simulation run lineage prediction_artifact_id does not match manifest")
    if parent_map.get("simulation_spec_id") != manifest["simulation_spec_id"]:
        issues.append("simulation run lineage simulation_spec_id does not match manifest")
    if _list_decision_rows_from_db(db_path, simulation_run_id) != list_simulation_decision_payloads(db_path, simulation_run_id):
        issues.append("simulation decision payload does not match db simulation_decision_rows")
    if _list_fill_rows_from_db(db_path, simulation_run_id) != list_simulation_fill_payloads(db_path, simulation_run_id):
        issues.append("simulation fill payload does not match db simulation_fill_rows")
    if _list_position_rows_from_db(db_path, simulation_run_id) != list_simulation_position_payloads(db_path, simulation_run_id):
        issues.append("simulation position payload does not match db simulation_position_rows")
    if _list_summary_metrics_from_db(db_path, simulation_run_id) != get_simulation_summary_metrics_payload(db_path, simulation_run_id):
        issues.append("simulation summary metrics payload does not match db simulation_summary_metrics")
    if manifest.get("ml_strategy_variant") is not None and manifest.get("promotion_lane_role") is not None:
        lane_fields = resolve_ml_promotion_lane_fields(manifest)
        if manifest.get("promotion_lane_role") != lane_fields["promotion_lane_role"]:
            issues.append("simulation run promotion_lane_role does not match registry truth")
        if manifest.get("promotion_lane_role_resolution") != "explicit":
            issues.append("simulation run promotion_lane_role_resolution does not satisfy strategy manifest requirements")
    if (
        manifest.get("prediction_source_family") in {"rule_strategy", "rule_baseline"}
        and manifest.get("promotion_lane_role") is not None
    ):
        lane_fields = resolve_rule_promotion_lane_fields(manifest)
        if manifest.get("promotion_lane_role") != lane_fields["promotion_lane_role"]:
            issues.append("simulation run promotion_lane_role does not match registry truth")
        if manifest.get("promotion_lane_role_resolution") != "explicit":
            issues.append("simulation run promotion_lane_role_resolution does not satisfy strategy manifest requirements")
    return SimulationRunVerification(simulation_run_id=simulation_run_id, ok=not issues, issues=tuple(issues))


def _list_decision_rows_from_db(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT decision_id, origin_type, origin_observation_id, origin_fold_id, origin_split_name,
                   ticker, timeframe, decision_ts, first_actionable_ts, intended_side,
                   intended_quantity, suppression_reason
            FROM simulation_decision_rows
            WHERE simulation_run_id = ?
            ORDER BY decision_ts ASC, decision_id ASC
            """,
            (simulation_run_id,),
        ).fetchall()
    return [
        {
            "decision_id": row["decision_id"],
            "origin_type": row["origin_type"],
            "origin_observation_id": row["origin_observation_id"],
            "origin_fold_id": row["origin_fold_id"],
            "origin_split_name": row["origin_split_name"],
            "ticker": row["ticker"],
            "timeframe": row["timeframe"],
            "decision_ts": row["decision_ts"],
            "first_actionable_ts": row["first_actionable_ts"],
            "intended_side": row["intended_side"],
            "intended_quantity": canonicalize_simulation_float(float(row["intended_quantity"])),
            "suppression_reason": row["suppression_reason"],
        }
        for row in rows
    ]


def _list_fill_rows_from_db(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT fill_id, order_id, decision_id, origin_type, origin_observation_id, origin_fold_id,
                   origin_split_name, ticker, timeframe, fill_ts, side, fill_price, fill_quantity, fill_notional
            FROM simulation_fill_rows
            WHERE simulation_run_id = ?
            ORDER BY fill_ts ASC, fill_id ASC
            """,
            (simulation_run_id,),
        ).fetchall()
    return [
        {
            "fill_id": row["fill_id"],
            "order_id": row["order_id"],
            "decision_id": row["decision_id"],
            "origin_type": row["origin_type"],
            "origin_observation_id": row["origin_observation_id"],
            "origin_fold_id": row["origin_fold_id"],
            "origin_split_name": row["origin_split_name"],
            "ticker": row["ticker"],
            "timeframe": row["timeframe"],
            "fill_ts": row["fill_ts"],
            "side": row["side"],
            "fill_price": canonicalize_simulation_float(float(row["fill_price"])),
            "fill_quantity": canonicalize_simulation_float(float(row["fill_quantity"])),
            "fill_notional": canonicalize_simulation_float(float(row["fill_notional"])),
        }
        for row in rows
    ]


def _list_position_rows_from_db(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT event_ts, ticker, timeframe, quantity, market_price, position_value, cash_balance, equity
            FROM simulation_position_rows
            WHERE simulation_run_id = ?
            ORDER BY event_ts ASC
            """,
            (simulation_run_id,),
        ).fetchall()
    return [
        {
            "event_ts": row["event_ts"],
            "ticker": row["ticker"],
            "timeframe": row["timeframe"],
            "quantity": canonicalize_simulation_float(float(row["quantity"])),
            "market_price": canonicalize_simulation_float(float(row["market_price"])),
            "position_value": canonicalize_simulation_float(float(row["position_value"])),
            "cash_balance": canonicalize_simulation_float(float(row["cash_balance"])),
            "equity": canonicalize_simulation_float(float(row["equity"])),
        }
        for row in rows
    ]


def _list_summary_metrics_from_db(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT metric_name, metric_value
            FROM simulation_summary_metrics
            WHERE simulation_run_id = ?
            ORDER BY metric_name ASC
            """,
            (simulation_run_id,),
        ).fetchall()
    return [
        {
            "metric_name": row["metric_name"],
            "metric_value": canonicalize_simulation_float(float(row["metric_value"])),
        }
        for row in rows
    ]


__all__ = ["verify_simulation_run"]
