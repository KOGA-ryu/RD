from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib import error, parse, request


DEFAULT_ALPACA_PAPER_BASE_URL = "https://paper-api.alpaca.markets"
DEFAULT_HTTP_TIMEOUT_SECONDS = 10.0
GET_MAX_RETRIES = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class AlpacaTransportError(RuntimeError):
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


class AlpacaNotFoundError(AlpacaTransportError):
    pass


@dataclass(frozen=True)
class AlpacaCredentials:
    account_alias: str
    api_key_id: str
    api_secret_key: str
    base_url: str


class AlpacaTransport:
    def __init__(
        self,
        *,
        credentials: AlpacaCredentials,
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
            except AlpacaTransportError as exc:
                if not exc.retryable or attempts >= GET_MAX_RETRIES:
                    raise
                time.sleep(0.25 * attempts)

    def post_json(self, path: str, *, payload: dict[str, Any]) -> Any:
        return self._request_json("POST", path, payload=payload)

    def delete_json(self, path: str) -> Any:
        return self._request_json("DELETE", path)

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, str] | None = None,
        payload: dict[str, Any] | None = None,
    ) -> Any:
        url = self._build_url(path, query=query)
        data = None
        headers = {
            "accept": "application/json",
            "content-type": "application/json",
            "APCA-API-KEY-ID": self._credentials.api_key_id,
            "APCA-API-SECRET-KEY": self._credentials.api_secret_key,
        }
        if payload is not None:
            data = json.dumps(payload, sort_keys=True).encode("utf-8")
        req = request.Request(url, data=data, method=method, headers=headers)
        try:
            with request.urlopen(req, timeout=self._timeout_seconds) as response:
                body = response.read().decode("utf-8")
                if not body:
                    return {}
                return json.loads(body)
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8") if exc.fp is not None else ""
            parsed = _parse_response_body(body)
            if exc.code == 404:
                raise AlpacaNotFoundError(
                    f"alpaca request not found: {path}",
                    status_code=exc.code,
                    response_body=parsed,
                    retryable=False,
                ) from exc
            raise AlpacaTransportError(
                f"alpaca request failed: {method} {path}",
                status_code=exc.code,
                response_body=parsed,
                retryable=exc.code in RETRYABLE_STATUS_CODES and method == "GET",
            ) from exc
        except error.URLError as exc:
            raise AlpacaTransportError(
                f"alpaca transport error: {method} {path}",
                response_body={"reason": str(exc.reason)},
                retryable=method == "GET",
            ) from exc

    def _build_url(self, path: str, *, query: dict[str, str] | None = None) -> str:
        base_url = self._credentials.base_url.rstrip("/")
        normalized_path = path if path.startswith("/") else f"/{path}"
        url = f"{base_url}{normalized_path}"
        if query:
            url = f"{url}?{parse.urlencode(query)}"
        return url


class AlpacaPaperAdapter:
    def __init__(
        self,
        *,
        account_alias: str,
        transport: AlpacaTransport | None = None,
    ) -> None:
        self._credentials = resolve_alpaca_credentials(account_alias)
        self._transport = transport or AlpacaTransport(credentials=self._credentials)

    def capture_account_snapshot(self) -> dict[str, Any]:
        account = self._transport.get_json("/v2/account")
        positions = self._transport.get_json("/v2/positions")
        open_orders = self._transport.get_json(
            "/v2/orders",
            query={"status": "open", "direction": "asc", "nested": "true"},
        )
        return {
            "broker": "alpaca",
            "execution_environment": "paper",
            "broker_account_id": str(account.get("id") or ""),
            "cash_usd": _coerce_float(account.get("cash")),
            "buying_power_usd": _coerce_float(account.get("buying_power")),
            "positions": positions if isinstance(positions, list) else [],
            "open_orders": open_orders if isinstance(open_orders, list) else [],
            "account_raw": account,
        }

    def submit_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._transport.post_json("/v2/orders", payload=payload)

    def get_order_by_client_order_id(self, client_order_id: str) -> dict[str, Any]:
        return self._transport.get_json(
            "/v2/orders:by_client_order_id",
            query={"client_order_id": client_order_id},
        )

    def get_order_by_id(self, broker_order_id: str) -> dict[str, Any]:
        return self._transport.get_json(f"/v2/orders/{broker_order_id}")

    def cancel_order(self, broker_order_id: str) -> dict[str, Any]:
        return self._transport.delete_json(f"/v2/orders/{broker_order_id}")


def resolve_alpaca_credentials(account_alias: str) -> AlpacaCredentials:
    alias_token = _normalize_alias_token(account_alias)
    key_id = os.environ.get(f"RUDEDUDE_ALPACA_{alias_token}_API_KEY_ID")
    secret = os.environ.get(f"RUDEDUDE_ALPACA_{alias_token}_API_SECRET_KEY")
    base_url = os.environ.get(
        f"RUDEDUDE_ALPACA_{alias_token}_BASE_URL",
        DEFAULT_ALPACA_PAPER_BASE_URL,
    )
    if not key_id or not secret:
        raise ValueError(f"missing Alpaca paper credentials for account_alias={account_alias}")
    return AlpacaCredentials(
        account_alias=account_alias,
        api_key_id=key_id,
        api_secret_key=secret,
        base_url=base_url,
    )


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


def _coerce_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


__all__ = [
    "AlpacaNotFoundError",
    "AlpacaPaperAdapter",
    "AlpacaTransport",
    "AlpacaTransportError",
    "DEFAULT_ALPACA_PAPER_BASE_URL",
    "resolve_alpaca_credentials",
]
