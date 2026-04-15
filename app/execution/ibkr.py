from __future__ import annotations

import json
import os
import ssl
import time
from dataclasses import dataclass
from typing import Any
from urllib import error, parse, request


DEFAULT_IBKR_GATEWAY_URL = "https://localhost:5000/v1/api"
DEFAULT_HTTP_TIMEOUT_SECONDS = 10.0
GET_MAX_RETRIES = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class IBKRTransportError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        response_body: Any | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body
        self.retryable = retryable


class IBKRNotFoundError(IBKRTransportError):
    pass


@dataclass(frozen=True)
class IBKRCredentials:
    account_alias: str
    gateway_url: str
    account_id: str
    allow_insecure_tls: bool


class IBKRTransport:
    def __init__(
        self,
        *,
        credentials: IBKRCredentials,
        timeout_seconds: float = DEFAULT_HTTP_TIMEOUT_SECONDS,
    ) -> None:
        self._credentials = credentials
        self._timeout_seconds = timeout_seconds

    def get_json(self, path: str, *, query: dict[str, str] | None = None) -> Any:
        attempts = 0
        while True:
            attempts += 1
            try:
                return self._request_json("GET", path, query=query)
            except IBKRTransportError as exc:
                if not exc.retryable or attempts >= GET_MAX_RETRIES:
                    raise
                time.sleep(0.25 * attempts)

    def post_json(self, path: str, *, payload: dict[str, Any] | list[Any]) -> Any:
        return self._request_json("POST", path, payload=payload)

    def delete_json(self, path: str) -> Any:
        return self._request_json("DELETE", path)

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, str] | None = None,
        payload: dict[str, Any] | list[Any] | None = None,
    ) -> Any:
        url = self._build_url(path, query=query)
        data = None
        headers = {
            "accept": "application/json",
            "content-type": "application/json",
        }
        if payload is not None:
            data = json.dumps(payload, sort_keys=True).encode("utf-8")
        req = request.Request(url, data=data, method=method, headers=headers)
        context = None
        if self._credentials.allow_insecure_tls:
            context = ssl._create_unverified_context()
        try:
            with request.urlopen(req, timeout=self._timeout_seconds, context=context) as response:
                body = response.read().decode("utf-8")
                if not body:
                    return {}
                return json.loads(body)
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8") if exc.fp is not None else ""
            parsed = _parse_response_body(body)
            if exc.code == 404:
                raise IBKRNotFoundError(
                    f"ibkr request not found: {path}",
                    status_code=exc.code,
                    response_body=parsed,
                    retryable=False,
                ) from exc
            raise IBKRTransportError(
                f"ibkr request failed: {method} {path}",
                status_code=exc.code,
                response_body=parsed,
                retryable=exc.code in RETRYABLE_STATUS_CODES and method == "GET",
            ) from exc
        except error.URLError as exc:
            raise IBKRTransportError(
                f"ibkr transport error: {method} {path}",
                response_body={"reason": str(exc.reason)},
                retryable=method == "GET",
            ) from exc

    def _build_url(self, path: str, *, query: dict[str, str] | None = None) -> str:
        base_url = self._credentials.gateway_url.rstrip("/")
        normalized_path = path if path.startswith("/") else f"/{path}"
        url = f"{base_url}{normalized_path}"
        if query:
            url = f"{url}?{parse.urlencode(query)}"
        return url


class IBKRPaperAdapter:
    def __init__(
        self,
        *,
        account_alias: str,
        transport: IBKRTransport | None = None,
    ) -> None:
        self._credentials = resolve_ibkr_credentials(account_alias)
        self._transport = transport or IBKRTransport(credentials=self._credentials)

    @property
    def account_id(self) -> str:
        return self._credentials.account_id

    def capture_account_snapshot(self) -> dict[str, Any]:
        auth_status = self._transport.get_json("/iserver/auth/status")
        if not bool(auth_status.get("authenticated")):
            raise ValueError(f"IBKR gateway session is not authenticated for account_alias={self._credentials.account_alias}")
        accounts_payload = self._transport.get_json("/iserver/accounts")
        observed_account_id = _resolve_ibkr_account_id(accounts_payload)
        if observed_account_id != self._credentials.account_id:
            raise ValueError("IBKR configured account_id does not match observed gateway account")
        summary = self._transport.get_json(f"/portfolio/{self._credentials.account_id}/summary")
        positions_payload = self._transport.get_json(f"/portfolio/{self._credentials.account_id}/positions/0")
        orders_payload = self._transport.get_json("/iserver/account/orders")
        positions = _normalize_ibkr_positions(positions_payload)
        open_orders = _normalize_ibkr_orders(orders_payload)
        return {
            "broker": "ibkr",
            "execution_environment": "paper",
            "broker_account_id": self._credentials.account_id,
            "cash_usd": _coerce_summary_value(summary, keys=("cashbalance", "cash", "totalcashvalue")),
            "buying_power_usd": _coerce_summary_value(summary, keys=("buyingpower", "buying_power")),
            "positions": positions,
            "open_orders": open_orders,
            "account_raw": {
                "auth_status": auth_status,
                "accounts": accounts_payload,
                "summary": summary,
            },
        }

    def resolve_symbol_to_conid(self, symbol: str) -> dict[str, Any]:
        payload = self._transport.get_json(
            "/iserver/secdef/search",
            query={"symbol": symbol, "name": "true", "listingExchange": "SMART"},
        )
        rows = payload if isinstance(payload, list) else []
        matches = []
        for row in rows:
            candidate_symbol = str(row.get("symbol") or row.get("ticker") or "").upper()
            sec_type = str(row.get("secType") or row.get("assetClass") or "").upper()
            conid = str(row.get("conid") or "")
            if candidate_symbol != symbol.upper():
                continue
            if sec_type not in {"STK", ""}:
                continue
            if not conid:
                continue
            matches.append(row)
        conids = {str(row.get("conid")) for row in matches}
        if not matches:
            raise ValueError(f"IBKR instrument mapping unresolved for symbol={symbol}")
        if len(conids) != 1:
            raise ValueError(f"IBKR instrument mapping ambiguous for symbol={symbol}")
        match = matches[0]
        return {
            "broker": "ibkr",
            "symbol": symbol.upper(),
            "asset_class": "us_equity",
            "broker_symbol": str(match.get("symbol") or symbol).upper(),
            "conid": str(match["conid"]),
            "mapping_status": "resolved",
            "instrument_raw": match,
        }

    def submit_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        response = self._transport.post_json(
            f"/iserver/account/{self._credentials.account_id}/orders",
            payload=[payload],
        )
        if isinstance(response, list) and response:
            return _normalize_ibkr_order(dict(response[0]))
        if isinstance(response, dict):
            return _normalize_ibkr_order(response)
        raise IBKRTransportError("ibkr order submit returned unexpected payload", response_body=response)

    def get_order_by_client_order_id(self, client_order_id: str) -> dict[str, Any]:
        for row in self.list_orders():
            if str(row.get("client_order_id") or "") == client_order_id:
                return row
        raise IBKRNotFoundError(f"ibkr order not found for client_order_id={client_order_id}")

    def get_order_by_id(self, broker_order_id: str) -> dict[str, Any]:
        for row in self.list_orders():
            if str(row.get("id") or "") == broker_order_id:
                return row
        raise IBKRNotFoundError(f"ibkr order not found for broker_order_id={broker_order_id}")

    def cancel_order(self, broker_order_id: str) -> dict[str, Any]:
        return self._transport.delete_json(f"/iserver/account/{self._credentials.account_id}/order/{broker_order_id}")

    def list_orders(self) -> list[dict[str, Any]]:
        payload = self._transport.get_json("/iserver/account/orders")
        return _normalize_ibkr_orders(payload)


def resolve_ibkr_credentials(account_alias: str) -> IBKRCredentials:
    alias_token = _normalize_alias_token(account_alias)
    gateway_url = os.environ.get(f"RUDEDUDE_IBKR_{alias_token}_GATEWAY_URL")
    account_id = os.environ.get(f"RUDEDUDE_IBKR_{alias_token}_ACCOUNT_ID")
    insecure_value = os.environ.get(f"RUDEDUDE_IBKR_{alias_token}_ALLOW_INSECURE_TLS", "0")
    if not gateway_url or not account_id:
        raise ValueError(f"missing IBKR gateway configuration for account_alias={account_alias}")
    return IBKRCredentials(
        account_alias=account_alias,
        gateway_url=gateway_url.rstrip("/"),
        account_id=account_id,
        allow_insecure_tls=_coerce_bool(insecure_value),
    )


def _resolve_ibkr_account_id(payload: Any) -> str:
    if isinstance(payload, dict):
        if payload.get("selectedAccount"):
            return str(payload["selectedAccount"])
        accounts = payload.get("accounts")
        if isinstance(accounts, list) and len(accounts) == 1:
            return str(accounts[0])
    if isinstance(payload, list) and len(payload) == 1:
        return str(payload[0])
    if isinstance(payload, list) and not payload:
        raise ValueError("IBKR gateway returned no accounts")
    raise ValueError("IBKR gateway returned ambiguous account surface")


def _normalize_ibkr_positions(payload: Any) -> list[dict[str, Any]]:
    rows = payload if isinstance(payload, list) else payload.get("positions", []) if isinstance(payload, dict) else []
    normalized = []
    for row in rows:
        symbol = str(row.get("ticker") or row.get("symbol") or "").upper()
        if not symbol:
            continue
        qty_value = row.get("position") if row.get("position") is not None else row.get("qty")
        qty = int(float(qty_value)) if qty_value is not None else 0
        normalized.append(
            {
                "symbol": symbol,
                "qty": qty,
                "raw": row,
            }
        )
    return normalized


def _normalize_ibkr_orders(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        rows = payload.get("orders") or payload.get("order") or []
    elif isinstance(payload, list):
        rows = payload
    else:
        rows = []
    normalized = []
    for row in rows:
        normalized.append(_normalize_ibkr_order(dict(row)))
    return normalized


def _normalize_ibkr_order(row: dict[str, Any]) -> dict[str, Any]:
    fills = row.get("fills")
    normalized_fills: list[dict[str, Any]] = []
    if isinstance(fills, list):
        for fill in fills:
            quantity_value = fill.get("quantity") if fill.get("quantity") is not None else fill.get("qty")
            if quantity_value in {None, ""}:
                continue
            normalized_fills.append(
                {
                    "broker_fill_id": str(fill.get("execution_id") or fill.get("execId") or fill.get("id") or ""),
                    "fill_ts": str(fill.get("timestamp") or fill.get("time") or row.get("lastExecutionTime") or row.get("lastExecutionTime_r") or row.get("updated_at") or ""),
                    "fill_price": float(fill.get("price") or fill.get("avgPrice") or 0.0),
                    "fill_quantity": int(float(quantity_value)),
                }
            )
    return {
        "id": str(row.get("order_id") or row.get("id") or row.get("orderId") or ""),
        "client_order_id": str(row.get("cOID") or row.get("clientOrderId") or row.get("client_order_id") or ""),
        "symbol": str(row.get("ticker") or row.get("symbol") or "").upper(),
        "side": str(row.get("side") or "").upper(),
        "status": str(row.get("status") or row.get("order_status") or "Submitted"),
        "filled_qty": int(float(row.get("filledQuantity") or row.get("filled_qty") or row.get("filled") or 0)),
        "filled_avg_price": _coerce_float(row.get("avgPrice") or row.get("filled_avg_price")),
        "submitted_at": str(row.get("submitted_at") or row.get("created_at") or row.get("orderTime") or ""),
        "created_at": str(row.get("created_at") or row.get("orderTime") or row.get("submitted_at") or ""),
        "updated_at": str(row.get("lastExecutionTime") or row.get("lastExecutionTime_r") or row.get("updated_at") or row.get("submitted_at") or ""),
        "reject_reason": str(row.get("message") or row.get("reject_reason") or "") or None,
        "fills": normalized_fills,
        "raw": row,
    }


def _coerce_summary_value(summary: Any, *, keys: tuple[str, ...]) -> float | None:
    if not isinstance(summary, dict):
        return None
    for key in keys:
        value = summary.get(key)
        if isinstance(value, dict):
            if "amount" in value:
                return _coerce_float(value.get("amount"))
            if "value" in value:
                return _coerce_float(value.get("value"))
        if value is not None:
            return _coerce_float(value)
    return None


def _coerce_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _coerce_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_response_body(body: str) -> Any:
    if not body:
        return {}
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return {"body": body}


def _normalize_alias_token(account_alias: str) -> str:
    token = []
    for char in account_alias.upper():
        if char.isalnum():
            token.append(char)
        else:
            token.append("_")
    return "".join(token)


__all__ = [
    "DEFAULT_IBKR_GATEWAY_URL",
    "IBKRNotFoundError",
    "IBKRPaperAdapter",
    "IBKRCredentials",
    "IBKRTransport",
    "IBKRTransportError",
    "resolve_ibkr_credentials",
]
