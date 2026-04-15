from __future__ import annotations

import re
from uuid import uuid4

from app.hash_utils import sha256_json


CLIENT_ORDER_ID_PREFIX = "rdx1"
CLIENT_ORDER_ID_MAX_LENGTH = 40
_SYMBOL_TOKEN_RE = re.compile(r"[^a-z0-9]+")


def build_execution_run_id() -> str:
    return f"erun_{uuid4().hex}"


def build_execution_account_snapshot_id(
    *,
    execution_run_id: str,
    snapshot_phase: str,
    observed_ts: str,
) -> str:
    return f"eacct_{sha256_json({'execution_run_id': execution_run_id, 'snapshot_phase': snapshot_phase, 'observed_ts': observed_ts})}"


def build_order_intent_id(
    *,
    execution_run_id: str,
    symbol: str,
    side: str,
    action_ts: str,
) -> str:
    return f"oint_{sha256_json({'execution_run_id': execution_run_id, 'symbol': symbol, 'side': side, 'action_ts': action_ts})}"


def build_execution_result_id(
    *,
    order_intent_id: str,
    client_order_id: str,
) -> str:
    return f"eres_{sha256_json({'order_intent_id': order_intent_id, 'client_order_id': client_order_id})}"


def build_execution_event_id(
    *,
    execution_result_id: str,
    event_type: str,
    event_ts: str,
    sequence_index: int,
) -> str:
    return f"eevt_{sha256_json({'execution_result_id': execution_result_id, 'event_type': event_type, 'event_ts': event_ts, 'sequence_index': sequence_index})}"


def build_execution_fill_id(
    *,
    execution_result_id: str,
    fill_ts: str,
    sequence_index: int,
) -> str:
    return f"efill_{sha256_json({'execution_result_id': execution_result_id, 'fill_ts': fill_ts, 'sequence_index': sequence_index})}"


def build_idempotency_key(
    *,
    execution_run_id: str,
    account_alias: str,
    symbol: str,
    side: str,
    qty: int,
    order_type: str,
    time_in_force: str,
    action_ts: str,
) -> str:
    return sha256_json(
        {
            "execution_run_id": execution_run_id,
            "account_alias": account_alias,
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "order_type": order_type,
            "time_in_force": time_in_force,
            "action_ts": action_ts,
        }
    )


def build_client_order_id(
    *,
    symbol: str,
    side: str,
    idempotency_key: str,
) -> str:
    symbol_token = _normalize_symbol_token(symbol)
    side_token = "b" if side.upper() == "BUY" else "s"
    client_order_id = f"{CLIENT_ORDER_ID_PREFIX}_{symbol_token}_{side_token}_{idempotency_key[:20]}"
    if len(client_order_id) > CLIENT_ORDER_ID_MAX_LENGTH:
        raise ValueError("client_order_id exceeds frozen length cap")
    return client_order_id


def _normalize_symbol_token(symbol: str) -> str:
    normalized = _SYMBOL_TOKEN_RE.sub("_", symbol.lower()).strip("_")
    if not normalized:
        normalized = "sym"
    return normalized[:8]


__all__ = [
    "CLIENT_ORDER_ID_MAX_LENGTH",
    "CLIENT_ORDER_ID_PREFIX",
    "build_client_order_id",
    "build_execution_account_snapshot_id",
    "build_execution_event_id",
    "build_execution_fill_id",
    "build_execution_result_id",
    "build_execution_run_id",
    "build_idempotency_key",
    "build_order_intent_id",
]
