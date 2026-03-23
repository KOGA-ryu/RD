from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from app.dataset_builder import get_dataset_build_summary
from app.db.connection import get_connection
from app.market_data.artifacts import get_canonical_bar_set_manifest_by_id, list_canonical_bar_set_rows
from app.market_data.lineage_registry import register_simulation_run, register_simulation_spec
from app.predictions import get_prediction_artifact_summary, list_prediction_artifact_rows
from app.simulation.artifacts import (
    build_simulation_run_content_hash,
    utc_now,
    write_simulation_run_artifact,
)
from app.simulation.ids import build_simulation_run_id
from app.simulation.serialization import canonicalize_simulation_float
from app.simulation.simulation_spec import get_default_simulation_spec, get_simulation_spec


def run_simulation(
    *,
    db_path: str,
    prediction_artifact_id: str,
    simulation_spec_id: str | None = None,
) -> dict[str, Any]:
    simulation_spec = get_default_simulation_spec() if simulation_spec_id is None else get_simulation_spec(simulation_spec_id)
    prediction_artifact = get_prediction_artifact_summary(db_path, prediction_artifact_id)
    dataset_build = get_dataset_build_summary(db_path, prediction_artifact.dataset_build_id)
    canonical_manifest = get_canonical_bar_set_manifest_by_id(db_path, dataset_build.canonical_bar_set_id)
    replay_rows = list_canonical_bar_set_rows(db_path, canonical_manifest["content_hash"])
    input_rows = list_prediction_artifact_rows(db_path, prediction_artifact_id)
    selected_rows, excluded_row_count_by_reason = _select_prediction_rows(input_rows, simulation_spec.payload["input_row_selector"])
    payloads = _build_run_payloads(selected_rows=selected_rows, replay_rows=replay_rows, initial_capital=float(simulation_spec.payload["initial_capital"]))

    simulation_run_id = build_simulation_run_id()
    run_started_at = utc_now()
    run_completed_at = utc_now()
    manifest = {
        "artifact_type": "simulation_run",
        "simulation_run_id": simulation_run_id,
        "prediction_artifact_id": prediction_artifact.prediction_artifact_id,
        "prediction_run_id": prediction_artifact.prediction_run_id,
        "model_artifact_id": prediction_artifact.model_artifact_id,
        "training_run_id": prediction_artifact.training_run_id,
        "dataset_build_id": prediction_artifact.dataset_build_id,
        "simulation_spec_id": simulation_spec.simulation_spec_id,
        "simulation_spec_version": simulation_spec.version,
        "canonical_bar_set_id": dataset_build.canonical_bar_set_id,
        "input_row_selector": simulation_spec.payload["input_row_selector"],
        "fold_handling_mode": simulation_spec.payload["fold_handling_mode"],
        "capital_reset_policy": simulation_spec.payload["capital_reset_policy"],
        "prediction_column_list": list(simulation_spec.payload["required_prediction_columns"]),
        "action_timing_policy": simulation_spec.payload["action_timing_policy"],
        "decision_rule_family": simulation_spec.payload["decision_rule_family"],
        "sizing_policy": simulation_spec.payload["sizing_policy"],
        "order_model": simulation_spec.payload["order_model"],
        "fill_model": simulation_spec.payload["fill_model"],
        "fee_model": simulation_spec.payload["fee_model"],
        "slippage_model": simulation_spec.payload["slippage_model"],
        "mark_price_policy": simulation_spec.payload["mark_price_policy"],
        "missing_market_data_policy": simulation_spec.payload["missing_market_data_policy"],
        "determinism_mode": simulation_spec.payload["determinism_mode"],
        "portfolio_base_currency": simulation_spec.payload["portfolio_base_currency"],
        "initial_capital": simulation_spec.payload["initial_capital"],
        "leverage_policy": simulation_spec.payload["leverage_policy"],
        "shorting_policy": simulation_spec.payload["shorting_policy"],
        "row_count_input": len(input_rows),
        "row_count_selected": len(selected_rows),
        "row_count_selected_by_fold_and_split": _count_by_fold_and_split(selected_rows),
        "excluded_row_count_total": sum(excluded_row_count_by_reason.values()),
        "excluded_row_count_by_reason": excluded_row_count_by_reason,
        "decision_count_total": len(payloads["decision_payloads"]),
        "order_count_total": len(payloads["order_payloads"]),
        "rejected_order_count_total": 0,
        "fill_count_total": len(payloads["fill_payloads"]),
        "trade_count_total": len(payloads["trade_payloads"]),
        "portfolio_start_ts": payloads["portfolio_start_ts"],
        "portfolio_end_ts": payloads["portfolio_end_ts"],
        "code_version": None,
        "environment_reference": None,
        "run_started_at": run_started_at,
        "run_completed_at": run_completed_at,
    }
    manifest["content_hash"] = build_simulation_run_content_hash(
        prediction_artifact_id=manifest["prediction_artifact_id"],
        prediction_run_id=manifest["prediction_run_id"],
        model_artifact_id=manifest["model_artifact_id"],
        training_run_id=manifest["training_run_id"],
        dataset_build_id=manifest["dataset_build_id"],
        simulation_spec_id=manifest["simulation_spec_id"],
        canonical_bar_set_id=manifest["canonical_bar_set_id"],
        input_row_selector=manifest["input_row_selector"],
        fold_handling_mode=manifest["fold_handling_mode"],
        capital_reset_policy=manifest["capital_reset_policy"],
        prediction_column_list=manifest["prediction_column_list"],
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
        portfolio_start_ts=manifest["portfolio_start_ts"],
        portfolio_end_ts=manifest["portfolio_end_ts"],
        decision_payloads=payloads["decision_payloads"],
        order_payloads=payloads["order_payloads"],
        fill_payloads=payloads["fill_payloads"],
        trade_payloads=payloads["trade_payloads"],
        position_payloads=payloads["position_payloads"],
        portfolio_payloads=payloads["portfolio_payloads"],
        summary_metrics_payload=payloads["summary_metrics_payload"],
    )
    artifact = write_simulation_run_artifact(
        db_path=db_path,
        manifest=manifest,
        decision_payloads=payloads["decision_payloads"],
        order_payloads=payloads["order_payloads"],
        fill_payloads=payloads["fill_payloads"],
        trade_payloads=payloads["trade_payloads"],
        position_payloads=payloads["position_payloads"],
        portfolio_payloads=payloads["portfolio_payloads"],
        summary_metrics_payload=payloads["summary_metrics_payload"],
    )

    with get_connection(db_path) as conn:
        _persist_simulation_run(conn, artifact["manifest"])
        _persist_summary_metrics(conn, simulation_run_id, artifact["summary_metrics_payload"])
        _persist_decision_rows(conn, simulation_run_id, artifact["decision_payloads"])
        _persist_fill_rows(conn, simulation_run_id, artifact["fill_payloads"])
        _persist_position_rows(conn, simulation_run_id, artifact["position_payloads"])
        register_simulation_spec(
            conn,
            simulation_spec_id=simulation_spec.simulation_spec_id,
            version=simulation_spec.version,
            content_hash=simulation_spec.content_hash,
            registered_at=run_started_at,
        )
        register_simulation_run(
            conn,
            manifest=artifact["manifest"],
            materialized_at=run_completed_at,
            manifest_path=artifact["manifest_path"],
            decision_path=artifact["decision_path"],
            order_path=artifact["order_path"],
            fill_path=artifact["fill_path"],
            trade_path=artifact["trade_path"],
            position_path=artifact["position_path"],
            portfolio_path=artifact["portfolio_path"],
            metrics_path=artifact["metrics_path"],
        )
        conn.commit()

    return {
        "simulation_run_id": simulation_run_id,
        "simulation_spec_id": simulation_spec.simulation_spec_id,
        "content_hash": artifact["manifest"]["content_hash"],
    }


def _select_prediction_rows(input_rows, selector: dict[str, object]):
    selected_fold_ids = set(selector["fold_ids"])
    selected_split_names = set(selector["split_names"])
    selected_rows = []
    excluded: dict[str, int] = {}
    for row in input_rows:
        if row.fold_id not in selected_fold_ids or row.split_name not in selected_split_names:
            excluded["selector_mismatch"] = excluded.get("selector_mismatch", 0) + 1
            continue
        if row.prediction_available_ts is None:
            raise ValueError("selected prediction row required for action replay has null prediction_available_ts")
        selected_rows.append(row)
    return selected_rows, excluded


def _count_by_fold_and_split(rows) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    for row in rows:
        counts.setdefault(row.fold_id, {})
        counts[row.fold_id][row.split_name] = counts[row.fold_id].get(row.split_name, 0) + 1
    return counts


def _build_run_payloads(*, selected_rows, replay_rows: list[dict[str, Any]], initial_capital: float) -> dict[str, object]:
    replay_by_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in replay_rows:
        replay_by_key[(row["ticker"], row["timeframe"])].append(row)
    for key in replay_by_key:
        replay_by_key[key].sort(key=lambda row: row["ts"])

    decision_payloads: list[dict[str, object]] = []
    order_payloads: list[dict[str, object]] = []
    fill_payloads: list[dict[str, object]] = []
    trade_payloads: list[dict[str, object]] = []
    position_payloads: list[dict[str, object]] = []
    portfolio_payloads: list[dict[str, object]] = []
    cash_balance = initial_capital
    active_position: dict[str, object] | None = None

    for row_index, prediction_row in enumerate(selected_rows, start=1):
        if float(prediction_row.pred__forward_return_5) <= 0.0 or active_position is not None:
            continue
        replay_partition = replay_by_key[(prediction_row.ticker, prediction_row.timeframe)]
        next_bar = _find_next_bar(replay_partition, prediction_row.prediction_available_ts)
        if next_bar is None:
            raise ValueError("missing replay bar for next-bar-open fill")
        decision_id = f"dec_{row_index:06d}"
        order_id = f"ord_{row_index:06d}"
        fill_id = f"fill_{row_index:06d}"
        trade_id = f"trade_{row_index:06d}"
        quantity = cash_balance / float(next_bar["open"])
        fill_price = float(next_bar["open"])
        quantity_text = canonicalize_simulation_float(quantity)
        fill_price_text = canonicalize_simulation_float(fill_price)
        quantity = float(quantity_text)
        fill_price = float(fill_price_text)
        fill_notional = quantity * fill_price
        fill_notional_text = canonicalize_simulation_float(fill_notional)
        decision_payloads.append(
            {
                "decision_id": decision_id,
                "origin_type": "prediction_row",
                "origin_observation_id": prediction_row.observation_id,
                "origin_fold_id": prediction_row.fold_id,
                "origin_split_name": prediction_row.split_name,
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "decision_ts": prediction_row.prediction_available_ts,
                "first_actionable_ts": next_bar["ts"],
                "intended_side": "buy",
                "intended_quantity": quantity_text,
                "suppression_reason": None,
            }
        )
        order_payloads.append(
            {
                "order_id": order_id,
                "decision_id": decision_id,
                "origin_type": "prediction_row",
                "origin_observation_id": prediction_row.observation_id,
                "origin_fold_id": prediction_row.fold_id,
                "origin_split_name": prediction_row.split_name,
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "order_ts": next_bar["ts"],
                "side": "buy",
                "order_quantity": quantity_text,
            }
        )
        fill_payloads.append(
            {
                "fill_id": fill_id,
                "order_id": order_id,
                "decision_id": decision_id,
                "origin_type": "prediction_row",
                "origin_observation_id": prediction_row.observation_id,
                "origin_fold_id": prediction_row.fold_id,
                "origin_split_name": prediction_row.split_name,
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "fill_ts": next_bar["ts"],
                "side": "buy",
                "fill_price": fill_price_text,
                "fill_quantity": quantity_text,
                "fill_notional": fill_notional_text,
            }
        )
        trade_payloads.append(
            {
                "trade_id": trade_id,
                "fill_id": fill_id,
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "trade_ts": next_bar["ts"],
                "side": "buy",
                "price": fill_price_text,
                "quantity": quantity_text,
                "notional": fill_notional_text,
            }
        )
        cash_balance = 0.0
        market_price = float(next_bar["close"])
        position_value = quantity * market_price
        equity = position_value
        position_payloads.append(
            {
                "event_ts": next_bar["ts"],
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "quantity": canonicalize_simulation_float(quantity),
                "market_price": canonicalize_simulation_float(market_price),
                "position_value": canonicalize_simulation_float(position_value),
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "equity": canonicalize_simulation_float(equity),
            }
        )
        portfolio_payloads.append(
            {
                "event_ts": next_bar["ts"],
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "position_value": canonicalize_simulation_float(position_value),
                "equity": canonicalize_simulation_float(equity),
            }
        )
        active_position = {
            "ticker": prediction_row.ticker,
            "timeframe": prediction_row.timeframe,
            "quantity": quantity,
        }

    if active_position is not None:
        replay_partition = replay_by_key[(active_position["ticker"], active_position["timeframe"])]
        last_bar = replay_partition[-1]
        row_index = len(decision_payloads) + 1
        decision_id = f"dec_{row_index:06d}"
        order_id = f"ord_{row_index:06d}"
        fill_id = f"fill_{row_index:06d}"
        trade_id = f"trade_{row_index:06d}"
        quantity = float(active_position["quantity"])
        fill_price = float(last_bar["close"])
        quantity_text = canonicalize_simulation_float(quantity)
        fill_price_text = canonicalize_simulation_float(fill_price)
        quantity = float(quantity_text)
        fill_price = float(fill_price_text)
        fill_notional = quantity * fill_price
        fill_notional_text = canonicalize_simulation_float(fill_notional)
        decision_payloads.append(
            {
                "decision_id": decision_id,
                "origin_type": "lifecycle_policy",
                "origin_observation_id": None,
                "origin_fold_id": None,
                "origin_split_name": None,
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "decision_ts": last_bar["ts"],
                "first_actionable_ts": last_bar["ts"],
                "intended_side": "sell",
                "intended_quantity": quantity_text,
                "suppression_reason": None,
            }
        )
        order_payloads.append(
            {
                "order_id": order_id,
                "decision_id": decision_id,
                "origin_type": "lifecycle_policy",
                "origin_observation_id": None,
                "origin_fold_id": None,
                "origin_split_name": None,
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "order_ts": last_bar["ts"],
                "side": "sell",
                "order_quantity": quantity_text,
            }
        )
        fill_payloads.append(
            {
                "fill_id": fill_id,
                "order_id": order_id,
                "decision_id": decision_id,
                "origin_type": "lifecycle_policy",
                "origin_observation_id": None,
                "origin_fold_id": None,
                "origin_split_name": None,
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "fill_ts": last_bar["ts"],
                "side": "sell",
                "fill_price": fill_price_text,
                "fill_quantity": quantity_text,
                "fill_notional": fill_notional_text,
            }
        )
        trade_payloads.append(
            {
                "trade_id": trade_id,
                "fill_id": fill_id,
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "trade_ts": last_bar["ts"],
                "side": "sell",
                "price": fill_price_text,
                "quantity": quantity_text,
                "notional": fill_notional_text,
            }
        )
        cash_balance = fill_notional
        position_payloads.append(
            {
                "event_ts": last_bar["ts"],
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "quantity": canonicalize_simulation_float(0.0),
                "market_price": canonicalize_simulation_float(fill_price),
                "position_value": canonicalize_simulation_float(0.0),
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "equity": canonicalize_simulation_float(cash_balance),
            }
        )
        portfolio_payloads.append(
            {
                "event_ts": last_bar["ts"],
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "position_value": canonicalize_simulation_float(0.0),
                "equity": canonicalize_simulation_float(cash_balance),
            }
        )

    ending_equity = float(portfolio_payloads[-1]["equity"]) if portfolio_payloads else initial_capital
    total_return = (ending_equity / initial_capital) - 1.0 if initial_capital else 0.0
    summary_metrics_payload = [
        {"metric_name": "ending_equity", "metric_value": canonicalize_simulation_float(ending_equity)},
        {"metric_name": "total_return", "metric_value": canonicalize_simulation_float(total_return)},
    ]
    return {
        "decision_payloads": decision_payloads,
        "order_payloads": order_payloads,
        "fill_payloads": fill_payloads,
        "trade_payloads": trade_payloads,
        "position_payloads": position_payloads,
        "portfolio_payloads": portfolio_payloads,
        "summary_metrics_payload": summary_metrics_payload,
        "portfolio_start_ts": "" if not portfolio_payloads else str(portfolio_payloads[0]["event_ts"]),
        "portfolio_end_ts": "" if not portfolio_payloads else str(portfolio_payloads[-1]["event_ts"]),
    }


def _find_next_bar(replay_partition: list[dict[str, Any]], decision_ts: str) -> dict[str, Any] | None:
    for row in replay_partition:
        if row["ts"] > decision_ts:
            return row
    return None


def _persist_simulation_run(conn, manifest: dict[str, object]) -> None:
    conn.execute(
        """
        INSERT INTO simulation_runs (
            simulation_run_id, prediction_artifact_id, prediction_run_id, model_artifact_id, training_run_id,
            dataset_build_id, simulation_spec_id, simulation_spec_version, canonical_bar_set_id,
            input_row_selector_json, fold_handling_mode, capital_reset_policy, prediction_column_list_json,
            action_timing_policy, decision_rule_family, sizing_policy_json, order_model, fill_model, fee_model,
            slippage_model, mark_price_policy, missing_market_data_policy, determinism_mode,
            portfolio_base_currency, initial_capital, leverage_policy, shorting_policy, row_count_input,
            row_count_selected, row_count_selected_by_fold_and_split_json, excluded_row_count_total,
            excluded_row_count_by_reason_json, decision_count_total, order_count_total, rejected_order_count_total,
            fill_count_total, trade_count_total, portfolio_start_ts, portfolio_end_ts, content_hash, code_version,
            environment_reference, run_started_at, run_completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            manifest["simulation_run_id"],
            manifest["prediction_artifact_id"],
            manifest["prediction_run_id"],
            manifest["model_artifact_id"],
            manifest["training_run_id"],
            manifest["dataset_build_id"],
            manifest["simulation_spec_id"],
            manifest["simulation_spec_version"],
            manifest["canonical_bar_set_id"],
            json.dumps(manifest["input_row_selector"], sort_keys=True),
            manifest["fold_handling_mode"],
            manifest["capital_reset_policy"],
            json.dumps(manifest["prediction_column_list"], sort_keys=True),
            manifest["action_timing_policy"],
            manifest["decision_rule_family"],
            json.dumps(manifest["sizing_policy"], sort_keys=True),
            manifest["order_model"],
            manifest["fill_model"],
            manifest["fee_model"],
            manifest["slippage_model"],
            manifest["mark_price_policy"],
            manifest["missing_market_data_policy"],
            manifest["determinism_mode"],
            manifest["portfolio_base_currency"],
            float(manifest["initial_capital"]),
            manifest["leverage_policy"],
            manifest["shorting_policy"],
            manifest["row_count_input"],
            manifest["row_count_selected"],
            json.dumps(manifest["row_count_selected_by_fold_and_split"], sort_keys=True),
            manifest["excluded_row_count_total"],
            json.dumps(manifest["excluded_row_count_by_reason"], sort_keys=True),
            manifest["decision_count_total"],
            manifest["order_count_total"],
            manifest["rejected_order_count_total"],
            manifest["fill_count_total"],
            manifest["trade_count_total"],
            manifest["portfolio_start_ts"],
            manifest["portfolio_end_ts"],
            manifest["content_hash"],
            manifest["code_version"],
            manifest["environment_reference"],
            manifest["run_started_at"],
            manifest["run_completed_at"],
        ),
    )


def _persist_summary_metrics(conn, simulation_run_id: str, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            "INSERT INTO simulation_summary_metrics (simulation_run_id, metric_name, metric_value) VALUES (?, ?, ?)",
            (simulation_run_id, row["metric_name"], float(row["metric_value"])),
        )


def _persist_decision_rows(conn, simulation_run_id: str, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            """
            INSERT INTO simulation_decision_rows (
                simulation_run_id, decision_id, origin_type, origin_observation_id, origin_fold_id,
                origin_split_name, ticker, timeframe, decision_ts, first_actionable_ts,
                intended_side, intended_quantity, suppression_reason
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                simulation_run_id,
                row["decision_id"],
                row["origin_type"],
                row["origin_observation_id"],
                row["origin_fold_id"],
                row["origin_split_name"],
                row["ticker"],
                row["timeframe"],
                row["decision_ts"],
                row["first_actionable_ts"],
                row["intended_side"],
                float(row["intended_quantity"]),
                row["suppression_reason"],
            ),
        )


def _persist_fill_rows(conn, simulation_run_id: str, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            """
            INSERT INTO simulation_fill_rows (
                simulation_run_id, fill_id, order_id, decision_id, origin_type, origin_observation_id,
                origin_fold_id, origin_split_name, ticker, timeframe, fill_ts, side, fill_price,
                fill_quantity, fill_notional
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                simulation_run_id,
                row["fill_id"],
                row["order_id"],
                row["decision_id"],
                row["origin_type"],
                row["origin_observation_id"],
                row["origin_fold_id"],
                row["origin_split_name"],
                row["ticker"],
                row["timeframe"],
                row["fill_ts"],
                row["side"],
                float(row["fill_price"]),
                float(row["fill_quantity"]),
                float(row["fill_notional"]),
            ),
        )


def _persist_position_rows(conn, simulation_run_id: str, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            """
            INSERT INTO simulation_position_rows (
                simulation_run_id, event_ts, ticker, timeframe, quantity, market_price,
                position_value, cash_balance, equity
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                simulation_run_id,
                row["event_ts"],
                row["ticker"],
                row["timeframe"],
                float(row["quantity"]),
                float(row["market_price"]),
                float(row["position_value"]),
                float(row["cash_balance"]),
                float(row["equity"]),
            ),
        )


__all__ = ["run_simulation"]
