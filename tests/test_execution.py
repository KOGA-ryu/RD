from __future__ import annotations

import importlib
import re
from pathlib import Path
from typing import Any

import pytest

import app.execution.service as execution_service
from app.cli.parser import parse_args
from app.db.connection import get_connection
from app.execution import (
    cancel_execution_run,
    plan_execution_run,
    reconcile_execution_run,
    submit_execution_run,
    validate_execution_run,
)
from app.execution.alpaca import AlpacaTransportError, resolve_alpaca_credentials
from app.execution.ibkr import IBKRTransportError, resolve_ibkr_credentials
from app.execution.artifacts import get_execution_run_manifest
from app.execution.ids import CLIENT_ORDER_ID_MAX_LENGTH
from app.lineage import list_lineage_materializations, list_lineage_parents
from app.market_data import list_market_data_parent_rows_by_id
from app.predictions import (
    list_prediction_artifact_rows,
    run_rule_baseline_prediction,
)
from tests.backtesting.test_rule_baseline import _build_rule_baseline_parent
from tests.test_ml_strategy import _build_generic_prediction_parent

cli_main_module = importlib.import_module("app.cli.main")


class _FakeAlpacaAdapter:
    def __init__(
        self,
        *,
        snapshots: list[dict[str, Any]],
        submit_orders: dict[str, dict[str, Any]] | None = None,
        submit_errors: dict[str, Exception] | None = None,
        order_updates: dict[str, list[dict[str, Any]]] | None = None,
    ) -> None:
        self._snapshots = list(snapshots)
        self._submit_orders = submit_orders or {}
        self._submit_errors = submit_errors or {}
        self._order_updates = {key: list(value) for key, value in (order_updates or {}).items()}
        self.submit_payloads: list[dict[str, Any]] = []

    def capture_account_snapshot(self) -> dict[str, Any]:
        if self._snapshots:
            return self._snapshots.pop(0)
        return {
            "broker": "alpaca",
            "execution_environment": "paper",
            "broker_account_id": "acct_default",
            "cash_usd": 0.0,
            "buying_power_usd": 0.0,
            "positions": [],
            "open_orders": [],
            "account_raw": {"id": "acct_default"},
        }

    def submit_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.submit_payloads.append(dict(payload))
        client_order_id = str(payload["client_order_id"])
        if client_order_id in self._submit_errors:
            raise self._submit_errors[client_order_id]
        order = self._submit_orders.get(client_order_id)
        if order is None:
            raise AssertionError(f"missing fake Alpaca submit payload for {client_order_id}")
        return dict(order)

    def get_order_by_client_order_id(self, client_order_id: str) -> dict[str, Any]:
        order = self._submit_orders.get(client_order_id)
        if order is None:
            raise execution_service.AlpacaNotFoundError("not found")
        return dict(order)

    def get_order_by_id(self, broker_order_id: str) -> dict[str, Any]:
        updates = self._order_updates.get(broker_order_id)
        if not updates:
            raise execution_service.AlpacaNotFoundError("not found")
        if len(updates) > 1:
            return dict(updates.pop(0))
        return dict(updates[0])

    def cancel_order(self, broker_order_id: str) -> dict[str, Any]:
        updates = self._order_updates.get(broker_order_id)
        if not updates:
            raise execution_service.AlpacaNotFoundError("not found")
        cancelled = dict(updates[-1])
        cancelled["status"] = "canceled"
        self._order_updates[broker_order_id] = [cancelled]
        return {}


class _FakeIBKRAdapter:
    def __init__(
        self,
        *,
        account_id: str,
        snapshots: list[dict[str, Any]],
        symbol_mappings: dict[str, dict[str, Any]] | None = None,
        submit_orders: dict[str, dict[str, Any]] | None = None,
        submit_errors: dict[str, Exception] | None = None,
        order_updates: dict[str, list[dict[str, Any]]] | None = None,
    ) -> None:
        self.account_id = account_id
        self._snapshots = list(snapshots)
        self._symbol_mappings = {key.upper(): dict(value) for key, value in (symbol_mappings or {}).items()}
        self._submit_orders = submit_orders or {}
        self._submit_errors = submit_errors or {}
        self._order_updates = {key: list(value) for key, value in (order_updates or {}).items()}
        self.submit_payloads: list[dict[str, Any]] = []
        self.resolve_symbol_calls: list[str] = []

    def capture_account_snapshot(self) -> dict[str, Any]:
        if self._snapshots:
            return self._snapshots.pop(0)
        return {
            "broker": "ibkr",
            "execution_environment": "paper",
            "broker_account_id": self.account_id,
            "cash_usd": 0.0,
            "buying_power_usd": 0.0,
            "positions": [],
            "open_orders": [],
            "account_raw": {"accountId": self.account_id},
        }

    def resolve_symbol_to_conid(self, symbol: str) -> dict[str, Any]:
        self.resolve_symbol_calls.append(symbol.upper())
        mapping = self._symbol_mappings.get(symbol.upper())
        if mapping is None:
            raise ValueError(f"IBKR instrument mapping unresolved for symbol={symbol}")
        return dict(mapping)

    def submit_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.submit_payloads.append(dict(payload))
        client_order_id = str(payload["cOID"])
        if client_order_id in self._submit_errors:
            raise self._submit_errors[client_order_id]
        order = self._submit_orders.get(client_order_id)
        if order is None:
            raise AssertionError(f"missing fake IBKR submit payload for {client_order_id}")
        return dict(order)

    def get_order_by_client_order_id(self, client_order_id: str) -> dict[str, Any]:
        order = self._submit_orders.get(client_order_id)
        if order is None:
            raise execution_service.IBKRNotFoundError("not found")
        return dict(order)

    def get_order_by_id(self, broker_order_id: str) -> dict[str, Any]:
        updates = self._order_updates.get(broker_order_id)
        if not updates:
            raise execution_service.IBKRNotFoundError("not found")
        if len(updates) > 1:
            return dict(updates.pop(0))
        return dict(updates[0])

    def cancel_order(self, broker_order_id: str) -> dict[str, Any]:
        updates = self._order_updates.get(broker_order_id)
        if not updates:
            raise execution_service.IBKRNotFoundError("not found")
        cancelled = dict(updates[-1])
        cancelled["status"] = "Cancelled"
        self._order_updates[broker_order_id] = [cancelled]
        return {}


def test_parse_args_execute_status_uses_nested_execute_command() -> None:
    args = parse_args(["execute", "status", "--execution-run-id", "erun_test"])

    assert args.command == "execute"
    assert args.execute_command == "status"
    assert args.execution_run_id == "erun_test"


def test_parse_args_execute_plan_accepts_alpaca_broker() -> None:
    args = parse_args(
        [
            "execute",
            "plan",
            "--prediction-artifact-id",
            "pred_001",
            "--account-alias",
            "alpaca_main",
            "--broker",
            "alpaca",
        ]
    )

    assert args.command == "execute"
    assert args.execute_command == "plan"
    assert args.broker == "alpaca"


def test_parse_args_execute_submit_accepts_ibkr_broker() -> None:
    args = parse_args(
        [
            "execute",
            "submit",
            "--execution-run-id",
            "erun_001",
            "--broker",
            "ibkr",
        ]
    )

    assert args.command == "execute"
    assert args.execute_command == "submit"
    assert args.broker == "ibkr"


def test_cli_main_execute_status_routes_through_execute_handler(tmp_path: Path, monkeypatch) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, str] = {}

    def fake_handle_execute_status(args) -> None:
        observed["db_path"] = args.db_path
        observed["execution_run_id"] = args.execution_run_id

    monkeypatch.setattr(cli_main_module, "handle_execute_status", fake_handle_execute_status)

    cli_main_module.main(
        [
            "execute",
            "status",
            "--db-path",
            str(db_path),
            "--execution-run-id",
            "erun_cli_status_001",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "execution_run_id": "erun_cli_status_001",
    }


def test_execution_plan_validate_submit_reconcile_materializes_lineage_and_results(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    prediction_artifact_id = str(prediction_result["prediction_artifact_id"])

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=prediction_artifact_id,
        account_alias="paper_main",
        initial_cash=100_000.0,
    )
    execution_run_id = str(planned["execution_run_id"])

    validated = validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    submitted = submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="fake_paper",
    )
    reconciled = reconcile_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    manifest = get_execution_run_manifest(str(db_path), execution_run_id)

    assert planned["broker"] == "fake_paper"
    assert validated["blocked_intent_count"] == 0
    assert validated["validated_intent_count"] > 0
    assert submitted["execution_result_counts"]["submitted"] == validated["validated_intent_count"]
    assert reconciled["execution_result_counts"]["filled"] == validated["validated_intent_count"]
    assert reconciled["failed_results"] == []
    assert manifest["submission_status"] == "terminal"
    assert manifest["reconciliation_status"] == "reconciled"

    parents = list_lineage_parents(str(db_path), execution_run_id)
    materializations = list_lineage_materializations(str(db_path), execution_run_id)

    assert parents == [
        {
            "child_typed_id": execution_run_id,
            "parent_role": "prediction_artifact_id",
            "parent_typed_id": prediction_artifact_id,
        }
    ]
    assert len(materializations) == 1
    assert materializations[0]["typed_id"] == execution_run_id


def test_execution_submit_is_idempotent_and_client_order_id_is_frozen(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    execution_run = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="paper_idempotent",
        initial_cash=100_000.0,
    )
    execution_run_id = str(execution_run["execution_run_id"])

    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    first_submit = submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="fake_paper",
    )
    second_submit = submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="fake_paper",
    )

    with get_connection(str(db_path)) as conn:
        result_count = conn.execute(
            "SELECT COUNT(*) AS count_total FROM execution_results WHERE execution_run_id = ?",
            (execution_run_id,),
        ).fetchone()["count_total"]
        client_order_ids = [
            row["client_order_id"]
            for row in conn.execute(
                "SELECT client_order_id FROM order_intents WHERE execution_run_id = ? ORDER BY symbol ASC",
                (execution_run_id,),
            ).fetchall()
        ]

    assert first_submit["execution_result_counts"]["submitted"] == second_submit["execution_result_counts"]["submitted"]
    assert result_count == first_submit["execution_result_counts"]["submitted"]
    assert client_order_ids
    assert all(len(client_order_id) <= CLIENT_ORDER_ID_MAX_LENGTH for client_order_id in client_order_ids)
    assert all(re.fullmatch(r"rdx1_[a-z0-9_]{1,8}_[bs]_[0-9a-f]{20}", client_order_id) for client_order_id in client_order_ids)
    with get_connection(str(db_path)) as conn:
        submitted_event_count = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_events
            WHERE execution_run_id = ? AND event_type = 'submitted'
            """,
            (execution_run_id,),
        ).fetchone()["count_total"]
    assert submitted_event_count == result_count


def test_execution_validate_blocks_one_intent_and_submit_skips_it(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    execution_run = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="paper_blocked",
        initial_cash=100_000.0,
    )
    execution_run_id = str(execution_run["execution_run_id"])

    with get_connection(str(db_path)) as conn:
        buy_intent = conn.execute(
            """
            SELECT order_intent_id
            FROM order_intents
            WHERE execution_run_id = ? AND side = 'BUY'
            ORDER BY symbol ASC
            LIMIT 1
            """,
            (execution_run_id,),
        ).fetchone()
        assert buy_intent is not None

    original_validate = execution_service._validate_order_intent_row

    def fake_validate_order_intent_row(row: dict[str, object]) -> str | None:
        if row["order_intent_id"] == buy_intent["order_intent_id"]:
            return "synthetic_validation_block"
        return original_validate(row)

    monkeypatch.setattr(execution_service, "_validate_order_intent_row", fake_validate_order_intent_row)

    validated = validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    submitted = submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="fake_paper",
    )

    with get_connection(str(db_path)) as conn:
        blocked_intent = conn.execute(
            """
            SELECT intent_status, intent_block_reason
            FROM order_intents
            WHERE order_intent_id = ?
            """,
            (buy_intent["order_intent_id"],),
        ).fetchone()
        result_for_blocked = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_results
            WHERE execution_run_id = ? AND order_intent_id = ?
            """,
            (execution_run_id, buy_intent["order_intent_id"]),
        ).fetchone()["count_total"]

    assert validated["blocked_intent_count"] == 1
    assert blocked_intent["intent_status"] == "blocked"
    assert blocked_intent["intent_block_reason"] == "synthetic_validation_block"
    assert result_for_blocked == 0
    assert submitted["execution_result_counts"]["submitted"] == validated["validated_intent_count"]


def test_execution_reconcile_is_idempotent_after_terminal_resolution(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    execution_run = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="paper_replay",
        initial_cash=100_000.0,
    )
    execution_run_id = str(execution_run["execution_run_id"])

    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    submit_execution_run(db_path=str(db_path), execution_run_id=execution_run_id, broker="fake_paper")
    first_reconcile = reconcile_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    second_reconcile = reconcile_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        fill_count = conn.execute(
            "SELECT COUNT(*) AS count_total FROM execution_fills WHERE execution_run_id = ?",
            (execution_run_id,),
        ).fetchone()["count_total"]
        result_count = conn.execute(
            "SELECT COUNT(*) AS count_total FROM execution_results WHERE execution_run_id = ?",
            (execution_run_id,),
        ).fetchone()["count_total"]
        terminal_event_count = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_events
            WHERE execution_run_id = ? AND event_type IN ('filled', 'failed', 'cancelled')
            """,
            (execution_run_id,),
        ).fetchone()["count_total"]
        account_positions, account_cash = execution_service._load_fake_account_state(str(db_path), "paper_replay")

    assert first_reconcile == second_reconcile
    assert fill_count == result_count
    assert terminal_event_count == result_count
    assert account_cash >= -1e-9
    assert isinstance(account_positions, dict)


def test_execution_cancel_is_idempotent_after_terminal_resolution(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    execution_run = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="paper_cancel",
        initial_cash=100_000.0,
    )
    execution_run_id = str(execution_run["execution_run_id"])

    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    submit_execution_run(db_path=str(db_path), execution_run_id=execution_run_id, broker="fake_paper")
    first_cancel = cancel_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    second_cancel = cancel_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        cancel_event_count = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_events
            WHERE execution_run_id = ? AND event_type = 'cancelled'
            """,
            (execution_run_id,),
        ).fetchone()["count_total"]
        fill_count = conn.execute(
            "SELECT COUNT(*) AS count_total FROM execution_fills WHERE execution_run_id = ?",
            (execution_run_id,),
        ).fetchone()["count_total"]

    assert first_cancel == second_cancel
    assert first_cancel["execution_result_counts"]["cancelled"] == first_cancel["validated_intent_count"]
    assert cancel_event_count == first_cancel["validated_intent_count"]
    assert fill_count == 0


def test_execution_reconcile_sells_before_buys_and_funds_buys_from_sell_proceeds(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, stock_tickers = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    prediction_artifact_id = str(prediction_result["prediction_artifact_id"])
    prediction_rows = list_prediction_artifact_rows(str(db_path), prediction_artifact_id)
    latest_decision_ts = max(row.decision_ts for row in prediction_rows)
    seed_symbol = stock_tickers[0]
    parent_rows = list_market_data_parent_rows_by_id(str(db_path), market_data_parent_id)
    seed_close = next(
        float(row["close"])
        for row in parent_rows
        if row["ticker"] == seed_symbol and row["ts"] == latest_decision_ts
    )
    seed_qty = 100
    seed_notional = seed_close * seed_qty

    with get_connection(str(db_path)) as conn:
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
            ("paper_seeded", "fake_paper", "paper", "USD", seed_notional, "2026-01-01T00:00:00Z"),
        )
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
                fill_price,
                fill_quantity,
                fill_notional_usd
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "efill_seeded_001",
                "eres_seeded_001",
                "erun_seeded_001",
                "oint_seeded_001",
                "paper_seeded",
                seed_symbol,
                "BUY",
                "2026-01-02T00:00:00Z",
                seed_close,
                seed_qty,
                seed_notional,
            ),
        )
        conn.commit()

    execution_run = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=prediction_artifact_id,
        account_alias="paper_seeded",
        initial_cash=seed_notional,
    )
    execution_run_id = str(execution_run["execution_run_id"])

    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    submit_execution_run(db_path=str(db_path), execution_run_id=execution_run_id, broker="fake_paper")
    reconciled = reconcile_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        filled_buys = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_results
            JOIN order_intents ON order_intents.order_intent_id = execution_results.order_intent_id
            WHERE execution_results.execution_run_id = ?
              AND execution_results.execution_status = 'filled'
              AND order_intents.side = 'BUY'
            """,
            (execution_run_id,),
        ).fetchone()["count_total"]
        filled_sells = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_results
            JOIN order_intents ON order_intents.order_intent_id = execution_results.order_intent_id
            WHERE execution_results.execution_run_id = ?
              AND execution_results.execution_status = 'filled'
              AND order_intents.side = 'SELL'
            """,
            (execution_run_id,),
        ).fetchone()["count_total"]

    assert filled_sells >= 1
    assert filled_buys >= 1
    assert reconciled["failed_results"] == []


def test_execution_reconcile_fails_closed_when_action_open_is_missing(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    execution_run = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="paper_missing_open",
        initial_cash=100_000.0,
    )
    execution_run_id = str(execution_run["execution_run_id"])

    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    submit_execution_run(db_path=str(db_path), execution_run_id=execution_run_id, broker="fake_paper")

    manifest = get_execution_run_manifest(str(db_path), execution_run_id)
    with get_connection(str(db_path)) as conn:
        target_buy = conn.execute(
            """
            SELECT symbol
            FROM order_intents
            WHERE execution_run_id = ? AND side = 'BUY'
            ORDER BY selection_rank ASC, symbol ASC
            LIMIT 1
            """,
            (execution_run_id,),
        ).fetchone()
        assert target_buy is not None
        target_symbol = str(target_buy["symbol"])

    original_list_rows = execution_service.list_market_data_parent_rows_by_id

    def fake_list_market_data_parent_rows_by_id(db_path_arg: str, market_data_parent_id_arg: str):
        rows = original_list_rows(db_path_arg, market_data_parent_id_arg)
        rewritten = []
        for row in rows:
            payload = dict(row)
            if payload["ticker"] == target_symbol and payload["ts"] == manifest["action_ts"]:
                payload["open"] = None
            rewritten.append(payload)
        return rewritten

    monkeypatch.setattr(
        execution_service,
        "list_market_data_parent_rows_by_id",
        fake_list_market_data_parent_rows_by_id,
    )

    reconciled = reconcile_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        failed_row = conn.execute(
            """
            SELECT execution_results.execution_status, execution_results.rejection_code, execution_results.execution_result_id
            FROM execution_results
            JOIN order_intents ON order_intents.order_intent_id = execution_results.order_intent_id
            WHERE execution_results.execution_run_id = ? AND order_intents.symbol = ?
            """,
            (execution_run_id, target_symbol),
        ).fetchone()
        fill_count = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_fills
            WHERE execution_result_id = ?
            """,
            (failed_row["execution_result_id"],),
        ).fetchone()["count_total"]

    assert failed_row["execution_status"] == "failed"
    assert failed_row["rejection_code"] == execution_service.REJECTION_CODE_MISSING_ACTION_OPEN
    assert fill_count == 0
    assert any(item["rejection_code"] == execution_service.REJECTION_CODE_MISSING_ACTION_OPEN for item in reconciled["failed_results"])


def test_execution_plan_rejects_generic_model_output_artifact(tmp_path: Path) -> None:
    db_path, prediction_artifact_id = _build_generic_prediction_parent(tmp_path)

    with pytest.raises(ValueError, match="strategy-facing monthly rebalance prediction artifact"):
        plan_execution_run(
            db_path=str(db_path),
            prediction_artifact_id=prediction_artifact_id,
            account_alias="paper_generic",
            initial_cash=50_000.0,
        )


def test_execution_commands_fail_hard_on_planning_manifest_drift(tmp_path: Path) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    execution_run = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="paper_drift",
        initial_cash=100_000.0,
    )
    execution_run_id = str(execution_run["execution_run_id"])

    with get_connection(str(db_path)) as conn:
        conn.execute(
            """
            UPDATE target_portfolio_rows
            SET target_qty = target_qty + 1
            WHERE execution_run_id = ?
            """,
            (execution_run_id,),
        )
        conn.commit()

    with pytest.raises(ValueError, match="execution run journal does not match stored content_hash"):
        validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)


def test_resolve_alpaca_credentials_uses_account_alias_scoped_env(monkeypatch) -> None:
    monkeypatch.setenv("RUDEDUDE_ALPACA_PAPER_MAIN_API_KEY_ID", "key123")
    monkeypatch.setenv("RUDEDUDE_ALPACA_PAPER_MAIN_API_SECRET_KEY", "secret456")

    credentials = resolve_alpaca_credentials("paper-main")

    assert credentials.account_alias == "paper-main"
    assert credentials.api_key_id == "key123"
    assert credentials.api_secret_key == "secret456"
    assert credentials.base_url == "https://paper-api.alpaca.markets"


def test_resolve_ibkr_credentials_uses_account_alias_scoped_env(monkeypatch) -> None:
    monkeypatch.setenv("RUDEDUDE_IBKR_PAPER_GATEWAY_GATEWAY_URL", "https://localhost:5000/v1/api")
    monkeypatch.setenv("RUDEDUDE_IBKR_PAPER_GATEWAY_ACCOUNT_ID", "DU1234567")
    monkeypatch.setenv("RUDEDUDE_IBKR_PAPER_GATEWAY_ALLOW_INSECURE_TLS", "true")

    credentials = resolve_ibkr_credentials("paper-gateway")

    assert credentials.account_alias == "paper-gateway"
    assert credentials.gateway_url == "https://localhost:5000/v1/api"
    assert credentials.account_id == "DU1234567"
    assert credentials.allow_insecure_tls is True


def test_execution_plan_with_alpaca_persists_plan_preflight_snapshot(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    fake_adapter = _FakeAlpacaAdapter(
        snapshots=[
            {
                "broker": "alpaca",
                "execution_environment": "paper",
                "broker_account_id": "acct_plan_001",
                "cash_usd": 125000.0,
                "buying_power_usd": 125000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"id": "acct_plan_001"},
            }
        ]
    )
    monkeypatch.setattr(execution_service, "_get_alpaca_adapter", lambda account_alias: fake_adapter)

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="alpaca_main",
        broker="alpaca",
    )

    with get_connection(str(db_path)) as conn:
        snapshot = conn.execute(
            """
            SELECT snapshot_phase, broker_account_id, cash_usd, open_order_count
            FROM execution_account_snapshots
            WHERE execution_run_id = ?
            """,
            (planned["execution_run_id"],),
        ).fetchone()

    assert planned["broker"] == "alpaca"
    assert snapshot["snapshot_phase"] == execution_service.SNAPSHOT_PHASE_PLAN_PREFLIGHT
    assert snapshot["broker_account_id"] == "acct_plan_001"
    assert snapshot["cash_usd"] == 125000.0
    assert snapshot["open_order_count"] == 0


def test_execution_submit_with_alpaca_persists_submit_preflight_and_broker_order_id(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    fake_adapter = _FakeAlpacaAdapter(
        snapshots=[
            {
                "broker_account_id": "acct_001",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"id": "acct_001"},
            },
            {
                "broker_account_id": "acct_001",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"id": "acct_001"},
            },
        ]
    )
    monkeypatch.setattr(execution_service, "_get_alpaca_adapter", lambda account_alias: fake_adapter)
    monkeypatch.setattr(execution_service, "_is_after_repo_opg_cutoff", lambda action_ts: False)

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="alpaca_submit",
        broker="alpaca",
    )
    execution_run_id = str(planned["execution_run_id"])
    validated = validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        intent_rows = conn.execute(
            "SELECT client_order_id FROM order_intents WHERE execution_run_id = ? ORDER BY symbol ASC",
            (execution_run_id,),
        ).fetchall()
    for row in intent_rows:
        client_order_id = str(row["client_order_id"])
        fake_adapter._submit_orders[client_order_id] = {
            "id": f"alpord_{client_order_id}",
            "client_order_id": client_order_id,
            "status": "new",
            "filled_qty": "0",
            "filled_avg_price": None,
            "submitted_at": "2026-04-13T12:00:00Z",
            "created_at": "2026-04-13T12:00:00Z",
            "updated_at": "2026-04-13T12:00:01Z",
            "symbol": "AAPL",
            "side": "buy",
        }

    submitted = submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="alpaca",
    )

    with get_connection(str(db_path)) as conn:
        result_count = conn.execute(
            "SELECT COUNT(*) AS count_total FROM execution_results WHERE execution_run_id = ? AND broker_order_id IS NOT NULL",
            (execution_run_id,),
        ).fetchone()["count_total"]
        submit_snapshot_count = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_account_snapshots
            WHERE execution_run_id = ? AND snapshot_phase = ?
            """,
            (execution_run_id, execution_service.SNAPSHOT_PHASE_SUBMIT_PREFLIGHT),
        ).fetchone()["count_total"]

    assert submitted["execution_result_counts"]["submitted"] == validated["validated_intent_count"]
    assert result_count == validated["validated_intent_count"]
    assert submit_snapshot_count == 1


def test_execution_submit_with_alpaca_blocks_submit_time_open_order_conflict(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    snapshots = [
        {
            "broker_account_id": "acct_conflict",
            "cash_usd": 100000.0,
            "buying_power_usd": 100000.0,
            "positions": [],
            "open_orders": [],
            "account_raw": {"id": "acct_conflict"},
        },
        {
            "broker_account_id": "acct_conflict",
            "cash_usd": 100000.0,
            "buying_power_usd": 100000.0,
            "positions": [],
            "open_orders": [{"id": "alp_open_001", "symbol": "AAPL", "side": "buy", "client_order_id": "foreign_001"}],
            "account_raw": {"id": "acct_conflict"},
        },
    ]
    fake_adapter = _FakeAlpacaAdapter(snapshots=snapshots)
    monkeypatch.setattr(execution_service, "_get_alpaca_adapter", lambda account_alias: fake_adapter)
    monkeypatch.setattr(execution_service, "_is_after_repo_opg_cutoff", lambda action_ts: False)
    monkeypatch.setattr(
        execution_service,
        "_detect_open_order_conflicts",
        lambda **kwargs: [
            {
                "symbol": "AAPL",
                "conflict_type": "same_side",
                "broker_side": "BUY",
                "intended_side": "BUY",
                "broker_order_id": "alp_open_001",
                "client_order_id": "foreign_001",
            }
        ] if kwargs["managed_client_order_ids"] else [],
    )

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="alpaca_conflict",
        broker="alpaca",
    )
    execution_run_id = str(planned["execution_run_id"])
    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with pytest.raises(ValueError, match="unmanaged Alpaca open-order conflict"):
        submit_execution_run(
            db_path=str(db_path),
            execution_run_id=execution_run_id,
            broker="alpaca",
        )


def test_execution_submit_with_alpaca_repo_rejects_before_broker_call(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    fake_adapter = _FakeAlpacaAdapter(
        snapshots=[
            {
                "broker_account_id": "acct_late",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"id": "acct_late"},
            },
            {
                "broker_account_id": "acct_late",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"id": "acct_late"},
            },
        ]
    )
    monkeypatch.setattr(execution_service, "_get_alpaca_adapter", lambda account_alias: fake_adapter)
    monkeypatch.setattr(execution_service, "_is_after_repo_opg_cutoff", lambda action_ts: True)

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="alpaca_late",
        broker="alpaca",
    )
    execution_run_id = str(planned["execution_run_id"])
    validated = validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    submitted = submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="alpaca",
    )

    with get_connection(str(db_path)) as conn:
        origins = conn.execute(
            "SELECT DISTINCT rejection_origin FROM execution_results WHERE execution_run_id = ?",
            (execution_run_id,),
        ).fetchall()
        event_types = conn.execute(
            "SELECT DISTINCT event_type FROM execution_events WHERE execution_run_id = ?",
            (execution_run_id,),
        ).fetchall()

    assert submitted["execution_result_counts"]["failed"] == validated["validated_intent_count"]
    assert {row["rejection_origin"] for row in origins} == {execution_service.REJECTION_ORIGIN_REPO}
    assert {row["event_type"] for row in event_types} >= {"repo_rejected_before_broker"}
    assert fake_adapter.submit_payloads == []


def test_execution_reconcile_with_alpaca_accumulates_partial_fills_from_broker_observations(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    fake_adapter = _FakeAlpacaAdapter(
        snapshots=[
            {
                "broker_account_id": "acct_partial",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"id": "acct_partial"},
            },
            {
                "broker_account_id": "acct_partial",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"id": "acct_partial"},
            },
        ]
    )
    monkeypatch.setattr(execution_service, "_get_alpaca_adapter", lambda account_alias: fake_adapter)
    monkeypatch.setattr(execution_service, "_is_after_repo_opg_cutoff", lambda action_ts: False)

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="alpaca_partial",
        broker="alpaca",
    )
    execution_run_id = str(planned["execution_run_id"])
    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        first_intent = conn.execute(
            """
            SELECT order_intent_id, client_order_id
            FROM order_intents
            WHERE execution_run_id = ?
            ORDER BY symbol ASC
            LIMIT 1
            """,
            (execution_run_id,),
        ).fetchone()
        assert first_intent is not None
        all_intents = conn.execute(
            "SELECT client_order_id FROM order_intents WHERE execution_run_id = ? ORDER BY symbol ASC",
            (execution_run_id,),
        ).fetchall()
    for row in all_intents:
        client_order_id = str(row["client_order_id"])
        fake_adapter._submit_orders[client_order_id] = {
            "id": f"alpord_{client_order_id}",
            "client_order_id": client_order_id,
            "status": "new",
            "filled_qty": "0",
            "filled_avg_price": None,
            "submitted_at": "2026-04-13T12:00:00Z",
            "created_at": "2026-04-13T12:00:00Z",
            "updated_at": "2026-04-13T12:00:01Z",
            "symbol": "AAPL",
            "side": "buy",
        }
    first_client_order_id = str(first_intent["client_order_id"])
    first_broker_order_id = f"alpord_{first_client_order_id}"
    fake_adapter._order_updates[first_broker_order_id] = [
        {
            "id": first_broker_order_id,
            "client_order_id": first_client_order_id,
            "status": "partially_filled",
            "filled_qty": "2",
            "filled_avg_price": "101.5",
            "updated_at": "2026-04-13T13:31:00Z",
            "symbol": "AAPL",
            "side": "buy",
        },
        {
            "id": first_broker_order_id,
            "client_order_id": first_client_order_id,
            "status": "filled",
            "filled_qty": "5",
            "filled_avg_price": "102.0",
            "updated_at": "2026-04-13T13:33:00Z",
            "symbol": "AAPL",
            "side": "buy",
        },
    ]

    submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="alpaca",
    )
    first_reconcile = reconcile_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    second_reconcile = reconcile_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        partial_row = conn.execute(
            """
            SELECT execution_status, filled_qty
            FROM execution_results
            WHERE execution_run_id = ? AND client_order_id = ?
            """,
            (execution_run_id, first_client_order_id),
        ).fetchone()
        fill_rows = conn.execute(
            """
            SELECT fill_quantity
            FROM execution_fills
            WHERE execution_run_id = ? AND execution_result_id IN (
                SELECT execution_result_id FROM execution_results WHERE client_order_id = ?
            )
            ORDER BY fill_ts ASC, execution_fill_id ASC
            """,
            (execution_run_id, first_client_order_id),
        ).fetchall()

    assert first_reconcile["execution_result_counts"]["partial_fill"] >= 1
    assert second_reconcile["execution_result_counts"]["filled"] >= 1
    assert partial_row["execution_status"] == "filled"
    assert partial_row["filled_qty"] == 5
    assert [row["fill_quantity"] for row in fill_rows] == [2, 3]


def test_execution_submit_with_alpaca_resolves_ambiguous_submit_via_client_order_lookup(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    fake_adapter = _FakeAlpacaAdapter(
        snapshots=[
            {
                "broker_account_id": "acct_ambiguous",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"id": "acct_ambiguous"},
            },
            {
                "broker_account_id": "acct_ambiguous",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"id": "acct_ambiguous"},
            },
        ]
    )
    monkeypatch.setattr(execution_service, "_get_alpaca_adapter", lambda account_alias: fake_adapter)
    monkeypatch.setattr(execution_service, "_is_after_repo_opg_cutoff", lambda action_ts: False)

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="alpaca_ambiguous",
        broker="alpaca",
    )
    execution_run_id = str(planned["execution_run_id"])
    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        first_intent = conn.execute(
            "SELECT client_order_id FROM order_intents WHERE execution_run_id = ? ORDER BY symbol ASC LIMIT 1",
            (execution_run_id,),
        ).fetchone()
        all_intents = conn.execute(
            "SELECT client_order_id FROM order_intents WHERE execution_run_id = ? ORDER BY symbol ASC",
            (execution_run_id,),
        ).fetchall()
    for row in all_intents:
        client_order_id = str(row["client_order_id"])
        fake_adapter._submit_orders[client_order_id] = {
            "id": f"alpord_{client_order_id}",
            "client_order_id": client_order_id,
            "status": "new",
            "filled_qty": "0",
            "filled_avg_price": None,
            "submitted_at": "2026-04-13T12:00:00Z",
            "created_at": "2026-04-13T12:00:00Z",
            "updated_at": "2026-04-13T12:00:01Z",
            "symbol": "AAPL",
            "side": "buy",
        }
    fake_adapter._submit_errors[str(first_intent["client_order_id"])] = AlpacaTransportError(
        "ambiguous submit",
        status_code=503,
        retryable=False,
    )

    submitted = submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="alpaca",
    )

    with get_connection(str(db_path)) as conn:
        broker_order_id = conn.execute(
            "SELECT broker_order_id FROM execution_results WHERE execution_run_id = ? AND client_order_id = ?",
            (execution_run_id, str(first_intent["client_order_id"])),
        ).fetchone()["broker_order_id"]

    assert submitted["execution_result_counts"]["submitted"] >= 1
    assert broker_order_id == f"alpord_{first_intent['client_order_id']}"


def test_execution_plan_with_ibkr_persists_plan_preflight_snapshot(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    fake_adapter = _FakeIBKRAdapter(
        account_id="DU1234567",
        snapshots=[
            {
                "broker": "ibkr",
                "execution_environment": "paper",
                "broker_account_id": "DU1234567",
                "cash_usd": 125000.0,
                "buying_power_usd": 125000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"accountId": "DU1234567"},
            }
        ],
    )
    monkeypatch.setattr(execution_service, "_get_ibkr_adapter", lambda account_alias: fake_adapter)

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="ibkr_main",
        broker="ibkr",
    )

    with get_connection(str(db_path)) as conn:
        snapshot = conn.execute(
            """
            SELECT snapshot_phase, broker_account_id, cash_usd, open_order_count
            FROM execution_account_snapshots
            WHERE execution_run_id = ?
            """,
            (planned["execution_run_id"],),
        ).fetchone()

    assert planned["broker"] == "ibkr"
    assert snapshot["snapshot_phase"] == execution_service.SNAPSHOT_PHASE_PLAN_PREFLIGHT
    assert snapshot["broker_account_id"] == "DU1234567"
    assert snapshot["cash_usd"] == 125000.0
    assert snapshot["open_order_count"] == 0


def test_execution_submit_with_ibkr_persists_submit_preflight_mapping_and_broker_order_id(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    fake_adapter = _FakeIBKRAdapter(
        account_id="DU7654321",
        snapshots=[
            {
                "broker_account_id": "DU7654321",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"accountId": "DU7654321"},
            },
            {
                "broker_account_id": "DU7654321",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"accountId": "DU7654321"},
            },
        ],
        symbol_mappings={
            "AAPL": {
                "broker": "ibkr",
                "symbol": "AAPL",
                "asset_class": "us_equity",
                "broker_symbol": "AAPL",
                "conid": "265598",
                "mapping_status": "resolved",
                "instrument_raw": {"conid": "265598", "symbol": "AAPL"},
            }
        },
    )
    monkeypatch.setattr(execution_service, "_get_ibkr_adapter", lambda account_alias: fake_adapter)

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="ibkr_submit",
        broker="ibkr",
    )
    execution_run_id = str(planned["execution_run_id"])
    validated = validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        intent_rows = conn.execute(
            "SELECT client_order_id, symbol FROM order_intents WHERE execution_run_id = ? ORDER BY symbol ASC",
            (execution_run_id,),
        ).fetchall()
    for row in intent_rows:
        client_order_id = str(row["client_order_id"])
        fake_adapter._symbol_mappings[str(row["symbol"]).upper()] = {
            "broker": "ibkr",
            "symbol": str(row["symbol"]).upper(),
            "asset_class": "us_equity",
            "broker_symbol": str(row["symbol"]).upper(),
            "conid": f"conid_{row['symbol']}",
            "mapping_status": "resolved",
            "instrument_raw": {"conid": f"conid_{row['symbol']}", "symbol": row["symbol"]},
        }
        fake_adapter._submit_orders[client_order_id] = {
            "id": f"ibord_{client_order_id}",
            "client_order_id": client_order_id,
            "status": "Submitted",
            "filled_qty": 0,
            "filled_avg_price": None,
            "submitted_at": "2026-04-13T12:00:00Z",
            "created_at": "2026-04-13T12:00:00Z",
            "updated_at": "2026-04-13T12:00:01Z",
            "symbol": str(row["symbol"]).upper(),
            "side": "BUY",
            "fills": [],
            "raw": {"order_id": f"ibord_{client_order_id}"},
        }

    submitted = submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="ibkr",
    )

    with get_connection(str(db_path)) as conn:
        result_count = conn.execute(
            "SELECT COUNT(*) AS count_total FROM execution_results WHERE execution_run_id = ? AND broker_order_id IS NOT NULL",
            (execution_run_id,),
        ).fetchone()["count_total"]
        submit_snapshot_count = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_account_snapshots
            WHERE execution_run_id = ? AND snapshot_phase = ?
            """,
            (execution_run_id, execution_service.SNAPSHOT_PHASE_SUBMIT_PREFLIGHT),
        ).fetchone()["count_total"]
        mapping_count = conn.execute(
            """
            SELECT COUNT(*) AS count_total
            FROM execution_instrument_mappings
            WHERE broker = 'ibkr'
            """,
        ).fetchone()["count_total"]

    assert submitted["execution_result_counts"]["submitted"] == validated["validated_intent_count"]
    assert result_count == validated["validated_intent_count"]
    assert submit_snapshot_count == 1
    assert mapping_count >= validated["validated_intent_count"]
    assert fake_adapter.submit_payloads
    assert all(payload["acctId"] == "DU7654321" for payload in fake_adapter.submit_payloads)
    assert all("conid" in payload for payload in fake_adapter.submit_payloads)


def test_execution_submit_with_ibkr_blocks_submit_time_open_order_conflict(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    fake_adapter = _FakeIBKRAdapter(
        account_id="DU1111111",
        snapshots=[
            {
                "broker_account_id": "DU1111111",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"accountId": "DU1111111"},
            },
            {
                "broker_account_id": "DU1111111",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [{"id": "ibkr_open_001", "symbol": "AAPL", "side": "BUY", "client_order_id": "foreign_001"}],
                "account_raw": {"accountId": "DU1111111"},
            },
        ],
    )
    monkeypatch.setattr(execution_service, "_get_ibkr_adapter", lambda account_alias: fake_adapter)
    monkeypatch.setattr(
        execution_service,
        "_detect_open_order_conflicts",
        lambda **kwargs: [
            {
                "symbol": "AAPL",
                "conflict_type": "same_side",
                "broker_side": "BUY",
                "intended_side": "BUY",
                "broker_order_id": "ibkr_open_001",
                "client_order_id": "foreign_001",
            }
        ] if kwargs["managed_client_order_ids"] else [],
    )

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="ibkr_conflict",
        broker="ibkr",
    )
    execution_run_id = str(planned["execution_run_id"])
    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with pytest.raises(ValueError, match="unmanaged IBKR open-order conflict"):
        submit_execution_run(
            db_path=str(db_path),
            execution_run_id=execution_run_id,
            broker="ibkr",
        )


def test_execution_reconcile_with_ibkr_accumulates_partial_fills_without_duplication(tmp_path: Path, monkeypatch) -> None:
    db_path, market_data_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        tmp_path,
        stock_symbol_count=22,
    )
    prediction_result = run_rule_baseline_prediction(
        db_path=str(db_path),
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=str(classification_registry_path),
    )
    fake_adapter = _FakeIBKRAdapter(
        account_id="DU2222222",
        snapshots=[
            {
                "broker_account_id": "DU2222222",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"accountId": "DU2222222"},
            },
            {
                "broker_account_id": "DU2222222",
                "cash_usd": 100000.0,
                "buying_power_usd": 100000.0,
                "positions": [],
                "open_orders": [],
                "account_raw": {"accountId": "DU2222222"},
            },
        ],
    )
    monkeypatch.setattr(execution_service, "_get_ibkr_adapter", lambda account_alias: fake_adapter)

    planned = plan_execution_run(
        db_path=str(db_path),
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        account_alias="ibkr_reconcile",
        broker="ibkr",
    )
    execution_run_id = str(planned["execution_run_id"])
    validate_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        first_intent = conn.execute(
            "SELECT client_order_id, symbol, qty FROM order_intents WHERE execution_run_id = ? ORDER BY symbol ASC LIMIT 1",
            (execution_run_id,),
        ).fetchone()
        all_intents = conn.execute(
            "SELECT client_order_id, symbol FROM order_intents WHERE execution_run_id = ? ORDER BY symbol ASC",
            (execution_run_id,),
        ).fetchall()

    first_client_order_id = str(first_intent["client_order_id"])
    first_symbol = str(first_intent["symbol"]).upper()
    requested_qty = int(first_intent["qty"])
    assert requested_qty > 1
    partial_qty = 2 if requested_qty > 2 else max(1, requested_qty)
    remaining_qty = requested_qty - partial_qty
    for row in all_intents:
        symbol = str(row["symbol"]).upper()
        client_order_id = str(row["client_order_id"])
        fake_adapter._symbol_mappings[symbol] = {
            "broker": "ibkr",
            "symbol": symbol,
            "asset_class": "us_equity",
            "broker_symbol": symbol,
            "conid": f"conid_{symbol}",
            "mapping_status": "resolved",
            "instrument_raw": {"conid": f"conid_{symbol}", "symbol": symbol},
        }
        fake_adapter._submit_orders[client_order_id] = {
            "id": f"ibord_{client_order_id}",
            "client_order_id": client_order_id,
            "status": "Submitted",
            "filled_qty": 0,
            "filled_avg_price": None,
            "submitted_at": "2026-04-13T12:00:00Z",
            "created_at": "2026-04-13T12:00:00Z",
            "updated_at": "2026-04-13T12:00:01Z",
            "symbol": symbol,
            "side": "BUY",
            "fills": [],
            "raw": {"order_id": f"ibord_{client_order_id}"},
        }
        fake_adapter._order_updates[f"ibord_{client_order_id}"] = [fake_adapter._submit_orders[client_order_id]]

    fake_adapter._order_updates[f"ibord_{first_client_order_id}"] = [
        {
            "id": f"ibord_{first_client_order_id}",
            "client_order_id": first_client_order_id,
            "status": "Submitted",
            "filled_qty": partial_qty,
            "filled_avg_price": 11.5,
            "submitted_at": "2026-04-13T12:00:00Z",
            "created_at": "2026-04-13T12:00:00Z",
            "updated_at": "2026-04-13T12:05:00Z",
            "symbol": first_symbol,
            "side": "BUY",
            "fills": [
                {
                    "broker_fill_id": "exec_fill_001",
                    "fill_ts": "2026-04-13T12:05:00Z",
                    "fill_price": 11.5,
                    "fill_quantity": partial_qty,
                }
            ],
            "raw": {"order_id": f"ibord_{first_client_order_id}"},
        },
        {
            "id": f"ibord_{first_client_order_id}",
            "client_order_id": first_client_order_id,
            "status": "Filled",
            "filled_qty": requested_qty,
            "filled_avg_price": 11.8,
            "submitted_at": "2026-04-13T12:00:00Z",
            "created_at": "2026-04-13T12:00:00Z",
            "updated_at": "2026-04-13T12:10:00Z",
            "symbol": first_symbol,
            "side": "BUY",
            "fills": [
                {
                    "broker_fill_id": "exec_fill_001",
                    "fill_ts": "2026-04-13T12:05:00Z",
                    "fill_price": 11.5,
                    "fill_quantity": partial_qty,
                },
                {
                    "broker_fill_id": "exec_fill_002",
                    "fill_ts": "2026-04-13T12:10:00Z",
                    "fill_price": 12.0,
                    "fill_quantity": remaining_qty,
                },
            ],
            "raw": {"order_id": f"ibord_{first_client_order_id}"},
        },
        {
            "id": f"ibord_{first_client_order_id}",
            "client_order_id": first_client_order_id,
            "status": "Filled",
            "filled_qty": requested_qty,
            "filled_avg_price": 11.8,
            "submitted_at": "2026-04-13T12:00:00Z",
            "created_at": "2026-04-13T12:00:00Z",
            "updated_at": "2026-04-13T12:10:00Z",
            "symbol": first_symbol,
            "side": "BUY",
            "fills": [
                {
                    "broker_fill_id": "exec_fill_001",
                    "fill_ts": "2026-04-13T12:05:00Z",
                    "fill_price": 11.5,
                    "fill_quantity": partial_qty,
                },
                {
                    "broker_fill_id": "exec_fill_002",
                    "fill_ts": "2026-04-13T12:10:00Z",
                    "fill_price": 12.0,
                    "fill_quantity": remaining_qty,
                },
            ],
            "raw": {"order_id": f"ibord_{first_client_order_id}"},
        },
    ]

    submit_execution_run(
        db_path=str(db_path),
        execution_run_id=execution_run_id,
        broker="ibkr",
    )
    first_reconcile = reconcile_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)
    second_reconcile = reconcile_execution_run(db_path=str(db_path), execution_run_id=execution_run_id)

    with get_connection(str(db_path)) as conn:
        result_row = conn.execute(
            """
            SELECT execution_status, filled_qty
            FROM execution_results
            WHERE execution_run_id = ? AND client_order_id = ?
            """,
            (execution_run_id, first_client_order_id),
        ).fetchone()
        fill_rows = conn.execute(
            """
            SELECT fill_quantity
            FROM execution_fills
            WHERE execution_run_id = ? AND execution_result_id IN (
                SELECT execution_result_id FROM execution_results WHERE client_order_id = ?
            )
            ORDER BY fill_ts ASC, execution_fill_id ASC
            """,
            (execution_run_id, first_client_order_id),
        ).fetchall()

    assert first_reconcile["execution_result_counts"]["partial_fill"] >= 1
    assert second_reconcile["execution_result_counts"]["filled"] >= 1
    assert result_row["execution_status"] == "filled"
    assert result_row["filled_qty"] == requested_qty
    assert [row["fill_quantity"] for row in fill_rows] == [partial_qty, remaining_qty]
