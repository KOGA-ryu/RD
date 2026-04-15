from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.artifact_paths import get_artifact_root
from app.hash_utils import sha256_json


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_execution_artifact_root(db_path: str) -> Path:
    return get_artifact_root(db_path, "execution_artifacts")


def get_execution_run_manifest(db_path: str, execution_run_id: str) -> dict[str, Any]:
    return _read_json(get_execution_artifact_root(db_path) / "execution_runs" / execution_run_id / "manifest.json")


def build_execution_run_content_hash(
    *,
    prediction_artifact_id: str,
    simulation_run_id: str | None,
    account_alias: str,
    broker: str,
    execution_environment: str,
    decision_ts: str,
    action_ts: str,
    planning_reference_ts: str,
    planning_reference_price_basis: str,
    strategy_family: str,
    strategy_variant: str,
    score_semantics: str,
    basket_target_count: int | None,
    target_portfolio_rows: list[dict[str, Any]],
    order_intents: list[dict[str, Any]],
) -> str:
    return sha256_json(
        {
            "prediction_artifact_id": prediction_artifact_id,
            "simulation_run_id": simulation_run_id,
            "account_alias": account_alias,
            "broker": broker,
            "execution_environment": execution_environment,
            "decision_ts": decision_ts,
            "action_ts": action_ts,
            "planning_reference_ts": planning_reference_ts,
            "planning_reference_price_basis": planning_reference_price_basis,
            "strategy_family": strategy_family,
            "strategy_variant": strategy_variant,
            "score_semantics": score_semantics,
            "basket_target_count": basket_target_count,
            "target_portfolio_rows": target_portfolio_rows,
            "order_intents": order_intents,
        }
    )


def write_execution_run_artifact(
    *,
    db_path: str,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    artifact_dir = get_execution_artifact_root(db_path) / "execution_runs" / manifest["execution_run_id"]
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    _write_json(manifest_path, manifest)
    return {
        "manifest": manifest,
        "manifest_path": str(manifest_path),
    }


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


__all__ = [
    "build_execution_run_content_hash",
    "get_execution_artifact_root",
    "get_execution_run_manifest",
    "utc_now",
    "write_execution_run_artifact",
]
