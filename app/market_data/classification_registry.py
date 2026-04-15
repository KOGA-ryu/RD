from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

from app.market_data.ids import sha256_json
from app.market_data.truth_constants import CLASSIFICATION_TRUTH_STATUS


DEFAULT_CLASSIFICATION_REGISTRY_PATH = (
    Path(__file__).resolve().parent / "classification_registry.json"
)
CLASSIFICATION_REGISTRY_MODE_TICKER_KEYED_V1 = "ticker_keyed_v1"


def load_classification_registry(
    *,
    registry_path: str | None = None,
) -> dict[str, object]:
    path = DEFAULT_CLASSIFICATION_REGISTRY_PATH if registry_path is None else Path(registry_path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("classification registry must be a JSON object")
    registry_version = payload.get("registry_version")
    registry_mode = payload.get("registry_mode")
    symbols = payload.get("symbols")
    if not isinstance(registry_version, str) or not registry_version:
        raise ValueError("classification registry requires registry_version")
    if registry_mode != CLASSIFICATION_REGISTRY_MODE_TICKER_KEYED_V1:
        raise ValueError(
            f"classification registry requires registry_mode={CLASSIFICATION_REGISTRY_MODE_TICKER_KEYED_V1}"
        )
    if not isinstance(symbols, dict):
        raise ValueError("classification registry requires symbols map")
    normalized_symbols: dict[str, dict[str, str]] = {}
    for ticker, row in symbols.items():
        if not isinstance(ticker, str) or not ticker:
            raise ValueError("classification registry ticker keys must be non-empty strings")
        if not isinstance(row, dict):
            raise ValueError("classification registry symbol rows must be objects")
        instrument_class = row.get("instrument_class")
        if not isinstance(instrument_class, str) or not instrument_class:
            raise ValueError("classification registry rows require instrument_class")
        normalized_symbols[ticker.upper()] = {"instrument_class": instrument_class}
    normalized_payload = {
        "registry_version": registry_version,
        "registry_mode": registry_mode,
        "symbols": dict(sorted(normalized_symbols.items())),
    }
    normalized_payload["registry_hash"] = sha256_json(normalized_payload)
    return normalized_payload


def resolve_classification_registry_provenance(
    *,
    registry_path: str | None = None,
) -> dict[str, str]:
    payload = load_classification_registry(registry_path=registry_path)
    return {
        "classification_registry_version": str(payload["registry_version"]),
        "classification_registry_mode": str(payload["registry_mode"]),
        "classification_registry_hash": str(payload["registry_hash"]),
        "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
    }


def resolve_registry_instrument_classification(
    ticker: str,
    *,
    registry_path: str | None = None,
) -> str | None:
    payload = load_classification_registry(registry_path=registry_path)
    symbols = payload["symbols"]
    assert isinstance(symbols, dict)
    row = symbols.get(ticker.upper())
    if not isinstance(row, dict):
        return None
    instrument_class = row.get("instrument_class")
    return instrument_class if isinstance(instrument_class, str) else None


def list_classification_registry_provenance_issues(
    payload: Mapping[str, Any],
) -> list[str]:
    issues: list[str] = []
    status = payload.get("classification_truth_status")
    if status != CLASSIFICATION_TRUTH_STATUS:
        issues.append("classification_truth_not_operational_ticker_keyed_not_historical")
    version = payload.get("classification_registry_version")
    if not isinstance(version, str) or not version:
        issues.append("classification_registry_version_missing")
    mode = payload.get("classification_registry_mode")
    if mode != CLASSIFICATION_REGISTRY_MODE_TICKER_KEYED_V1:
        issues.append("classification_registry_mode_not_ticker_keyed_v1")
    registry_hash = payload.get("classification_registry_hash")
    if not isinstance(registry_hash, str) or not registry_hash:
        issues.append("classification_registry_hash_missing")
    return sorted(set(issues))


__all__ = [
    "CLASSIFICATION_REGISTRY_MODE_TICKER_KEYED_V1",
    "DEFAULT_CLASSIFICATION_REGISTRY_PATH",
    "load_classification_registry",
    "list_classification_registry_provenance_issues",
    "resolve_classification_registry_provenance",
    "resolve_registry_instrument_classification",
]
