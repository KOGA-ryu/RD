from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.db.init_db import init_db
from app.lineage import register_execution_run
from app.market_data import get_market_data_parent_manifest_by_id, list_market_data_parent_rows_by_id
from app.predictions import get_prediction_artifact_summary, list_prediction_artifact_rows
from app.rule_selection import resolve_ranked_basket_selection
from app.simulation import get_simulation_run_summary
from app.db.connection import get_connection
from app.hash_utils import sha256_json

from app.execution.artifacts import (
    build_execution_run_content_hash,
    get_execution_run_manifest,
    utc_now,
    write_execution_run_artifact,
)
from app.execution.alpaca import (
    AlpacaNotFoundError,
    AlpacaPaperAdapter,
    AlpacaTransportError,
)
from app.execution.ibkr import (
    IBKRNotFoundError,
    IBKRPaperAdapter,
    IBKRTransportError,
)
from app.execution.ids import (
    build_client_order_id,
    build_execution_account_snapshot_id,
    build_execution_event_id,
    build_execution_fill_id,
    build_execution_result_id,
    build_execution_run_id,
    build_idempotency_key,
    build_order_intent_id,
)


DEFAULT_BROKER = "fake_paper"
DEFAULT_EXECUTION_ENVIRONMENT = "paper"
DEFAULT_ORDER_TYPE = "market"
DEFAULT_TIME_IN_FORCE = "opg"
DEFAULT_SCHEMA_PATH = "app/db/schema.sql"
SUPPORTED_BROKERS = {"fake_paper", "alpaca", "ibkr"}
PLANNING_REFERENCE_PRICE_BASIS = "raw_decision_close"
REJECTION_CODE_INSUFFICIENT_CASH = "insufficient_cash_at_reconcile"
REJECTION_CODE_MISSING_ACTION_OPEN = "missing_action_open_price"
REJECTION_CODE_REPO_PRECHECK_OPG_WINDOW = "repo_precheck_opg_submission_window_missed"
REJECTION_CODE_REPO_UNSUPPORTED_ORDER_SURFACE = "repo_unsupported_order_surface"
REJECTION_CODE_BROKER_ORDER_UNRESOLVED = "broker_order_unresolved_after_submit"
REJECTION_ORIGIN_REPO = "repo_rejected_before_broker"
REJECTION_ORIGIN_BROKER = "broker_rejected"
REJECTION_ORIGIN_UNRESOLVED = "broker_unresolved"
SNAPSHOT_PHASE_PLAN_PREFLIGHT = "plan_preflight"
SNAPSHOT_PHASE_SUBMIT_PREFLIGHT = "submit_preflight"
_NEW_YORK_TZ = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class _PlannedTargetRow:
    symbol: str
    timeframe: str
    selection_rank: int | None
    target_weight: float
    planning_reference_price: float
    target_qty: int
    current_qty: int
    delta_qty: int


def plan_execution_run(
    *,
    db_path: str,
    prediction_artifact_id: str,
    account_alias: str,
    broker: str = DEFAULT_BROKER,
    simulation_run_id: str | None = None,
    initial_cash: float | None = None,
) -> dict[str, Any]:
    _ensure_db(db_path)
    if broker not in SUPPORTED_BROKERS:
        raise ValueError(f"unsupported execution broker: {broker}")
    prediction_summary = get_prediction_artifact_summary(db_path, prediction_artifact_id)
    _validate_execution_source_artifact(prediction_summary)
    if simulation_run_id is not None:
        simulation_summary = get_simulation_run_summary(db_path, simulation_run_id)
        if simulation_summary.prediction_artifact_id != prediction_artifact_id:
            raise ValueError("simulation_run_id must reference the same prediction_artifact_id")

    parent_manifest = get_market_data_parent_manifest_by_id(db_path, prediction_summary.market_data_parent_id)
    parent_rows = list_market_data_parent_rows_by_id(db_path, prediction_summary.market_data_parent_id)
    if str(parent_manifest.get("price_basis")) != "raw":
        raise ValueError("execution requires raw tradable market data")
    rows = list_prediction_artifact_rows(db_path, prediction_artifact_id)
    parent_rows_by_symbol, decision_ts_values = _index_parent_rows(parent_rows)
    latest_decision_ts, candidate_rows, action_ts = _resolve_plannable_decision_rows(
        rows=rows,
        decision_ts_values=decision_ts_values,
    )

    snapshot_record: dict[str, Any] | None = None
    if broker == DEFAULT_BROKER:
        with get_connection(db_path) as conn:
            _ensure_execution_account(
                conn,
                account_alias=account_alias,
                broker=broker,
                initial_cash=initial_cash,
            )
            conn.commit()
        current_positions, current_cash = _load_fake_account_state(db_path, account_alias=account_alias)
    elif broker == "alpaca":
        adapter = _get_alpaca_adapter(account_alias)
        snapshot_record = _capture_alpaca_account_snapshot(
            adapter=adapter,
            execution_run_id="plan_preflight_pending",
            account_alias=account_alias,
            snapshot_phase=SNAPSHOT_PHASE_PLAN_PREFLIGHT,
        )
        current_positions = _positions_from_snapshot(snapshot_record)
        current_cash = float(snapshot_record["cash_usd"] or 0.0)
    else:
        adapter = _get_ibkr_adapter(account_alias)
        snapshot_record = _capture_ibkr_account_snapshot(
            adapter=adapter,
            execution_run_id="plan_preflight_pending",
            account_alias=account_alias,
            snapshot_phase=SNAPSHOT_PHASE_PLAN_PREFLIGHT,
        )
        current_positions = _positions_from_snapshot(snapshot_record)
        current_cash = float(snapshot_record["cash_usd"] or 0.0)

    planning_prices = _resolve_planning_reference_prices(
        parent_rows_by_symbol=parent_rows_by_symbol,
        decision_ts=latest_decision_ts,
        symbols=set(current_positions) | {row.ticker for row in candidate_rows},
    )
    total_equity = current_cash + sum(current_positions.get(symbol, 0) * planning_prices[symbol] for symbol in current_positions)

    execution_run_id = build_execution_run_id()
    target_rows = _build_target_rows(
        prediction_summary=prediction_summary,
        all_rows=rows,
        latest_decision_ts=latest_decision_ts,
        current_positions=current_positions,
        planning_prices=planning_prices,
        total_equity=total_equity,
    )
    order_intents = _build_order_intents(
        execution_run_id=execution_run_id,
        account_alias=account_alias,
        prediction_artifact_id=prediction_artifact_id,
        simulation_run_id=simulation_run_id,
        prediction_summary=prediction_summary,
        decision_ts=latest_decision_ts,
        action_ts=action_ts,
        target_rows=target_rows,
        broker=broker,
    )
    if broker in {"alpaca", "ibkr"}:
        conflicts = _detect_open_order_conflicts(
            open_orders=snapshot_record["open_orders"],
            order_intents=order_intents,
            managed_client_order_ids=set(),
        )
        if conflicts:
            raise ValueError(f"unmanaged {broker.upper()} open-order conflict: {json.dumps(conflicts, sort_keys=True)}")
    target_payloads = [_target_row_payload(execution_run_id, row) for row in target_rows]
    intent_payloads = order_intents
    content_hash = build_execution_run_content_hash(
        prediction_artifact_id=prediction_artifact_id,
        simulation_run_id=simulation_run_id,
        account_alias=account_alias,
        broker=broker,
        execution_environment=DEFAULT_EXECUTION_ENVIRONMENT,
        decision_ts=latest_decision_ts,
        action_ts=action_ts,
        planning_reference_ts=latest_decision_ts,
        planning_reference_price_basis=PLANNING_REFERENCE_PRICE_BASIS,
        strategy_family=_resolve_strategy_family(prediction_summary),
        strategy_variant=_resolve_strategy_variant(prediction_summary),
        score_semantics=prediction_summary.score_semantics,
        basket_target_count=prediction_summary.basket_target_count,
        target_portfolio_rows=[_content_hash_target_row_payload(row) for row in target_payloads],
        order_intents=[_content_hash_order_intent_payload(row) for row in intent_payloads],
    )
    created_at = utc_now()
    manifest = {
        "artifact_type": "execution_run",
        "execution_run_id": execution_run_id,
        "prediction_artifact_id": prediction_artifact_id,
        "simulation_run_id": simulation_run_id,
        "account_alias": account_alias,
        "broker": broker,
        "execution_environment": DEFAULT_EXECUTION_ENVIRONMENT,
        "decision_ts": latest_decision_ts,
        "action_ts": action_ts,
        "planning_reference_ts": latest_decision_ts,
        "planning_reference_price_basis": PLANNING_REFERENCE_PRICE_BASIS,
        "strategy_family": _resolve_strategy_family(prediction_summary),
        "strategy_variant": _resolve_strategy_variant(prediction_summary),
        "score_semantics": prediction_summary.score_semantics,
        "basket_target_count": prediction_summary.basket_target_count,
        "intent_count_total": len(intent_payloads),
        "blocked_intent_count_total": 0,
        "submission_status": "not_submitted",
        "reconciliation_status": "not_reconciled",
        "content_hash": content_hash,
        "created_at": created_at,
        "completed_at": None,
    }
    artifact = write_execution_run_artifact(db_path=db_path, manifest=manifest)
    with get_connection(db_path) as conn:
        _persist_execution_run(conn, manifest)
        _persist_target_portfolio_rows(conn, target_payloads)
        _persist_order_intents(conn, intent_payloads)
        if snapshot_record is not None:
            snapshot_record = dict(snapshot_record)
            snapshot_record["execution_run_id"] = execution_run_id
            _persist_execution_account_snapshot(conn, snapshot_record)
        register_execution_run(
            conn,
            manifest=manifest,
            materialized_at=created_at,
            manifest_path=artifact["manifest_path"],
        )
        conn.commit()
    return build_execution_status(db_path, execution_run_id)


def validate_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
) -> dict[str, Any]:
    _ensure_db(db_path)
    manifest = get_execution_run_manifest(db_path, execution_run_id)
    _verify_execution_run_planning_state(db_path, execution_run_id, manifest)
    with get_connection(db_path) as conn:
        intent_rows = conn.execute(
            """
            SELECT order_intent_id, symbol, qty, side, selection_rank, intent_status, client_order_id
            FROM order_intents
            WHERE execution_run_id = ?
            ORDER BY symbol ASC
            """,
            (execution_run_id,),
        ).fetchall()
        blocked_count = 0
        validated_count = 0
        for row in intent_rows:
            reason = _validate_order_intent_row(dict(row))
            status = "blocked" if reason is not None else "validated"
            if status == "blocked":
                blocked_count += 1
            else:
                validated_count += 1
            conn.execute(
                """
                UPDATE order_intents
                SET intent_status = ?, intent_block_reason = ?, broker_payload_json = ?
                WHERE order_intent_id = ?
                """,
                (
                    status,
                    reason,
                    json.dumps(_build_broker_payload(manifest=manifest, row=dict(row)), sort_keys=True),
                    row["order_intent_id"],
                ),
            )
        conn.execute(
            """
            UPDATE execution_runs
            SET blocked_intent_count_total = ?
            WHERE execution_run_id = ?
            """,
            (blocked_count, execution_run_id),
        )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def submit_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
    broker: str,
    force: bool = False,
) -> dict[str, Any]:
    _ensure_db(db_path)
    if broker not in SUPPORTED_BROKERS:
        raise ValueError(f"unsupported execution broker: {broker}")
    manifest = get_execution_run_manifest(db_path, execution_run_id)
    _verify_execution_run_planning_state(db_path, execution_run_id, manifest)
    if manifest["broker"] != broker:
        raise ValueError("execution run broker does not match submit broker")
    if broker == DEFAULT_BROKER:
        return _submit_fake_execution_run(
            db_path=db_path,
            execution_run_id=execution_run_id,
            broker=broker,
            force=force,
            manifest=manifest,
        )
    if broker == "alpaca":
        return _submit_alpaca_execution_run(
            db_path=db_path,
            execution_run_id=execution_run_id,
            broker=broker,
            force=force,
            manifest=manifest,
        )
    return _submit_ibkr_execution_run(
        db_path=db_path,
        execution_run_id=execution_run_id,
        broker=broker,
        force=force,
        manifest=manifest,
    )


def _submit_fake_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
    broker: str,
    force: bool,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        validated_intents = conn.execute(
            """
            SELECT *
            FROM order_intents
            WHERE execution_run_id = ? AND intent_status = 'validated'
            ORDER BY symbol ASC
            """,
            (execution_run_id,),
        ).fetchall()
        for row in validated_intents:
            existing = conn.execute(
                """
                SELECT execution_result_id, execution_status
                FROM execution_results
                WHERE account_id = ? AND broker = ? AND client_order_id = ?
                ORDER BY submitted_ts ASC
                LIMIT 1
                """,
                (manifest["account_alias"], broker, row["client_order_id"]),
            ).fetchone()
            if existing is not None:
                if not force:
                    continue
                if existing["execution_status"] in {"filled", "cancelled", "failed"}:
                    continue
                continue
            submitted_ts = utc_now()
            execution_result_id = build_execution_result_id(
                order_intent_id=row["order_intent_id"],
                client_order_id=row["client_order_id"],
            )
            broker_order_id = f"fbord_{row['client_order_id']}"
            conn.execute(
                """
                INSERT INTO execution_results (
                    execution_result_id,
                    execution_run_id,
                    order_intent_id,
                    broker,
                    account_id,
                    broker_order_id,
                    client_order_id,
                    submitted_ts,
                    accepted_ts,
                    last_update_ts,
                    terminal_ts,
                    execution_status,
                    rejection_origin,
                    rejection_code,
                    rejection_message,
                    requested_qty,
                    filled_qty,
                    filled_avg_price,
                    filled_notional_usd,
                    broker_raw_json,
                    reconciliation_status,
                    result_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    execution_result_id,
                    execution_run_id,
                    row["order_intent_id"],
                    broker,
                    manifest["account_alias"],
                    broker_order_id,
                    row["client_order_id"],
                    submitted_ts,
                    submitted_ts,
                    submitted_ts,
                    None,
                    "submitted",
                    None,
                    None,
                    None,
                    row["qty"],
                    0,
                    None,
                    None,
                    json.dumps(
                        {
                            "broker": broker,
                            "broker_order_id": broker_order_id,
                            "client_order_id": row["client_order_id"],
                            "symbol": row["symbol"],
                            "side": row["side"],
                            "qty": row["qty"],
                            "status": "submitted",
                        },
                        sort_keys=True,
                    ),
                    "unreconciled",
                    _build_result_hash(
                        execution_status="submitted",
                        broker_order_id=broker_order_id,
                        client_order_id=row["client_order_id"],
                        requested_qty=int(row["qty"]),
                        filled_qty=0,
                        filled_avg_price=None,
                        rejection_origin=None,
                    ),
                ),
            )
            _insert_execution_event(
                conn,
                execution_result_id=execution_result_id,
                execution_run_id=execution_run_id,
                order_intent_id=row["order_intent_id"],
                event_ts=submitted_ts,
                event_type="submitted",
                from_status=None,
                to_status="submitted",
                event_dedupe_key=_build_event_dedupe_key(
                    broker_order_id=broker_order_id,
                    event_type="submitted",
                    to_status="submitted",
                    event_ts=submitted_ts,
                    payload={"client_order_id": row["client_order_id"]},
                ),
                event_payload={
                    "broker_order_id": broker_order_id,
                    "client_order_id": row["client_order_id"],
                },
            )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def _submit_alpaca_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
    broker: str,
    force: bool,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    adapter = _get_alpaca_adapter(manifest["account_alias"])
    with get_connection(db_path) as conn:
        snapshot_record = _capture_alpaca_account_snapshot(
            adapter=adapter,
            execution_run_id=execution_run_id,
            account_alias=manifest["account_alias"],
            snapshot_phase=SNAPSHOT_PHASE_SUBMIT_PREFLIGHT,
        )
        _persist_execution_account_snapshot(conn, snapshot_record)
        broker_account_id = str(snapshot_record.get("broker_account_id") or adapter.account_id)
        validated_intents = [dict(row) for row in conn.execute(
            """
            SELECT *
            FROM order_intents
            WHERE execution_run_id = ? AND intent_status = 'validated'
            ORDER BY symbol ASC
            """,
            (execution_run_id,),
        ).fetchall()]
        conflicts = _detect_open_order_conflicts(
            open_orders=snapshot_record["open_orders"],
            order_intents=validated_intents,
            managed_client_order_ids={row["client_order_id"] for row in validated_intents},
        )
        if conflicts:
            raise ValueError(f"unmanaged Alpaca open-order conflict: {json.dumps(conflicts, sort_keys=True)}")
        for row in validated_intents:
            existing = conn.execute(
                """
                SELECT execution_result_id, execution_status
                FROM execution_results
                WHERE account_id = ? AND broker = ? AND client_order_id = ?
                ORDER BY submitted_ts ASC
                LIMIT 1
                """,
                (manifest["account_alias"], broker, row["client_order_id"]),
            ).fetchone()
            if existing is not None:
                if not force:
                    continue
                if existing["execution_status"] in {"filled", "cancelled", "failed"}:
                    continue
                continue
            repo_precheck_reason = _validate_repo_submit_precheck(manifest=manifest, row=row)
            if repo_precheck_reason is not None:
                _insert_rejected_execution_result(
                    conn=conn,
                    execution_run_id=execution_run_id,
                    order_intent_id=row["order_intent_id"],
                    broker=broker,
                    account_id=manifest["account_alias"],
                    client_order_id=row["client_order_id"],
                    requested_qty=int(row["qty"]),
                    rejection_origin=REJECTION_ORIGIN_REPO,
                    rejection_code=repo_precheck_reason,
                    rejection_message="repo rejected order before broker submission",
                    broker_payload={
                        "broker": broker,
                        "client_order_id": row["client_order_id"],
                        "rejection_origin": REJECTION_ORIGIN_REPO,
                    },
                )
                continue

            broker_payload = json.loads(row["broker_payload_json"])
            try:
                broker_order = adapter.submit_order(broker_payload)
            except AlpacaTransportError as exc:
                broker_order = _resolve_ambiguous_alpaca_submit(
                    adapter=adapter,
                    client_order_id=str(row["client_order_id"]),
                )
                if broker_order is None:
                    _insert_rejected_execution_result(
                        conn=conn,
                        execution_run_id=execution_run_id,
                        order_intent_id=row["order_intent_id"],
                        broker=broker,
                        account_id=broker_account_id,
                        client_order_id=row["client_order_id"],
                        requested_qty=int(row["qty"]),
                        rejection_origin=(
                            REJECTION_ORIGIN_BROKER
                            if exc.status_code is not None and exc.status_code not in {429, 500, 502, 503, 504}
                            else REJECTION_ORIGIN_UNRESOLVED
                        ),
                        rejection_code=(
                            "broker_submit_rejected"
                            if exc.status_code is not None and exc.status_code not in {429, 500, 502, 503, 504}
                            else REJECTION_CODE_BROKER_ORDER_UNRESOLVED
                        ),
                        rejection_message=str(exc),
                        broker_payload={
                            "broker": broker,
                            "client_order_id": row["client_order_id"],
                            "status_code": exc.status_code,
                            "response_body": exc.response_body,
                        },
                    )
                    continue
            _upsert_alpaca_execution_result(
                conn=conn,
                execution_run_id=execution_run_id,
                order_intent_id=row["order_intent_id"],
                account_id=broker_account_id,
                client_order_id=str(row["client_order_id"]),
                requested_qty=int(row["qty"]),
                broker_order=broker_order,
                event_ts=utc_now(),
                prior_status=None,
            )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def _submit_ibkr_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
    broker: str,
    force: bool,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    adapter = _get_ibkr_adapter(manifest["account_alias"])
    with get_connection(db_path) as conn:
        snapshot_record = _capture_ibkr_account_snapshot(
            adapter=adapter,
            execution_run_id=execution_run_id,
            account_alias=manifest["account_alias"],
            snapshot_phase=SNAPSHOT_PHASE_SUBMIT_PREFLIGHT,
        )
        _persist_execution_account_snapshot(conn, snapshot_record)
        validated_intents = [dict(row) for row in conn.execute(
            """
            SELECT *
            FROM order_intents
            WHERE execution_run_id = ? AND intent_status = 'validated'
            ORDER BY symbol ASC
            """,
            (execution_run_id,),
        ).fetchall()]
        conflicts = _detect_open_order_conflicts(
            open_orders=snapshot_record["open_orders"],
            order_intents=validated_intents,
            managed_client_order_ids={row["client_order_id"] for row in validated_intents},
        )
        if conflicts:
            raise ValueError(f"unmanaged IBKR open-order conflict: {json.dumps(conflicts, sort_keys=True)}")
        for row in validated_intents:
            existing = conn.execute(
                """
                SELECT execution_result_id, execution_status
                FROM execution_results
                WHERE account_id = ? AND broker = ? AND client_order_id = ?
                ORDER BY submitted_ts ASC
                LIMIT 1
                """,
                (manifest["account_alias"], broker, row["client_order_id"]),
            ).fetchone()
            if existing is not None:
                if not force:
                    continue
                if existing["execution_status"] in {"filled", "cancelled", "failed"}:
                    continue
                continue
            repo_precheck_reason = _validate_repo_submit_precheck(manifest=manifest, row=row)
            if repo_precheck_reason is not None:
                _insert_rejected_execution_result(
                    conn=conn,
                    execution_run_id=execution_run_id,
                    order_intent_id=row["order_intent_id"],
                    broker=broker,
                    account_id=manifest["account_alias"],
                    client_order_id=row["client_order_id"],
                    requested_qty=int(row["qty"]),
                    rejection_origin=REJECTION_ORIGIN_REPO,
                    rejection_code=repo_precheck_reason,
                    rejection_message="repo rejected order before broker submission",
                    broker_payload={
                        "broker": broker,
                        "client_order_id": row["client_order_id"],
                        "rejection_origin": REJECTION_ORIGIN_REPO,
                    },
                )
                continue
            mapping = _resolve_ibkr_instrument_mapping(
                conn=conn,
                adapter=adapter,
                symbol=str(row["symbol"]),
            )
            broker_payload = json.loads(row["broker_payload_json"])
            broker_payload["acctId"] = adapter.account_id
            broker_payload["conid"] = mapping["conid"]
            try:
                broker_order = adapter.submit_order(broker_payload)
            except IBKRTransportError as exc:
                broker_order = _resolve_ambiguous_ibkr_submit(
                    adapter=adapter,
                    client_order_id=str(row["client_order_id"]),
                )
                if broker_order is None:
                    _insert_rejected_execution_result(
                        conn=conn,
                        execution_run_id=execution_run_id,
                        order_intent_id=row["order_intent_id"],
                        broker=broker,
                        account_id=manifest["account_alias"],
                        client_order_id=row["client_order_id"],
                        requested_qty=int(row["qty"]),
                        rejection_origin=(
                            REJECTION_ORIGIN_BROKER
                            if exc.status_code is not None and exc.status_code not in {429, 500, 502, 503, 504}
                            else REJECTION_ORIGIN_UNRESOLVED
                        ),
                        rejection_code=(
                            "broker_submit_rejected"
                            if exc.status_code is not None and exc.status_code not in {429, 500, 502, 503, 504}
                            else REJECTION_CODE_BROKER_ORDER_UNRESOLVED
                        ),
                        rejection_message=str(exc),
                        broker_payload={
                            "broker": broker,
                            "client_order_id": row["client_order_id"],
                            "status_code": exc.status_code,
                            "response_body": exc.response_body,
                        },
                    )
                    continue
            _upsert_ibkr_execution_result(
                conn=conn,
                execution_run_id=execution_run_id,
                order_intent_id=row["order_intent_id"],
                account_id=manifest["account_alias"],
                client_order_id=str(row["client_order_id"]),
                requested_qty=int(row["qty"]),
                broker_order=broker_order,
                event_ts=utc_now(),
                prior_status=None,
            )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def _load_cached_ibkr_instrument_mapping(conn, *, symbol: str) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT broker, symbol, asset_class, broker_symbol, conid, mapping_status, resolved_at, instrument_raw_json
        FROM execution_instrument_mappings
        WHERE broker = 'ibkr' AND symbol = ? AND asset_class = 'us_equity'
        LIMIT 1
        """,
        (symbol.upper(),),
    ).fetchone()
    if row is None:
        return None
    payload = dict(row)
    payload["instrument_raw"] = json.loads(payload.pop("instrument_raw_json"))
    return payload


def _persist_ibkr_instrument_mapping(conn, mapping: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO execution_instrument_mappings (
            broker,
            symbol,
            asset_class,
            broker_symbol,
            conid,
            mapping_status,
            resolved_at,
            instrument_raw_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(broker, symbol, asset_class) DO UPDATE SET
            broker_symbol = excluded.broker_symbol,
            conid = excluded.conid,
            mapping_status = excluded.mapping_status,
            resolved_at = excluded.resolved_at,
            instrument_raw_json = excluded.instrument_raw_json
        """,
        (
            "ibkr",
            mapping["symbol"],
            mapping["asset_class"],
            mapping["broker_symbol"],
            mapping["conid"],
            mapping["mapping_status"],
            mapping["resolved_at"],
            json.dumps(mapping["instrument_raw"], sort_keys=True),
        ),
    )


def _resolve_ibkr_instrument_mapping(
    *,
    conn,
    adapter: IBKRPaperAdapter,
    symbol: str,
) -> dict[str, Any]:
    cached = _load_cached_ibkr_instrument_mapping(conn, symbol=symbol)
    if cached is not None:
        return cached
    mapping = dict(adapter.resolve_symbol_to_conid(symbol))
    mapping["resolved_at"] = utc_now()
    _persist_ibkr_instrument_mapping(conn, mapping)
    return mapping


def _resolve_ambiguous_ibkr_submit(
    *,
    adapter: IBKRPaperAdapter,
    client_order_id: str,
) -> dict[str, Any] | None:
    try:
        return adapter.get_order_by_client_order_id(client_order_id)
    except IBKRNotFoundError:
        return None
    except IBKRTransportError:
        return None


def reconcile_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
) -> dict[str, Any]:
    _ensure_db(db_path)
    manifest = get_execution_run_manifest(db_path, execution_run_id)
    _verify_execution_run_planning_state(db_path, execution_run_id, manifest)
    if manifest["broker"] == "alpaca":
        return _reconcile_alpaca_execution_run(
            db_path=db_path,
            execution_run_id=execution_run_id,
            manifest=manifest,
        )
    if manifest["broker"] == "ibkr":
        return _reconcile_ibkr_execution_run(
            db_path=db_path,
            execution_run_id=execution_run_id,
            manifest=manifest,
        )
    prediction_summary = get_prediction_artifact_summary(db_path, manifest["prediction_artifact_id"])
    parent_rows = list_market_data_parent_rows_by_id(db_path, prediction_summary.market_data_parent_id)
    parent_rows_by_symbol, _ = _index_parent_rows(parent_rows)
    action_ts = manifest["action_ts"]
    current_positions, current_cash = _load_fake_account_state(db_path, manifest["account_alias"])
    with get_connection(db_path) as conn:
        result_rows = conn.execute(
            """
            SELECT execution_results.*, order_intents.symbol, order_intents.side, order_intents.qty, order_intents.selection_rank
            FROM execution_results
            JOIN order_intents ON order_intents.order_intent_id = execution_results.order_intent_id
            WHERE execution_results.execution_run_id = ? AND execution_results.execution_status = 'submitted'
            ORDER BY
                CASE WHEN order_intents.side = 'SELL' THEN 0 ELSE 1 END ASC,
                CASE WHEN order_intents.side = 'SELL' THEN order_intents.symbol ELSE '' END ASC,
                CASE WHEN order_intents.side = 'BUY' THEN COALESCE(order_intents.selection_rank, 2147483647) ELSE 2147483647 END ASC,
                order_intents.symbol ASC
            """,
            (execution_run_id,),
        ).fetchall()
        for row in result_rows:
            row_dict = dict(row)
            if row_dict["side"] == "SELL":
                current_cash, current_positions = _reconcile_sell(
                    conn=conn,
                    row=row_dict,
                    current_cash=current_cash,
                    current_positions=current_positions,
                    parent_rows_by_symbol=parent_rows_by_symbol,
                    action_ts=action_ts,
                )
            else:
                current_cash, current_positions = _reconcile_buy(
                    conn=conn,
                    row=row_dict,
                    current_cash=current_cash,
                    current_positions=current_positions,
                    parent_rows_by_symbol=parent_rows_by_symbol,
                    action_ts=action_ts,
                )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def cancel_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
) -> dict[str, Any]:
    _ensure_db(db_path)
    manifest = get_execution_run_manifest(db_path, execution_run_id)
    _verify_execution_run_planning_state(db_path, execution_run_id, manifest)
    if manifest["broker"] == "alpaca":
        return _cancel_alpaca_execution_run(
            db_path=db_path,
            execution_run_id=execution_run_id,
            manifest=manifest,
        )
    if manifest["broker"] == "ibkr":
        return _cancel_ibkr_execution_run(
            db_path=db_path,
            execution_run_id=execution_run_id,
            manifest=manifest,
        )
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT execution_result_id, order_intent_id, execution_status
            FROM execution_results
            WHERE execution_run_id = ? AND execution_status = 'submitted'
            ORDER BY submitted_ts ASC
            """,
            (execution_run_id,),
        ).fetchall()
        for row in rows:
            event_ts = utc_now()
            conn.execute(
                """
                UPDATE execution_results
                SET execution_status = 'cancelled',
                    last_update_ts = ?,
                    terminal_ts = ?,
                    reconciliation_status = 'reconciled',
                    result_hash = ?
                WHERE execution_result_id = ?
                """,
                (
                    event_ts,
                    event_ts,
                    _build_result_hash(
                        execution_status="cancelled",
                        broker_order_id=None,
                        client_order_id=None,
                        requested_qty=None,
                        filled_qty=0,
                        filled_avg_price=None,
                        rejection_origin=None,
                    ),
                    row["execution_result_id"],
                ),
            )
            _insert_execution_event(
                conn,
                execution_result_id=row["execution_result_id"],
                execution_run_id=execution_run_id,
                order_intent_id=row["order_intent_id"],
                event_ts=event_ts,
                event_type="cancelled",
                from_status="submitted",
                to_status="cancelled",
                event_dedupe_key=_build_event_dedupe_key(
                    broker_order_id=None,
                    event_type="cancelled",
                    to_status="cancelled",
                    event_ts=event_ts,
                    payload={},
                ),
                event_payload={},
            )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def build_execution_status(db_path: str, execution_run_id: str) -> dict[str, Any]:
    _ensure_db(db_path)
    manifest = get_execution_run_manifest(db_path, execution_run_id)
    _verify_execution_run_planning_state(db_path, execution_run_id, manifest)
    with get_connection(db_path) as conn:
        counts_row = conn.execute(
            """
            SELECT
                COUNT(*) AS intent_count_total,
                SUM(CASE WHEN intent_status = 'validated' THEN 1 ELSE 0 END) AS validated_intent_count,
                SUM(CASE WHEN intent_status = 'blocked' THEN 1 ELSE 0 END) AS blocked_intent_count
            FROM order_intents
            WHERE execution_run_id = ?
            """,
            (execution_run_id,),
        ).fetchone()
        result_rows = conn.execute(
            """
            SELECT execution_status, COUNT(*) AS count_total
            FROM execution_results
            WHERE execution_run_id = ?
            GROUP BY execution_status
            """,
            (execution_run_id,),
        ).fetchall()
        blocked_rows = conn.execute(
            """
            SELECT symbol, side, intent_block_reason
            FROM order_intents
            WHERE execution_run_id = ? AND intent_status = 'blocked'
            ORDER BY symbol ASC
            """,
            (execution_run_id,),
        ).fetchall()
        failed_rows = conn.execute(
            """
            SELECT order_intents.symbol, order_intents.side, execution_results.rejection_origin, execution_results.rejection_code, execution_results.rejection_message
            FROM execution_results
            JOIN order_intents ON order_intents.order_intent_id = execution_results.order_intent_id
            WHERE execution_results.execution_run_id = ? AND execution_results.execution_status = 'failed'
            ORDER BY order_intents.side ASC, order_intents.symbol ASC
            """,
            (execution_run_id,),
        ).fetchall()
    result_counts = {row["execution_status"]: int(row["count_total"]) for row in result_rows}
    return {
        "execution_run_id": execution_run_id,
        "prediction_artifact_id": manifest["prediction_artifact_id"],
        "simulation_run_id": manifest.get("simulation_run_id"),
        "account_alias": manifest["account_alias"],
        "broker": manifest["broker"],
        "execution_environment": manifest["execution_environment"],
        "decision_ts": manifest["decision_ts"],
        "action_ts": manifest["action_ts"],
        "planning_reference_price_basis": manifest["planning_reference_price_basis"],
        "strategy_family": manifest["strategy_family"],
        "strategy_variant": manifest["strategy_variant"],
        "submission_status": manifest["submission_status"],
        "reconciliation_status": manifest["reconciliation_status"],
        "intent_count_total": int(counts_row["intent_count_total"] or 0),
        "validated_intent_count": int(counts_row["validated_intent_count"] or 0),
        "blocked_intent_count": int(counts_row["blocked_intent_count"] or 0),
        "execution_result_counts": result_counts,
        "blocked_intents": [dict(row) for row in blocked_rows],
        "failed_results": [dict(row) for row in failed_rows],
        "content_hash": manifest["content_hash"],
        "manifest_path": str((Path(db_path).resolve().parent / "execution_artifacts" / "execution_runs" / execution_run_id / "manifest.json")),
    }


def _ensure_db(db_path: str) -> None:
    init_db(db_path, DEFAULT_SCHEMA_PATH)
    with get_connection(db_path) as conn:
        _ensure_execution_schema_compat(conn)
        conn.commit()


def _ensure_execution_schema_compat(conn) -> None:
    execution_results_columns = _table_columns(conn, "execution_results")
    if "rejection_origin" not in execution_results_columns:
        conn.execute("ALTER TABLE execution_results ADD COLUMN rejection_origin TEXT")
    execution_events_columns = _table_columns(conn, "execution_events")
    if "event_dedupe_key" not in execution_events_columns:
        conn.execute("ALTER TABLE execution_events ADD COLUMN event_dedupe_key TEXT")
    execution_fills_columns = _table_columns(conn, "execution_fills")
    if "broker_fill_id" not in execution_fills_columns:
        conn.execute("ALTER TABLE execution_fills ADD COLUMN broker_fill_id TEXT")
    if "fill_dedupe_key" not in execution_fills_columns:
        conn.execute("ALTER TABLE execution_fills ADD COLUMN fill_dedupe_key TEXT")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS execution_account_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            execution_account_snapshot_id TEXT NOT NULL,
            execution_run_id TEXT NOT NULL,
            account_alias TEXT NOT NULL,
            broker TEXT NOT NULL,
            snapshot_phase TEXT NOT NULL,
            broker_account_id TEXT,
            observed_ts TEXT NOT NULL,
            cash_usd REAL,
            buying_power_usd REAL,
            open_order_count INTEGER NOT NULL,
            positions_json TEXT NOT NULL,
            open_orders_json TEXT NOT NULL,
            account_raw_json TEXT NOT NULL,
            content_hash TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS execution_instrument_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            broker TEXT NOT NULL,
            symbol TEXT NOT NULL,
            asset_class TEXT NOT NULL,
            broker_symbol TEXT NOT NULL,
            conid TEXT NOT NULL,
            mapping_status TEXT NOT NULL,
            resolved_at TEXT NOT NULL,
            instrument_raw_json TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_account_snapshots_execution_account_snapshot_id
        ON execution_account_snapshots (execution_account_snapshot_id)
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_execution_account_snapshots_run_phase_observed_ts
        ON execution_account_snapshots (execution_run_id, snapshot_phase, observed_ts ASC, execution_account_snapshot_id ASC)
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_events_result_dedupe
        ON execution_events (execution_result_id, event_dedupe_key)
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_fills_result_dedupe
        ON execution_fills (execution_result_id, fill_dedupe_key)
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_execution_instrument_mappings_broker_symbol_asset_class
        ON execution_instrument_mappings (broker, symbol, asset_class)
        """
    )


def _table_columns(conn, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {str(row["name"]) for row in rows}


def _validate_execution_source_artifact(prediction_summary) -> None:
    if prediction_summary.prediction_source_family not in {"rule_strategy", "rule_baseline"}:
        if prediction_summary.prediction_artifact_role != "strategy_month_end_projection":
            raise ValueError("execution requires strategy-facing monthly rebalance prediction artifact")
    if prediction_summary.market_data_parent_id is None:
        raise ValueError("execution requires prediction artifact with market_data_parent_id")
    if prediction_summary.decision_clock != "market_calendar_month_end_close":
        raise ValueError("execution requires market_calendar_month_end_close decision_clock")
    if prediction_summary.basket_target_count is None:
        raise ValueError("execution requires basket_target_count")
    if prediction_summary.price_basis_truth != "raw_only_provisional":
        raise ValueError("execution_price_basis_unresolved")


def _resolve_plannable_decision_rows(
    *,
    rows,
    decision_ts_values: list[str],
) -> tuple[str, list[Any], str]:
    rows_by_decision_ts: dict[str, list[Any]] = defaultdict(list)
    for row in rows:
        rows_by_decision_ts[str(row.decision_ts)].append(row)
    if not rows_by_decision_ts:
        raise ValueError("prediction artifact contains no decision_ts values")
    for decision_ts in sorted(rows_by_decision_ts, reverse=True):
        candidate_rows = rows_by_decision_ts[decision_ts]
        if decision_ts not in decision_ts_values:
            continue
        action_ts = _resolve_next_ts(decision_ts_values, decision_ts)
        if action_ts is None:
            continue
        _validate_latest_decision_rows(candidate_rows)
        return decision_ts, candidate_rows, action_ts
    raise ValueError("prediction artifact has no decision_ts with next trading-day open anchor")


def _validate_latest_decision_rows(rows) -> None:
    seen_symbols: set[str] = set()
    for row in rows:
        if row.ticker in seen_symbols:
            raise ValueError("duplicate prediction rows for latest decision_ts")
        seen_symbols.add(row.ticker)
        if row.prediction_available_ts is None or row.prediction_available_ts > row.decision_ts:
            raise ValueError("prediction_available_ts must be present and <= decision_ts")


def _index_parent_rows(parent_rows: list[dict[str, Any]]) -> tuple[dict[str, dict[str, dict[str, Any]]], list[str]]:
    rows_by_symbol: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    ts_values: set[str] = set()
    for row in parent_rows:
        symbol = str(row["ticker"])
        ts = str(row["ts"])
        rows_by_symbol[symbol][ts] = row
        ts_values.add(ts)
    return rows_by_symbol, sorted(ts_values)


def _resolve_next_ts(ts_values: list[str], decision_ts: str) -> str | None:
    for ts in ts_values:
        if ts > decision_ts:
            return ts
    return None


def _load_fake_account_state(db_path: str, account_alias: str) -> tuple[dict[str, int], float]:
    with get_connection(db_path) as conn:
        account_row = conn.execute(
            """
            SELECT initial_cash_usd
            FROM execution_accounts
            WHERE account_alias = ?
            """,
            (account_alias,),
        ).fetchone()
        if account_row is None:
            raise ValueError("unknown execution account")
        positions_rows = conn.execute(
            """
            SELECT symbol, side, fill_quantity, fill_notional_usd
            FROM execution_fills
            WHERE account_alias = ?
            ORDER BY fill_ts ASC, execution_fill_id ASC
            """,
            (account_alias,),
        ).fetchall()
    positions: dict[str, int] = defaultdict(int)
    cash = float(account_row["initial_cash_usd"])
    for row in positions_rows:
        qty = int(row["fill_quantity"])
        notional = float(row["fill_notional_usd"])
        if row["side"] == "BUY":
            positions[str(row["symbol"])] += qty
            cash -= notional
        else:
            positions[str(row["symbol"])] -= qty
            cash += notional
    return {symbol: qty for symbol, qty in positions.items() if qty != 0}, cash


def _reconcile_alpaca_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    adapter = _get_alpaca_adapter(manifest["account_alias"])
    with get_connection(db_path) as conn:
        result_rows = [dict(row) for row in conn.execute(
            """
            SELECT execution_results.*, order_intents.symbol, order_intents.side, order_intents.qty
            FROM execution_results
            JOIN order_intents ON order_intents.order_intent_id = execution_results.order_intent_id
            WHERE execution_results.execution_run_id = ?
              AND execution_results.execution_status IN ('submitted', 'partial_fill')
            ORDER BY execution_results.submitted_ts ASC, order_intents.symbol ASC
            """,
            (execution_run_id,),
        ).fetchall()]
        for row in result_rows:
            broker_order = _fetch_alpaca_order_for_result(adapter=adapter, row=row)
            if broker_order is None:
                _mark_execution_failed(
                    conn=conn,
                    row=row,
                    rejection_code=REJECTION_CODE_BROKER_ORDER_UNRESOLVED,
                    rejection_message="broker order could not be resolved during reconcile",
                    current_cash=0.0,
                    current_positions={},
                    rejection_origin=REJECTION_ORIGIN_UNRESOLVED,
                )
                continue
            _upsert_alpaca_execution_result(
                conn=conn,
                execution_run_id=execution_run_id,
                order_intent_id=row["order_intent_id"],
                account_id=row["account_id"],
                client_order_id=row["client_order_id"],
                requested_qty=int(row["requested_qty"]),
                broker_order=broker_order,
                event_ts=utc_now(),
                prior_status=str(row["execution_status"]),
            )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def _cancel_alpaca_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    adapter = _get_alpaca_adapter(manifest["account_alias"])
    with get_connection(db_path) as conn:
        rows = [dict(row) for row in conn.execute(
            """
            SELECT execution_results.*, order_intents.qty
            FROM execution_results
            JOIN order_intents ON order_intents.order_intent_id = execution_results.order_intent_id
            WHERE execution_results.execution_run_id = ?
              AND execution_results.execution_status IN ('submitted', 'partial_fill')
            ORDER BY execution_results.submitted_ts ASC
            """,
            (execution_run_id,),
        ).fetchall()]
        for row in rows:
            broker_order = _fetch_alpaca_order_for_result(adapter=adapter, row=row)
            if broker_order is None:
                continue
            broker_order_id = str(broker_order.get("id") or row.get("broker_order_id") or "")
            if not broker_order_id:
                continue
            try:
                adapter.cancel_order(broker_order_id)
            except AlpacaTransportError:
                continue
            try:
                refreshed = adapter.get_order_by_id(broker_order_id)
            except AlpacaTransportError:
                continue
            _upsert_alpaca_execution_result(
                conn=conn,
                execution_run_id=execution_run_id,
                order_intent_id=row["order_intent_id"],
                account_id=row["account_id"],
                client_order_id=row["client_order_id"],
                requested_qty=int(row["requested_qty"]),
                broker_order=refreshed,
                event_ts=utc_now(),
                prior_status=str(row["execution_status"]),
            )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def _reconcile_ibkr_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    adapter = _get_ibkr_adapter(manifest["account_alias"])
    with get_connection(db_path) as conn:
        result_rows = [dict(row) for row in conn.execute(
            """
            SELECT execution_results.*, order_intents.symbol, order_intents.side, order_intents.qty
            FROM execution_results
            JOIN order_intents ON order_intents.order_intent_id = execution_results.order_intent_id
            WHERE execution_results.execution_run_id = ?
              AND execution_results.execution_status IN ('submitted', 'partial_fill')
            ORDER BY execution_results.submitted_ts ASC, order_intents.symbol ASC
            """,
            (execution_run_id,),
        ).fetchall()]
        for row in result_rows:
            broker_order = _fetch_ibkr_order_for_result(adapter=adapter, row=row)
            if broker_order is None:
                _mark_execution_failed(
                    conn=conn,
                    row=row,
                    rejection_code=REJECTION_CODE_BROKER_ORDER_UNRESOLVED,
                    rejection_message="broker order could not be resolved during reconcile",
                    current_cash=0.0,
                    current_positions={},
                    rejection_origin=REJECTION_ORIGIN_UNRESOLVED,
                )
                continue
            _upsert_ibkr_execution_result(
                conn=conn,
                execution_run_id=execution_run_id,
                order_intent_id=row["order_intent_id"],
                account_id=row["account_id"],
                client_order_id=row["client_order_id"],
                requested_qty=int(row["requested_qty"]),
                broker_order=broker_order,
                event_ts=utc_now(),
                prior_status=str(row["execution_status"]),
            )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def _cancel_ibkr_execution_run(
    *,
    db_path: str,
    execution_run_id: str,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    adapter = _get_ibkr_adapter(manifest["account_alias"])
    with get_connection(db_path) as conn:
        rows = [dict(row) for row in conn.execute(
            """
            SELECT execution_results.*, order_intents.qty
            FROM execution_results
            JOIN order_intents ON order_intents.order_intent_id = execution_results.order_intent_id
            WHERE execution_results.execution_run_id = ?
              AND execution_results.execution_status IN ('submitted', 'partial_fill')
            ORDER BY execution_results.submitted_ts ASC
            """,
            (execution_run_id,),
        ).fetchall()]
        for row in rows:
            broker_order = _fetch_ibkr_order_for_result(adapter=adapter, row=row)
            if broker_order is None:
                continue
            broker_order_id = str(broker_order.get("id") or row.get("broker_order_id") or "")
            if not broker_order_id:
                continue
            try:
                adapter.cancel_order(broker_order_id)
            except IBKRTransportError:
                continue
            try:
                refreshed = adapter.get_order_by_id(broker_order_id)
            except IBKRTransportError:
                continue
            _upsert_ibkr_execution_result(
                conn=conn,
                execution_run_id=execution_run_id,
                order_intent_id=row["order_intent_id"],
                account_id=row["account_id"],
                client_order_id=row["client_order_id"],
                requested_qty=int(row["requested_qty"]),
                broker_order=refreshed,
                event_ts=utc_now(),
                prior_status=str(row["execution_status"]),
            )
        conn.commit()
    _refresh_execution_manifest(db_path, execution_run_id)
    return build_execution_status(db_path, execution_run_id)


def _resolve_planning_reference_prices(
    *,
    parent_rows_by_symbol: dict[str, dict[str, dict[str, Any]]],
    decision_ts: str,
    symbols: set[str],
) -> dict[str, float]:
    prices: dict[str, float] = {}
    for symbol in sorted(symbols):
        row = parent_rows_by_symbol.get(symbol, {}).get(decision_ts)
        if row is None:
            raise ValueError(f"planning reference price missing for symbol: {symbol}")
        close_value = row.get("close")
        if close_value is None or float(close_value) <= 0:
            raise ValueError(f"planning reference price invalid for symbol: {symbol}")
        prices[symbol] = float(close_value)
    return prices


def _build_target_rows(
    *,
    prediction_summary,
    all_rows,
    latest_decision_ts: str,
    current_positions: dict[str, int],
    planning_prices: dict[str, float],
    total_equity: float,
) -> list[_PlannedTargetRow]:
    target_weights_by_symbol: dict[str, float] = {}
    selection_ranks_by_symbol: dict[str, int | None] = {}
    selected_symbols: list[str] = []

    if prediction_summary.prediction_source_family in {"rule_strategy", "rule_baseline"}:
        prior_selected_keys: set[tuple[str, str]] = set()
        selection = None
        rows_by_decision_ts: dict[str, list[Any]] = defaultdict(list)
        for row in all_rows:
            rows_by_decision_ts[str(row.decision_ts)].append(row)
        for decision_ts in sorted(rows_by_decision_ts):
            gate_values = {
                row.regime__benchmark_trend_gate
                for row in rows_by_decision_ts[decision_ts]
                if row.regime__benchmark_trend_gate is not None
            }
            if len(gate_values) > 1:
                raise ValueError("regime gate values must be consistent within one decision_ts")
            gate_value = next(iter(gate_values), 1)
            selection = resolve_ranked_basket_selection(
                ranked_rows=list(rows_by_decision_ts[decision_ts]),
                prior_selected_keys=prior_selected_keys,
                basket_target_count=int(prediction_summary.basket_target_count),
                turnover_policy_family=str(prediction_summary.turnover_policy_family or "full_refresh"),
                entry_rank_threshold=prediction_summary.entry_rank_threshold,
                exit_rank_threshold=prediction_summary.exit_rank_threshold,
                gate_value=gate_value,
                gate_off_behavior="hold_cash" if gate_value == 0 else None,
            )
            prior_selected_keys = set(selection.selected_keys)
            if decision_ts == latest_decision_ts:
                break
        if selection is None:
            raise ValueError("rule strategy execution planning found no latest decision selection")
        selected_symbols = [str(row.ticker) for row in selection.selected_rows]
        for index, row in enumerate(selection.selected_rows, start=1):
            target_weights_by_symbol[str(row.ticker)] = 1.0 / len(selection.selected_rows) if selection.selected_rows else 0.0
            selection_ranks_by_symbol[str(row.ticker)] = index
    else:
        decision_rows = [row for row in all_rows if row.decision_ts == latest_decision_ts]
        ranked_rows = sorted(
            decision_rows,
            key=lambda row: (-_resolve_row_score(prediction_summary, row), str(row.ticker), str(row.observation_id)),
        )
        selected_rows = ranked_rows[: int(prediction_summary.basket_target_count)]
        selected_symbols = [str(row.ticker) for row in selected_rows]
        for index, row in enumerate(selected_rows, start=1):
            target_weights_by_symbol[str(row.ticker)] = 1.0 / len(selected_rows) if selected_rows else 0.0
            selection_ranks_by_symbol[str(row.ticker)] = index

    all_symbols = sorted(set(current_positions) | set(selected_symbols))
    rows: list[_PlannedTargetRow] = []
    for symbol in all_symbols:
        price = planning_prices[symbol]
        target_weight = target_weights_by_symbol.get(symbol, 0.0)
        target_notional = total_equity * target_weight
        target_qty = int(target_notional // price) if target_weight > 0 else 0
        current_qty = int(current_positions.get(symbol, 0))
        delta_qty = target_qty - current_qty
        rows.append(
            _PlannedTargetRow(
                symbol=symbol,
                timeframe="1d",
                selection_rank=selection_ranks_by_symbol.get(symbol),
                target_weight=target_weight,
                planning_reference_price=price,
                target_qty=target_qty,
                current_qty=current_qty,
                delta_qty=delta_qty,
            )
        )
    return rows


def _resolve_row_score(prediction_summary, row) -> float:
    if prediction_summary.score_semantics == "ordinal_rank_long_only":
        if row.rank__momentum_score is None:
            raise ValueError("rank__momentum_score is required for rule strategy execution planning")
        return float(row.rank__momentum_score)
    target_column = prediction_summary.training_target_column or prediction_summary.label_column
    if target_column == "y__action_hold_monthly_return":
        value = row.pred__action_hold_monthly_return
    elif target_column == "y__forward_return_20":
        value = row.pred__forward_return_20
    else:
        value = row.pred__forward_return_5
    if value is None:
        raise ValueError("strategy-facing execution planning requires explicit prediction score")
    return float(value)


def _build_order_intents(
    *,
    execution_run_id: str,
    account_alias: str,
    prediction_artifact_id: str,
    simulation_run_id: str | None,
    prediction_summary,
    decision_ts: str,
    action_ts: str,
    target_rows: list[_PlannedTargetRow],
    broker: str,
) -> list[dict[str, Any]]:
    intents: list[dict[str, Any]] = []
    strategy_family = _resolve_strategy_family(prediction_summary)
    strategy_variant = _resolve_strategy_variant(prediction_summary)
    for row in target_rows:
        if row.delta_qty == 0:
            continue
        side = "BUY" if row.delta_qty > 0 else "SELL"
        qty = abs(int(row.delta_qty))
        if side == "BUY" and row.selection_rank is None:
            raise ValueError("buy intents require persisted selection_rank")
        order_intent_id = build_order_intent_id(
            execution_run_id=execution_run_id,
            symbol=row.symbol,
            side=side,
            action_ts=action_ts,
        )
        idempotency_key = build_idempotency_key(
            execution_run_id=execution_run_id,
            account_alias=account_alias,
            symbol=row.symbol,
            side=side,
            qty=qty,
            order_type=DEFAULT_ORDER_TYPE,
            time_in_force=DEFAULT_TIME_IN_FORCE,
            action_ts=action_ts,
        )
        client_order_id = build_client_order_id(
            symbol=row.symbol,
            side=side,
            idempotency_key=idempotency_key,
        )
        intents.append(
            {
                "order_intent_id": order_intent_id,
                "execution_run_id": execution_run_id,
                "prediction_artifact_id": prediction_artifact_id,
                "simulation_run_id": simulation_run_id,
                "strategy_family": strategy_family,
                "strategy_variant": strategy_variant,
                "account_alias": account_alias,
                "broker": broker,
                "symbol": row.symbol,
                "timeframe": row.timeframe,
                "selection_rank": row.selection_rank,
                "side": side,
                "qty": qty,
                "order_type": DEFAULT_ORDER_TYPE,
                "time_in_force": DEFAULT_TIME_IN_FORCE,
                "client_order_id": client_order_id,
                "idempotency_key": idempotency_key,
                "decision_ts": decision_ts,
                "action_ts": action_ts,
                "submit_not_before_ts": decision_ts,
                "submit_deadline_ts": action_ts,
                "intent_status": "queued",
                "intent_block_reason": None,
                "broker_payload_json": None,
            }
        )
    return intents


def _target_row_payload(execution_run_id: str, row: _PlannedTargetRow) -> dict[str, Any]:
    return {
        "execution_run_id": execution_run_id,
        "symbol": row.symbol,
        "timeframe": row.timeframe,
        "selection_rank": row.selection_rank,
        "target_weight": row.target_weight,
        "planning_reference_price": row.planning_reference_price,
        "target_qty": row.target_qty,
        "current_qty": row.current_qty,
        "delta_qty": row.delta_qty,
    }


def _content_hash_target_row_payload(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "execution_run_id": row["execution_run_id"],
        "symbol": row["symbol"],
        "timeframe": row["timeframe"],
        "selection_rank": row["selection_rank"],
        "target_weight": row["target_weight"],
        "planning_reference_price": row["planning_reference_price"],
        "target_qty": row["target_qty"],
        "current_qty": row["current_qty"],
        "delta_qty": row["delta_qty"],
    }


def _content_hash_order_intent_payload(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "order_intent_id": row["order_intent_id"],
        "execution_run_id": row["execution_run_id"],
        "prediction_artifact_id": row["prediction_artifact_id"],
        "simulation_run_id": row["simulation_run_id"],
        "strategy_family": row["strategy_family"],
        "strategy_variant": row["strategy_variant"],
        "account_alias": row["account_alias"],
        "broker": row["broker"],
        "symbol": row["symbol"],
        "timeframe": row["timeframe"],
        "selection_rank": row["selection_rank"],
        "side": row["side"],
        "qty": row["qty"],
        "order_type": row["order_type"],
        "time_in_force": row["time_in_force"],
        "client_order_id": row["client_order_id"],
        "idempotency_key": row["idempotency_key"],
        "decision_ts": row["decision_ts"],
        "action_ts": row["action_ts"],
        "submit_not_before_ts": row["submit_not_before_ts"],
        "submit_deadline_ts": row["submit_deadline_ts"],
    }


def _resolve_strategy_family(prediction_summary) -> str:
    if prediction_summary.ml_strategy_variant is not None:
        return "ml_strategy"
    return "rule_strategy"


def _resolve_strategy_variant(prediction_summary) -> str:
    if prediction_summary.ml_strategy_variant is not None:
        return str(prediction_summary.ml_strategy_variant)
    if prediction_summary.rule_strategy_variant is not None:
        return str(prediction_summary.rule_strategy_variant)
    raise ValueError("execution requires explicit strategy variant")


def _ensure_execution_account(
    conn,
    *,
    account_alias: str,
    broker: str,
    initial_cash: float | None,
) -> None:
    if broker != DEFAULT_BROKER:
        return
    row = conn.execute(
        """
        SELECT account_alias, broker, execution_environment, initial_cash_usd
        FROM execution_accounts
        WHERE account_alias = ?
        """,
        (account_alias,),
    ).fetchone()
    if row is None:
        if initial_cash is None:
            raise ValueError("new execution account requires --initial-cash")
        conn.execute(
            """
            INSERT INTO execution_accounts (
                account_alias,
                broker,
                execution_environment,
                base_currency,
                initial_cash_usd,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                account_alias,
                DEFAULT_BROKER,
                DEFAULT_EXECUTION_ENVIRONMENT,
                "USD",
                float(initial_cash),
                utc_now(),
            ),
        )
        return
    if row["broker"] != DEFAULT_BROKER or row["execution_environment"] != DEFAULT_EXECUTION_ENVIRONMENT:
        raise ValueError("existing execution account identity does not match fake_paper paper environment")
    if initial_cash is not None and float(row["initial_cash_usd"]) != float(initial_cash):
        raise ValueError("existing execution account initial_cash_usd does not match supplied initial cash")


def _persist_execution_run(conn, manifest: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO execution_runs (
            execution_run_id,
            prediction_artifact_id,
            simulation_run_id,
            account_alias,
            broker,
            execution_environment,
            decision_ts,
            action_ts,
            planning_reference_ts,
            planning_reference_price_basis,
            strategy_family,
            strategy_variant,
            score_semantics,
            basket_target_count,
            intent_count_total,
            blocked_intent_count_total,
            submission_status,
            reconciliation_status,
            content_hash,
            created_at,
            completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            manifest["execution_run_id"],
            manifest["prediction_artifact_id"],
            manifest.get("simulation_run_id"),
            manifest["account_alias"],
            manifest["broker"],
            manifest["execution_environment"],
            manifest["decision_ts"],
            manifest["action_ts"],
            manifest["planning_reference_ts"],
            manifest["planning_reference_price_basis"],
            manifest["strategy_family"],
            manifest["strategy_variant"],
            manifest["score_semantics"],
            manifest["basket_target_count"],
            manifest["intent_count_total"],
            manifest["blocked_intent_count_total"],
            manifest["submission_status"],
            manifest["reconciliation_status"],
            manifest["content_hash"],
            manifest["created_at"],
            manifest["completed_at"],
        ),
    )


def _persist_target_portfolio_rows(conn, rows: list[dict[str, Any]]) -> None:
    conn.executemany(
        """
        INSERT INTO target_portfolio_rows (
            execution_run_id,
            symbol,
            timeframe,
            selection_rank,
            target_weight,
            planning_reference_price,
            target_qty,
            current_qty,
            delta_qty
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                row["execution_run_id"],
                row["symbol"],
                row["timeframe"],
                row["selection_rank"],
                row["target_weight"],
                row["planning_reference_price"],
                row["target_qty"],
                row["current_qty"],
                row["delta_qty"],
            )
            for row in rows
        ],
    )


def _persist_order_intents(conn, rows: list[dict[str, Any]]) -> None:
    conn.executemany(
        """
        INSERT INTO order_intents (
            order_intent_id,
            execution_run_id,
            prediction_artifact_id,
            simulation_run_id,
            strategy_family,
            strategy_variant,
            account_alias,
            broker,
            symbol,
            timeframe,
            selection_rank,
            side,
            qty,
            order_type,
            time_in_force,
            client_order_id,
            idempotency_key,
            decision_ts,
            action_ts,
            submit_not_before_ts,
            submit_deadline_ts,
            intent_status,
            intent_block_reason,
            broker_payload_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                row["order_intent_id"],
                row["execution_run_id"],
                row["prediction_artifact_id"],
                row["simulation_run_id"],
                row["strategy_family"],
                row["strategy_variant"],
                row["account_alias"],
                row["broker"],
                row["symbol"],
                row["timeframe"],
                row["selection_rank"],
                row["side"],
                row["qty"],
                row["order_type"],
                row["time_in_force"],
                row["client_order_id"],
                row["idempotency_key"],
                row["decision_ts"],
                row["action_ts"],
                row["submit_not_before_ts"],
                row["submit_deadline_ts"],
                row["intent_status"],
                row["intent_block_reason"],
                row["broker_payload_json"],
            )
            for row in rows
        ],
    )


def _persist_execution_account_snapshot(conn, snapshot_record: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO execution_account_snapshots (
            execution_account_snapshot_id,
            execution_run_id,
            account_alias,
            broker,
            snapshot_phase,
            broker_account_id,
            observed_ts,
            cash_usd,
            buying_power_usd,
            open_order_count,
            positions_json,
            open_orders_json,
            account_raw_json,
            content_hash
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            snapshot_record["execution_account_snapshot_id"],
            snapshot_record["execution_run_id"],
            snapshot_record["account_alias"],
            snapshot_record["broker"],
            snapshot_record["snapshot_phase"],
            snapshot_record.get("broker_account_id"),
            snapshot_record["observed_ts"],
            snapshot_record.get("cash_usd"),
            snapshot_record.get("buying_power_usd"),
            snapshot_record["open_order_count"],
            json.dumps(snapshot_record["positions"], sort_keys=True),
            json.dumps(snapshot_record["open_orders"], sort_keys=True),
            json.dumps(snapshot_record["account_raw"], sort_keys=True),
            snapshot_record["content_hash"],
        ),
    )


def _validate_order_intent_row(row: dict[str, Any]) -> str | None:
    if int(row["qty"]) <= 0:
        return "qty_must_be_positive"
    if row["side"] not in {"BUY", "SELL"}:
        return "unsupported_side"
    if row["side"] == "BUY" and row["selection_rank"] is None:
        return "buy_missing_selection_rank"
    return None


def _verify_execution_run_planning_state(
    db_path: str,
    execution_run_id: str,
    manifest: dict[str, Any],
) -> None:
    with get_connection(db_path) as conn:
        run_row = conn.execute(
            """
            SELECT
                prediction_artifact_id,
                simulation_run_id,
                account_alias,
                broker,
                execution_environment,
                decision_ts,
                action_ts,
                planning_reference_ts,
                planning_reference_price_basis,
                strategy_family,
                strategy_variant,
                score_semantics,
                basket_target_count,
                content_hash
            FROM execution_runs
            WHERE execution_run_id = ?
            """,
            (execution_run_id,),
        ).fetchone()
        if run_row is None:
            raise ValueError("execution_run_id is required")
        target_rows = [
            dict(row)
            for row in conn.execute(
                """
                SELECT
                    execution_run_id,
                    symbol,
                    timeframe,
                    selection_rank,
                    target_weight,
                    planning_reference_price,
                    target_qty,
                    current_qty,
                    delta_qty
                FROM target_portfolio_rows
                WHERE execution_run_id = ?
                ORDER BY symbol ASC
                """,
                (execution_run_id,),
            ).fetchall()
        ]
        order_intents = [
            dict(row)
            for row in conn.execute(
                """
                SELECT
                    order_intent_id,
                    execution_run_id,
                    prediction_artifact_id,
                    simulation_run_id,
                    strategy_family,
                    strategy_variant,
                    account_alias,
                    broker,
                    symbol,
                    timeframe,
                    selection_rank,
                    side,
                    qty,
                    order_type,
                    time_in_force,
                    client_order_id,
                    idempotency_key,
                    decision_ts,
                    action_ts,
                    submit_not_before_ts,
                    submit_deadline_ts
                FROM order_intents
                WHERE execution_run_id = ?
                ORDER BY symbol ASC
                """,
                (execution_run_id,),
            ).fetchall()
        ]

    run_payload = dict(run_row)
    expected_hash = build_execution_run_content_hash(
        prediction_artifact_id=str(run_payload["prediction_artifact_id"]),
        simulation_run_id=run_payload["simulation_run_id"],
        account_alias=str(run_payload["account_alias"]),
        broker=str(run_payload["broker"]),
        execution_environment=str(run_payload["execution_environment"]),
        decision_ts=str(run_payload["decision_ts"]),
        action_ts=str(run_payload["action_ts"]),
        planning_reference_ts=str(run_payload["planning_reference_ts"]),
        planning_reference_price_basis=str(run_payload["planning_reference_price_basis"]),
        strategy_family=str(run_payload["strategy_family"]),
        strategy_variant=str(run_payload["strategy_variant"]),
        score_semantics=str(run_payload["score_semantics"]),
        basket_target_count=run_payload["basket_target_count"],
        target_portfolio_rows=[_content_hash_target_row_payload(row) for row in target_rows],
        order_intents=[_content_hash_order_intent_payload(row) for row in order_intents],
    )
    stored_hash = str(run_payload["content_hash"])
    if expected_hash != stored_hash:
        raise ValueError("execution run journal does not match stored content_hash")
    if str(manifest["content_hash"]) != stored_hash:
        raise ValueError("execution run manifest does not match stored content_hash")


def _build_broker_payload(*, manifest: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    if manifest["broker"] == "alpaca":
        return {
            "symbol": row["symbol"],
            "side": str(row["side"]).lower(),
            "type": DEFAULT_ORDER_TYPE,
            "time_in_force": DEFAULT_TIME_IN_FORCE,
            "qty": int(row["qty"]),
            "client_order_id": row["client_order_id"],
        }
    if manifest["broker"] == "ibkr":
        return {
            "acctId": manifest["account_alias"],
            "ticker": row["symbol"],
            "side": row["side"],
            "orderType": "MKT",
            "tif": "OPG",
            "quantity": int(row["qty"]),
            "cOID": row["client_order_id"],
            "outsideRTH": False,
        }
    return _build_fake_broker_payload(manifest=manifest, row=row)


def _build_fake_broker_payload(*, manifest: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    return {
        "broker": manifest["broker"],
        "execution_environment": manifest["execution_environment"],
        "symbol": row["symbol"],
        "side": row["side"],
        "qty": int(row["qty"]),
        "order_type": DEFAULT_ORDER_TYPE,
        "time_in_force": DEFAULT_TIME_IN_FORCE,
        "client_order_id": row["client_order_id"],
        "decision_ts": manifest["decision_ts"],
        "action_ts": manifest["action_ts"],
    }


def _capture_alpaca_account_snapshot(
    *,
    adapter: AlpacaPaperAdapter,
    execution_run_id: str,
    account_alias: str,
    snapshot_phase: str,
) -> dict[str, Any]:
    observed_ts = utc_now()
    snapshot = adapter.capture_account_snapshot()
    return {
        "execution_account_snapshot_id": build_execution_account_snapshot_id(
            execution_run_id=execution_run_id,
            snapshot_phase=snapshot_phase,
            observed_ts=observed_ts,
        ),
        "execution_run_id": execution_run_id,
        "account_alias": account_alias,
        "broker": "alpaca",
        "snapshot_phase": snapshot_phase,
        "broker_account_id": snapshot.get("broker_account_id"),
        "observed_ts": observed_ts,
        "cash_usd": snapshot.get("cash_usd"),
        "buying_power_usd": snapshot.get("buying_power_usd"),
        "open_order_count": len(snapshot.get("open_orders", [])),
        "positions": snapshot.get("positions", []),
        "open_orders": snapshot.get("open_orders", []),
        "account_raw": snapshot.get("account_raw", {}),
        "content_hash": sha256_json(
            {
                "execution_run_id": execution_run_id,
                "snapshot_phase": snapshot_phase,
                "broker_account_id": snapshot.get("broker_account_id"),
                "cash_usd": snapshot.get("cash_usd"),
                "buying_power_usd": snapshot.get("buying_power_usd"),
                "positions": snapshot.get("positions", []),
                "open_orders": snapshot.get("open_orders", []),
            }
        ),
    }


def _capture_ibkr_account_snapshot(
    *,
    adapter: IBKRPaperAdapter,
    execution_run_id: str,
    account_alias: str,
    snapshot_phase: str,
) -> dict[str, Any]:
    observed_ts = utc_now()
    snapshot = adapter.capture_account_snapshot()
    return {
        "execution_account_snapshot_id": build_execution_account_snapshot_id(
            execution_run_id=execution_run_id,
            snapshot_phase=snapshot_phase,
            observed_ts=observed_ts,
        ),
        "execution_run_id": execution_run_id,
        "account_alias": account_alias,
        "broker": "ibkr",
        "snapshot_phase": snapshot_phase,
        "broker_account_id": snapshot.get("broker_account_id"),
        "observed_ts": observed_ts,
        "cash_usd": snapshot.get("cash_usd"),
        "buying_power_usd": snapshot.get("buying_power_usd"),
        "open_order_count": len(snapshot.get("open_orders", [])),
        "positions": snapshot.get("positions", []),
        "open_orders": snapshot.get("open_orders", []),
        "account_raw": snapshot.get("account_raw", {}),
        "content_hash": sha256_json(
            {
                "execution_run_id": execution_run_id,
                "snapshot_phase": snapshot_phase,
                "broker_account_id": snapshot.get("broker_account_id"),
                "cash_usd": snapshot.get("cash_usd"),
                "buying_power_usd": snapshot.get("buying_power_usd"),
                "positions": snapshot.get("positions", []),
                "open_orders": snapshot.get("open_orders", []),
            }
        ),
    }


def _positions_from_snapshot(snapshot_record: dict[str, Any]) -> dict[str, int]:
    positions: dict[str, int] = {}
    for row in snapshot_record.get("positions", []):
        symbol = str(row.get("symbol") or "")
        if not symbol:
            continue
        qty_value = row.get("qty") if row.get("qty") is not None else row.get("position")
        qty = int(float(qty_value)) if qty_value is not None else 0
        if qty != 0:
            positions[symbol] = qty
    return positions


def _detect_open_order_conflicts(
    *,
    open_orders: list[dict[str, Any]],
    order_intents: list[dict[str, Any]],
    managed_client_order_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    if managed_client_order_ids is None:
        managed_client_order_ids = set()
    touched_sides = {str(row["symbol"]): str(row["side"]).upper() for row in order_intents}
    conflicts: list[dict[str, Any]] = []
    for order in open_orders:
        symbol = str(order.get("symbol") or "")
        if symbol not in touched_sides:
            continue
        client_order_id = str(order.get("client_order_id") or "")
        if client_order_id in managed_client_order_ids:
            continue
        broker_side = str(order.get("side") or "").upper()
        intended_side = touched_sides[symbol]
        conflicts.append(
            {
                "symbol": symbol,
                "conflict_type": "same_side" if broker_side == intended_side else "opposite_side",
                "broker_side": broker_side,
                "intended_side": intended_side,
                "broker_order_id": order.get("id"),
                "client_order_id": client_order_id or None,
            }
        )
    return conflicts


def _validate_repo_submit_precheck(*, manifest: dict[str, Any], row: dict[str, Any]) -> str | None:
    if row["order_type"] != DEFAULT_ORDER_TYPE or row["time_in_force"] != DEFAULT_TIME_IN_FORCE:
        return REJECTION_CODE_REPO_UNSUPPORTED_ORDER_SURFACE
    if manifest["broker"] == "alpaca" and _is_after_repo_opg_cutoff(manifest["action_ts"]):
        return REJECTION_CODE_REPO_PRECHECK_OPG_WINDOW
    return None


def _is_after_repo_opg_cutoff(action_ts: str) -> bool:
    action_dt_utc = _parse_utc_timestamp(action_ts)
    now_utc = datetime.now(UTC)
    return now_utc >= action_dt_utc - timedelta(minutes=2)


def _parse_utc_timestamp(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def _resolve_ambiguous_alpaca_submit(
    *,
    adapter: AlpacaPaperAdapter,
    client_order_id: str,
) -> dict[str, Any] | None:
    try:
        return adapter.get_order_by_client_order_id(client_order_id)
    except AlpacaNotFoundError:
        return None
    except AlpacaTransportError:
        return None


def _insert_rejected_execution_result(
    *,
    conn,
    execution_run_id: str,
    order_intent_id: str,
    broker: str,
    account_id: str,
    client_order_id: str,
    requested_qty: int,
    rejection_origin: str,
    rejection_code: str,
    rejection_message: str,
    broker_payload: dict[str, Any],
) -> None:
    failed_ts = utc_now()
    execution_result_id = build_execution_result_id(
        order_intent_id=order_intent_id,
        client_order_id=client_order_id,
    )
    conn.execute(
        """
        INSERT INTO execution_results (
            execution_result_id,
            execution_run_id,
            order_intent_id,
            broker,
            account_id,
            broker_order_id,
            client_order_id,
            submitted_ts,
            accepted_ts,
            last_update_ts,
            terminal_ts,
            execution_status,
            rejection_origin,
            rejection_code,
            rejection_message,
            requested_qty,
            filled_qty,
            filled_avg_price,
            filled_notional_usd,
            broker_raw_json,
            reconciliation_status,
            result_hash
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            execution_result_id,
            execution_run_id,
            order_intent_id,
            broker,
            account_id,
            None,
            client_order_id,
            failed_ts,
            None,
            failed_ts,
            failed_ts,
            "failed",
            rejection_origin,
            rejection_code,
            rejection_message,
            requested_qty,
            0,
            None,
            None,
            json.dumps(broker_payload, sort_keys=True),
            "reconciled",
            _build_result_hash(
                execution_status="failed",
                broker_order_id=None,
                client_order_id=client_order_id,
                requested_qty=requested_qty,
                filled_qty=0,
                filled_avg_price=None,
                rejection_origin=rejection_origin,
            ),
        ),
    )
    event_type = "repo_rejected_before_broker" if rejection_origin == REJECTION_ORIGIN_REPO else "broker_rejected"
    _insert_execution_event(
        conn,
        execution_result_id=execution_result_id,
        execution_run_id=execution_run_id,
        order_intent_id=order_intent_id,
        event_ts=failed_ts,
        event_type=event_type,
        from_status=None,
        to_status="failed",
        event_dedupe_key=_build_event_dedupe_key(
            broker_order_id=None,
            event_type=event_type,
            to_status="failed",
            event_ts=failed_ts,
            payload={
                "rejection_origin": rejection_origin,
                "rejection_code": rejection_code,
            },
        ),
        event_payload={
            "rejection_origin": rejection_origin,
            "rejection_code": rejection_code,
            "rejection_message": rejection_message,
        },
    )


def _get_alpaca_adapter(account_alias: str) -> AlpacaPaperAdapter:
    return AlpacaPaperAdapter(account_alias=account_alias)


def _get_ibkr_adapter(account_alias: str) -> IBKRPaperAdapter:
    return IBKRPaperAdapter(account_alias=account_alias)


def _fetch_alpaca_order_for_result(
    *,
    adapter: AlpacaPaperAdapter,
    row: dict[str, Any],
) -> dict[str, Any] | None:
    broker_order_id = str(row.get("broker_order_id") or "")
    if broker_order_id:
        try:
            return adapter.get_order_by_id(broker_order_id)
        except AlpacaNotFoundError:
            pass
        except AlpacaTransportError:
            return None
    try:
        return adapter.get_order_by_client_order_id(str(row["client_order_id"]))
    except AlpacaNotFoundError:
        return None
    except AlpacaTransportError:
        return None


def _fetch_ibkr_order_for_result(
    *,
    adapter: IBKRPaperAdapter,
    row: dict[str, Any],
) -> dict[str, Any] | None:
    broker_order_id = str(row.get("broker_order_id") or "")
    if broker_order_id:
        try:
            return adapter.get_order_by_id(broker_order_id)
        except IBKRNotFoundError:
            pass
        except IBKRTransportError:
            return None
    try:
        return adapter.get_order_by_client_order_id(str(row["client_order_id"]))
    except IBKRNotFoundError:
        return None
    except IBKRTransportError:
        return None


def _upsert_alpaca_execution_result(
    *,
    conn,
    execution_run_id: str,
    order_intent_id: str,
    account_id: str,
    client_order_id: str,
    requested_qty: int,
    broker_order: dict[str, Any],
    event_ts: str,
    prior_status: str | None,
) -> None:
    broker_order_id = str(broker_order.get("id") or "")
    broker_status = str(broker_order.get("status") or "submitted")
    projected_status = _map_alpaca_status(broker_status, requested_qty=requested_qty, broker_order=broker_order)
    cumulative_filled_qty = int(float(broker_order.get("filled_qty") or 0))
    filled_avg_price = (
        None if broker_order.get("filled_avg_price") in {None, ""} else float(broker_order.get("filled_avg_price"))
    )
    existing = conn.execute(
        """
        SELECT execution_result_id, execution_status
        FROM execution_results
        WHERE order_intent_id = ? AND client_order_id = ?
        LIMIT 1
        """,
        (order_intent_id, client_order_id),
    ).fetchone()
    if existing is None:
        execution_result_id = build_execution_result_id(
            order_intent_id=order_intent_id,
            client_order_id=client_order_id,
        )
        submitted_ts = str(broker_order.get("submitted_at") or event_ts)
        accepted_ts = str(broker_order.get("created_at") or submitted_ts)
        terminal_ts = event_ts if projected_status in {"filled", "cancelled", "failed"} else None
        conn.execute(
            """
            INSERT INTO execution_results (
                execution_result_id,
                execution_run_id,
                order_intent_id,
                broker,
                account_id,
                broker_order_id,
                client_order_id,
                submitted_ts,
                accepted_ts,
                last_update_ts,
                terminal_ts,
                execution_status,
                rejection_origin,
                rejection_code,
                rejection_message,
                requested_qty,
                filled_qty,
                filled_avg_price,
                filled_notional_usd,
                broker_raw_json,
                reconciliation_status,
                result_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                execution_result_id,
                execution_run_id,
                order_intent_id,
                "alpaca",
                account_id,
                broker_order_id or None,
                client_order_id,
                submitted_ts,
                accepted_ts,
                event_ts,
                terminal_ts,
                projected_status,
                _broker_rejection_origin_for_status(projected_status),
                "broker_submit_rejected" if projected_status == "failed" else None,
                str(broker_order.get("reject_reason") or "") or None,
                requested_qty,
                cumulative_filled_qty,
                filled_avg_price,
                None if filled_avg_price is None else cumulative_filled_qty * filled_avg_price,
                json.dumps(broker_order, sort_keys=True),
                "reconciled" if projected_status in {"filled", "cancelled", "failed"} else "unreconciled",
                _build_result_hash(
                    execution_status=projected_status,
                    broker_order_id=broker_order_id or None,
                    client_order_id=client_order_id,
                    requested_qty=requested_qty,
                    filled_qty=cumulative_filled_qty,
                    filled_avg_price=filled_avg_price,
                    rejection_origin=_broker_rejection_origin_for_status(projected_status),
                ),
            ),
        )
    else:
        execution_result_id = str(existing["execution_result_id"])
        terminal_ts = event_ts if projected_status in {"filled", "cancelled", "failed"} else None
        conn.execute(
            """
            UPDATE execution_results
            SET broker_order_id = ?,
                last_update_ts = ?,
                terminal_ts = ?,
                execution_status = ?,
                rejection_origin = ?,
                rejection_code = ?,
                rejection_message = ?,
                filled_qty = ?,
                filled_avg_price = ?,
                filled_notional_usd = ?,
                broker_raw_json = ?,
                reconciliation_status = ?,
                result_hash = ?
            WHERE execution_result_id = ?
            """,
            (
                broker_order_id or None,
                event_ts,
                terminal_ts,
                projected_status,
                _broker_rejection_origin_for_status(projected_status),
                "broker_submit_rejected" if projected_status == "failed" else None,
                str(broker_order.get("reject_reason") or "") or None,
                cumulative_filled_qty,
                filled_avg_price,
                None if filled_avg_price is None else cumulative_filled_qty * filled_avg_price,
                json.dumps(broker_order, sort_keys=True),
                "reconciled" if projected_status in {"filled", "cancelled", "failed"} else "unreconciled",
                _build_result_hash(
                    execution_status=projected_status,
                    broker_order_id=broker_order_id or None,
                    client_order_id=client_order_id,
                    requested_qty=requested_qty,
                    filled_qty=cumulative_filled_qty,
                    filled_avg_price=filled_avg_price,
                    rejection_origin=_broker_rejection_origin_for_status(projected_status),
                ),
                execution_result_id,
            ),
        )

    _upsert_alpaca_fill_projection(
        conn=conn,
        execution_result_id=execution_result_id,
        execution_run_id=execution_run_id,
        order_intent_id=order_intent_id,
        account_id=account_id,
        broker_order=broker_order,
        client_order_id=client_order_id,
        event_ts=event_ts,
    )
    if prior_status != projected_status:
        _insert_execution_event(
            conn,
            execution_result_id=execution_result_id,
            execution_run_id=execution_run_id,
            order_intent_id=order_intent_id,
            event_ts=event_ts,
            event_type=_event_type_for_projected_status(projected_status),
            from_status=prior_status,
            to_status=projected_status,
            event_dedupe_key=_build_event_dedupe_key(
                broker_order_id=broker_order_id or None,
                event_type=_event_type_for_projected_status(projected_status),
                to_status=projected_status,
                event_ts=str(
                    broker_order.get("updated_at")
                    or broker_order.get("submitted_at")
                    or event_ts
                ),
                payload={
                    "filled_qty": cumulative_filled_qty,
                    "filled_avg_price": filled_avg_price,
                    "status": broker_status,
                },
            ),
            event_payload={
                "broker_status": broker_status,
                "filled_qty": cumulative_filled_qty,
                "filled_avg_price": filled_avg_price,
                "broker_order_id": broker_order_id or None,
            },
        )


def _upsert_ibkr_execution_result(
    *,
    conn,
    execution_run_id: str,
    order_intent_id: str,
    account_id: str,
    client_order_id: str,
    requested_qty: int,
    broker_order: dict[str, Any],
    event_ts: str,
    prior_status: str | None,
) -> None:
    broker_order_id = str(broker_order.get("id") or "")
    existing = conn.execute(
        """
        SELECT execution_result_id
        FROM execution_results
        WHERE order_intent_id = ? AND client_order_id = ?
        LIMIT 1
        """,
        (order_intent_id, client_order_id),
    ).fetchone()
    if existing is None:
        execution_result_id = build_execution_result_id(
            order_intent_id=order_intent_id,
            client_order_id=client_order_id,
        )
        submitted_ts = str(broker_order.get("submitted_at") or event_ts)
        accepted_ts = str(broker_order.get("created_at") or submitted_ts)
        conn.execute(
            """
            INSERT INTO execution_results (
                execution_result_id,
                execution_run_id,
                order_intent_id,
                broker,
                account_id,
                broker_order_id,
                client_order_id,
                submitted_ts,
                accepted_ts,
                last_update_ts,
                terminal_ts,
                execution_status,
                rejection_origin,
                rejection_code,
                rejection_message,
                requested_qty,
                filled_qty,
                filled_avg_price,
                filled_notional_usd,
                broker_raw_json,
                reconciliation_status,
                result_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                execution_result_id,
                execution_run_id,
                order_intent_id,
                "ibkr",
                account_id,
                broker_order_id or None,
                client_order_id,
                submitted_ts,
                accepted_ts,
                event_ts,
                None,
                "submitted",
                None,
                None,
                None,
                requested_qty,
                0,
                None,
                None,
                json.dumps(broker_order, sort_keys=True),
                "unreconciled",
                _build_result_hash(
                    execution_status="submitted",
                    broker_order_id=broker_order_id or None,
                    client_order_id=client_order_id,
                    requested_qty=requested_qty,
                    filled_qty=0,
                    filled_avg_price=None,
                    rejection_origin=None,
                ),
            ),
        )
    else:
        execution_result_id = str(existing["execution_result_id"])

    _upsert_ibkr_fill_projection(
        conn=conn,
        execution_result_id=execution_result_id,
        execution_run_id=execution_run_id,
        order_intent_id=order_intent_id,
        account_id=account_id,
        broker_order=broker_order,
    )
    fill_projection = _project_execution_result_fills(conn, execution_result_id=execution_result_id)
    projected_status = _map_ibkr_status(
        broker_status=str(broker_order.get("status") or "Submitted"),
        requested_qty=requested_qty,
        cumulative_filled_qty=fill_projection["filled_qty"],
    )
    terminal_ts = event_ts if projected_status in {"filled", "cancelled", "failed"} else None
    conn.execute(
        """
        UPDATE execution_results
        SET broker_order_id = ?,
            last_update_ts = ?,
            terminal_ts = ?,
            execution_status = ?,
            rejection_origin = ?,
            rejection_code = ?,
            rejection_message = ?,
            filled_qty = ?,
            filled_avg_price = ?,
            filled_notional_usd = ?,
            broker_raw_json = ?,
            reconciliation_status = ?,
            result_hash = ?
        WHERE execution_result_id = ?
        """,
        (
            broker_order_id or None,
            event_ts,
            terminal_ts,
            projected_status,
            _broker_rejection_origin_for_status(projected_status),
            "broker_submit_rejected" if projected_status == "failed" else None,
            str(broker_order.get("reject_reason") or "") or None,
            fill_projection["filled_qty"],
            fill_projection["filled_avg_price"],
            fill_projection["filled_notional_usd"],
            json.dumps(broker_order, sort_keys=True),
            "reconciled" if projected_status in {"filled", "cancelled", "failed"} else "unreconciled",
            _build_result_hash(
                execution_status=projected_status,
                broker_order_id=broker_order_id or None,
                client_order_id=client_order_id,
                requested_qty=requested_qty,
                filled_qty=fill_projection["filled_qty"],
                filled_avg_price=fill_projection["filled_avg_price"],
                rejection_origin=_broker_rejection_origin_for_status(projected_status),
            ),
            execution_result_id,
        ),
    )
    if prior_status != projected_status:
        _insert_execution_event(
            conn,
            execution_result_id=execution_result_id,
            execution_run_id=execution_run_id,
            order_intent_id=order_intent_id,
            event_ts=event_ts,
            event_type=_event_type_for_projected_status(projected_status),
            from_status=prior_status,
            to_status=projected_status,
            event_dedupe_key=_build_event_dedupe_key(
                broker_order_id=broker_order_id or None,
                event_type=_event_type_for_projected_status(projected_status),
                to_status=projected_status,
                event_ts=str(broker_order.get("updated_at") or event_ts),
                payload={
                    "filled_qty": fill_projection["filled_qty"],
                    "filled_avg_price": fill_projection["filled_avg_price"],
                    "status": broker_order.get("status"),
                },
            ),
            event_payload={
                "broker_status": broker_order.get("status"),
                "filled_qty": fill_projection["filled_qty"],
                "filled_avg_price": fill_projection["filled_avg_price"],
                "broker_order_id": broker_order_id or None,
            },
        )


def _upsert_ibkr_fill_projection(
    *,
    conn,
    execution_result_id: str,
    execution_run_id: str,
    order_intent_id: str,
    account_id: str,
    broker_order: dict[str, Any],
) -> None:
    for fill in broker_order.get("fills", []):
        fill_ts = str(fill.get("fill_ts") or broker_order.get("updated_at") or utc_now())
        broker_fill_id = str(fill.get("broker_fill_id") or "") or None
        fill_quantity = int(fill.get("fill_quantity") or 0)
        if fill_quantity <= 0:
            continue
        fill_payload = {
            "broker_order_id": broker_order.get("id"),
            "broker_fill_id": broker_fill_id,
            "fill_ts": fill_ts,
            "fill_price": fill.get("fill_price"),
            "fill_quantity": fill_quantity,
        }
        _insert_execution_fill(
            conn,
            execution_result_id=execution_result_id,
            execution_run_id=execution_run_id,
            order_intent_id=order_intent_id,
            account_alias=account_id,
            symbol=str(broker_order.get("symbol") or ""),
            side=str(broker_order.get("side") or "").upper(),
            fill_ts=fill_ts,
            broker_fill_id=broker_fill_id,
            fill_dedupe_key=broker_fill_id or sha256_json(fill_payload),
            fill_price=float(fill.get("fill_price") or 0.0),
            fill_quantity=fill_quantity,
        )


def _project_execution_result_fills(conn, *, execution_result_id: str) -> dict[str, Any]:
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(fill_quantity), 0) AS filled_qty,
            COALESCE(SUM(fill_notional_usd), 0.0) AS filled_notional_usd
        FROM execution_fills
        WHERE execution_result_id = ?
        """,
        (execution_result_id,),
    ).fetchone()
    filled_qty = int(row["filled_qty"] or 0)
    filled_notional_usd = float(row["filled_notional_usd"] or 0.0)
    filled_avg_price = None if filled_qty <= 0 else filled_notional_usd / filled_qty
    return {
        "filled_qty": filled_qty,
        "filled_avg_price": filled_avg_price,
        "filled_notional_usd": None if filled_qty <= 0 else filled_notional_usd,
    }


def _upsert_alpaca_fill_projection(
    *,
    conn,
    execution_result_id: str,
    execution_run_id: str,
    order_intent_id: str,
    account_id: str,
    broker_order: dict[str, Any],
    client_order_id: str,
    event_ts: str,
) -> None:
    cumulative_filled_qty = int(float(broker_order.get("filled_qty") or 0))
    if cumulative_filled_qty <= 0:
        return
    existing_qty = conn.execute(
        """
        SELECT COALESCE(SUM(fill_quantity), 0) AS total_qty
        FROM execution_fills
        WHERE execution_result_id = ?
        """,
        (execution_result_id,),
    ).fetchone()["total_qty"]
    delta_qty = cumulative_filled_qty - int(existing_qty or 0)
    if delta_qty <= 0:
        return
    filled_avg_price = broker_order.get("filled_avg_price")
    fill_price = float(filled_avg_price) if filled_avg_price not in {None, ""} else 0.0
    broker_order_id = str(broker_order.get("id") or "")
    dedupe_payload = {
        "broker_order_id": broker_order_id,
        "client_order_id": client_order_id,
        "cumulative_filled_qty": cumulative_filled_qty,
        "filled_avg_price": filled_avg_price,
        "updated_at": broker_order.get("updated_at"),
    }
    _insert_execution_fill(
        conn,
        execution_result_id=execution_result_id,
        execution_run_id=execution_run_id,
        order_intent_id=order_intent_id,
        account_alias=account_id,
        symbol=str(broker_order.get("symbol") or ""),
        side=str(broker_order.get("side") or "").upper(),
        fill_ts=str(broker_order.get("updated_at") or event_ts),
        broker_fill_id=broker_order_id or None,
        fill_dedupe_key=sha256_json(dedupe_payload),
        fill_price=fill_price,
        fill_quantity=delta_qty,
    )


def _map_alpaca_status(
    broker_status: str,
    *,
    requested_qty: int,
    broker_order: dict[str, Any],
) -> str:
    normalized = broker_status.lower()
    if normalized == "partially_filled":
        return "partial_fill"
    if normalized == "filled":
        return "filled"
    if normalized in {"canceled", "expired"}:
        return "cancelled"
    if normalized in {"rejected", "suspended", "stopped"}:
        return "failed"
    if int(float(broker_order.get("filled_qty") or 0)) >= requested_qty > 0:
        return "filled"
    return "submitted"


def _map_ibkr_status(
    *,
    broker_status: str,
    requested_qty: int,
    cumulative_filled_qty: int,
) -> str:
    normalized = broker_status.strip().lower()
    if cumulative_filled_qty >= requested_qty > 0:
        return "filled"
    if "cancel" in normalized:
        return "cancelled"
    if normalized in {"inactive", "rejected", "api_cancelled", "api_pending_cancel"}:
        return "failed"
    if cumulative_filled_qty > 0:
        return "partial_fill"
    return "submitted"


def _event_type_for_projected_status(projected_status: str) -> str:
    if projected_status == "partial_fill":
        return "partial_fill"
    if projected_status == "filled":
        return "filled"
    if projected_status == "cancelled":
        return "cancelled"
    if projected_status == "failed":
        return "broker_rejected"
    return "submitted"


def _broker_rejection_origin_for_status(projected_status: str) -> str | None:
    if projected_status == "failed":
        return REJECTION_ORIGIN_BROKER
    return None


def _build_event_dedupe_key(
    *,
    broker_order_id: str | None,
    event_type: str,
    to_status: str,
    event_ts: str,
    payload: dict[str, Any],
) -> str:
    return sha256_json(
        {
            "broker_order_id": broker_order_id,
            "event_type": event_type,
            "to_status": to_status,
            "event_ts": event_ts,
            "payload": payload,
        }
    )


def _insert_execution_event(
    conn,
    *,
    execution_result_id: str,
    execution_run_id: str,
    order_intent_id: str,
    event_ts: str,
    event_type: str,
    from_status: str | None,
    to_status: str,
    event_dedupe_key: str,
    event_payload: dict[str, Any],
) -> None:
    existing = conn.execute(
        """
        SELECT execution_event_id
        FROM execution_events
        WHERE execution_result_id = ? AND event_dedupe_key = ?
        LIMIT 1
        """,
        (execution_result_id, event_dedupe_key),
    ).fetchone()
    if existing is not None:
        return
    sequence_index = conn.execute(
        """
        SELECT COUNT(*) AS count_total
        FROM execution_events
        WHERE execution_result_id = ?
        """,
        (execution_result_id,),
    ).fetchone()["count_total"]
    execution_event_id = build_execution_event_id(
        execution_result_id=execution_result_id,
        event_type=event_type,
        event_ts=event_ts,
        sequence_index=int(sequence_index),
    )
    conn.execute(
        """
        INSERT INTO execution_events (
            execution_event_id,
            execution_result_id,
            execution_run_id,
            order_intent_id,
            event_ts,
            event_type,
            from_status,
            to_status,
            event_dedupe_key,
            event_payload_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            execution_event_id,
            execution_result_id,
            execution_run_id,
            order_intent_id,
            event_ts,
            event_type,
            from_status,
            to_status,
            event_dedupe_key,
            json.dumps(event_payload, sort_keys=True),
        ),
    )


def _insert_execution_fill(
    conn,
    *,
    execution_result_id: str,
    execution_run_id: str,
    order_intent_id: str,
    account_alias: str,
    symbol: str,
    side: str,
    fill_ts: str,
    broker_fill_id: str | None,
    fill_dedupe_key: str,
    fill_price: float,
    fill_quantity: int,
) -> None:
    existing = conn.execute(
        """
        SELECT execution_fill_id
        FROM execution_fills
        WHERE execution_result_id = ? AND fill_dedupe_key = ?
        LIMIT 1
        """,
        (execution_result_id, fill_dedupe_key),
    ).fetchone()
    if existing is not None:
        return
    sequence_index = conn.execute(
        """
        SELECT COUNT(*) AS count_total
        FROM execution_fills
        WHERE execution_result_id = ?
        """,
        (execution_result_id,),
    ).fetchone()["count_total"]
    execution_fill_id = build_execution_fill_id(
        execution_result_id=execution_result_id,
        fill_ts=fill_ts,
        sequence_index=int(sequence_index),
    )
    fill_notional = float(fill_price) * int(fill_quantity)
    conn.execute(
        """
        INSERT INTO execution_fills (
            execution_fill_id,
            execution_result_id,
            execution_run_id,
            order_intent_id,
            account_alias,
            symbol,
            side,
            fill_ts,
            broker_fill_id,
            fill_dedupe_key,
            fill_price,
            fill_quantity,
            fill_notional_usd
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            execution_fill_id,
            execution_result_id,
            execution_run_id,
            order_intent_id,
            account_alias,
            symbol,
            side,
            fill_ts,
            broker_fill_id,
            fill_dedupe_key,
            fill_price,
            fill_quantity,
            fill_notional,
        ),
    )


def _reconcile_sell(
    *,
    conn,
    row: dict[str, Any],
    current_cash: float,
    current_positions: dict[str, int],
    parent_rows_by_symbol: dict[str, dict[str, dict[str, Any]]],
    action_ts: str,
) -> tuple[float, dict[str, int]]:
    symbol = str(row["symbol"])
    action_row = parent_rows_by_symbol.get(symbol, {}).get(action_ts)
    if action_row is None or action_row.get("open") is None or float(action_row["open"]) <= 0:
        return _mark_execution_failed(
            conn=conn,
            row=row,
            rejection_code=REJECTION_CODE_MISSING_ACTION_OPEN,
            rejection_message="raw open at action_ts is missing or invalid",
            current_cash=current_cash,
            current_positions=current_positions,
        )
    fill_qty = int(row["qty"])
    if current_positions.get(symbol, 0) < fill_qty:
        raise ValueError("sell quantity exceeds current fake-paper position")
    fill_price = float(action_row["open"])
    fill_ts = utc_now()
    current_positions = dict(current_positions)
    current_positions[symbol] = current_positions.get(symbol, 0) - fill_qty
    if current_positions[symbol] == 0:
        current_positions.pop(symbol)
    current_cash += fill_price * fill_qty
    _finalize_execution_fill(
        conn=conn,
        row=row,
        fill_ts=fill_ts,
        fill_price=fill_price,
        fill_qty=fill_qty,
    )
    return current_cash, current_positions


def _reconcile_buy(
    *,
    conn,
    row: dict[str, Any],
    current_cash: float,
    current_positions: dict[str, int],
    parent_rows_by_symbol: dict[str, dict[str, dict[str, Any]]],
    action_ts: str,
) -> tuple[float, dict[str, int]]:
    symbol = str(row["symbol"])
    action_row = parent_rows_by_symbol.get(symbol, {}).get(action_ts)
    if action_row is None or action_row.get("open") is None or float(action_row["open"]) <= 0:
        return _mark_execution_failed(
            conn=conn,
            row=row,
            rejection_code=REJECTION_CODE_MISSING_ACTION_OPEN,
            rejection_message="raw open at action_ts is missing or invalid",
            current_cash=current_cash,
            current_positions=current_positions,
        )
    fill_qty = int(row["qty"])
    fill_price = float(action_row["open"])
    fill_notional = fill_price * fill_qty
    if fill_notional > current_cash + 1e-9:
        return _mark_execution_failed(
            conn=conn,
            row=row,
            rejection_code=REJECTION_CODE_INSUFFICIENT_CASH,
            rejection_message="buy could not be funded at reconcile open",
            current_cash=current_cash,
            current_positions=current_positions,
        )
    fill_ts = utc_now()
    current_positions = dict(current_positions)
    current_positions[symbol] = current_positions.get(symbol, 0) + fill_qty
    current_cash -= fill_notional
    _finalize_execution_fill(
        conn=conn,
        row=row,
        fill_ts=fill_ts,
        fill_price=fill_price,
        fill_qty=fill_qty,
    )
    return current_cash, current_positions


def _finalize_execution_fill(
    *,
    conn,
    row: dict[str, Any],
    fill_ts: str,
    fill_price: float,
    fill_qty: int,
) -> None:
    conn.execute(
        """
        UPDATE execution_results
        SET execution_status = 'filled',
            last_update_ts = ?,
            terminal_ts = ?,
            filled_qty = ?,
            filled_avg_price = ?,
            filled_notional_usd = ?,
            reconciliation_status = 'reconciled',
            broker_raw_json = ?,
            result_hash = ?
        WHERE execution_result_id = ?
        """,
        (
            fill_ts,
            fill_ts,
            fill_qty,
            fill_price,
            fill_price * fill_qty,
            json.dumps(
                {
                    "broker_order_id": row["broker_order_id"],
                    "client_order_id": row["client_order_id"],
                    "status": "filled",
                    "fill_price": fill_price,
                    "fill_qty": fill_qty,
                },
                sort_keys=True,
            ),
            _build_result_hash(
                execution_status="filled",
                broker_order_id=row["broker_order_id"],
                client_order_id=row["client_order_id"],
                requested_qty=int(row["qty"]),
                filled_qty=fill_qty,
                filled_avg_price=fill_price,
                rejection_origin=None,
            ),
            row["execution_result_id"],
        ),
    )
    _insert_execution_fill(
        conn,
        execution_result_id=row["execution_result_id"],
        execution_run_id=row["execution_run_id"],
        order_intent_id=row["order_intent_id"],
        account_alias=row["account_id"],
        symbol=row["symbol"],
        side=row["side"],
        fill_ts=fill_ts,
        broker_fill_id=None,
        fill_dedupe_key=sha256_json(
            {
                "execution_result_id": row["execution_result_id"],
                "fill_ts": fill_ts,
                "fill_price": fill_price,
                "fill_qty": fill_qty,
            }
        ),
        fill_price=fill_price,
        fill_quantity=fill_qty,
    )
    _insert_execution_event(
        conn,
        execution_result_id=row["execution_result_id"],
        execution_run_id=row["execution_run_id"],
        order_intent_id=row["order_intent_id"],
        event_ts=fill_ts,
        event_type="filled",
        from_status="submitted",
        to_status="filled",
        event_dedupe_key=_build_event_dedupe_key(
            broker_order_id=row["broker_order_id"],
            event_type="filled",
            to_status="filled",
            event_ts=fill_ts,
            payload={"fill_price": fill_price, "fill_qty": fill_qty},
        ),
        event_payload={"fill_price": fill_price, "fill_qty": fill_qty},
    )


def _mark_execution_failed(
    *,
    conn,
    row: dict[str, Any],
    rejection_code: str,
    rejection_message: str,
    current_cash: float,
    current_positions: dict[str, int],
    rejection_origin: str | None = None,
) -> tuple[float, dict[str, int]]:
    failed_ts = utc_now()
    conn.execute(
        """
        UPDATE execution_results
        SET execution_status = 'failed',
            last_update_ts = ?,
            terminal_ts = ?,
            rejection_origin = ?,
            rejection_code = ?,
            rejection_message = ?,
            reconciliation_status = 'reconciled',
            result_hash = ?
        WHERE execution_result_id = ?
        """,
        (
            failed_ts,
            failed_ts,
            rejection_origin,
            rejection_code,
            rejection_message,
            _build_result_hash(
                execution_status="failed",
                broker_order_id=row.get("broker_order_id"),
                client_order_id=row.get("client_order_id"),
                requested_qty=int(row["qty"]),
                filled_qty=0,
                filled_avg_price=None,
                rejection_origin=rejection_origin,
            ),
            row["execution_result_id"],
        ),
    )
    _insert_execution_event(
        conn,
        execution_result_id=row["execution_result_id"],
        execution_run_id=row["execution_run_id"],
        order_intent_id=row["order_intent_id"],
        event_ts=failed_ts,
        event_type="failed",
        from_status="submitted",
        to_status="failed",
        event_dedupe_key=_build_event_dedupe_key(
            broker_order_id=row.get("broker_order_id"),
            event_type="failed",
            to_status="failed",
            event_ts=failed_ts,
            payload={
                "rejection_origin": rejection_origin,
                "rejection_code": rejection_code,
            },
        ),
        event_payload={
            "rejection_origin": rejection_origin,
            "rejection_code": rejection_code,
            "rejection_message": rejection_message,
        },
    )
    return current_cash, current_positions


def _build_result_hash(
    *,
    execution_status: str,
    broker_order_id: str | None,
    client_order_id: str | None,
    requested_qty: int | None,
    filled_qty: int,
    filled_avg_price: float | None,
    rejection_origin: str | None,
) -> str:
    return sha256_json(
        {
            "execution_status": execution_status,
            "broker_order_id": broker_order_id,
            "client_order_id": client_order_id,
            "requested_qty": requested_qty,
            "filled_qty": filled_qty,
            "filled_avg_price": filled_avg_price,
            "rejection_origin": rejection_origin,
        }
    )


def _refresh_execution_manifest(db_path: str, execution_run_id: str) -> None:
    manifest = get_execution_run_manifest(db_path, execution_run_id)
    status = build_execution_status(db_path, execution_run_id)
    with get_connection(db_path) as conn:
        result_rows = conn.execute(
            """
            SELECT execution_status, COUNT(*) AS count_total
            FROM execution_results
            WHERE execution_run_id = ?
            GROUP BY execution_status
            """,
            (execution_run_id,),
        ).fetchall()
        counts = {row["execution_status"]: int(row["count_total"]) for row in result_rows}
        if not counts:
            submission_status = "not_submitted"
            reconciliation_status = "not_reconciled"
            completed_at = None
        elif counts.get("submitted", 0) > 0 or counts.get("partial_fill", 0) > 0:
            submission_status = "submitted"
            reconciliation_status = "pending"
            completed_at = None
        else:
            submission_status = "terminal"
            reconciliation_status = "reconciled"
            completed_at = utc_now()
        conn.execute(
            """
            UPDATE execution_runs
            SET blocked_intent_count_total = ?,
                submission_status = ?,
                reconciliation_status = ?,
                completed_at = ?
            WHERE execution_run_id = ?
            """,
            (
                status["blocked_intent_count"],
                submission_status,
                reconciliation_status,
                completed_at,
                execution_run_id,
            ),
        )
        conn.commit()
    manifest["blocked_intent_count_total"] = status["blocked_intent_count"]
    manifest["submission_status"] = submission_status
    manifest["reconciliation_status"] = reconciliation_status
    manifest["completed_at"] = completed_at
    write_execution_run_artifact(db_path=db_path, manifest=manifest)


__all__ = [
    "build_execution_status",
    "cancel_execution_run",
    "plan_execution_run",
    "reconcile_execution_run",
    "submit_execution_run",
    "validate_execution_run",
]
