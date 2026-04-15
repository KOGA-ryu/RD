from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.artifact_paths import get_artifact_root
from app.market_data.ids import sha256_json
from app.ml_strategy_registry import (
    resolve_ml_promotion_lane_fields,
    resolve_ml_simulation_provenance,
    resolve_ml_strategy_variant,
)
from app.rule_strategy_registry import (
    resolve_rule_promotion_lane_fields,
    resolve_simulation_research_provenance,
)
from app.simulation.artifact_models import SimulationRunSummary
from app.simulation.ids import _validate_prefixed_id
from app.simulation.simulation_spec import get_simulation_spec


def get_simulation_artifact_root(db_path: str) -> Path:
    return get_artifact_root(db_path, "simulation_artifacts")


def get_simulation_run_manifest(db_path: str, simulation_run_id: str) -> dict[str, Any]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    return _read_json(get_simulation_artifact_root(db_path) / "simulation_runs" / simulation_run_id / "manifest.json")


def get_simulation_run_summary(db_path: str, simulation_run_id: str) -> SimulationRunSummary:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    manifest = get_simulation_run_manifest(db_path, simulation_run_id)
    simulation_spec = get_simulation_spec(manifest["simulation_spec_id"])
    research_provenance = (
        resolve_ml_simulation_provenance(manifest)
        if resolve_ml_strategy_variant(manifest) is not None
        else resolve_simulation_research_provenance(manifest)
    )
    resolved_cost_application_truth = (
        research_provenance.get("cost_application_truth")
        if manifest.get("prediction_source_family") in {"rule_strategy", "rule_baseline", "trained_model"}
        else manifest.get("cost_application_truth")
    )
    lane_fields = (
        resolve_ml_promotion_lane_fields(manifest)
        if resolve_ml_strategy_variant(manifest) is not None
        else (
            resolve_rule_promotion_lane_fields(manifest)
            if manifest.get("prediction_source_family") in {"rule_strategy", "rule_baseline"}
            else {
                "promotion_lane_role": None,
                "promotion_lane_role_resolution": None,
                "promotion_endpoint_selectable": None,
            }
        )
    )
    return SimulationRunSummary(
        simulation_run_id=manifest["simulation_run_id"],
        prediction_artifact_id=manifest["prediction_artifact_id"],
        prediction_run_id=manifest["prediction_run_id"],
        model_artifact_id=manifest["model_artifact_id"],
        training_run_id=manifest["training_run_id"],
        dataset_build_id=manifest["dataset_build_id"],
        simulation_spec_id=manifest["simulation_spec_id"],
        simulation_spec=simulation_spec,
        canonical_bar_set_id=manifest["canonical_bar_set_id"],
        market_data_parent_id=manifest.get("market_data_parent_id"),
        input_row_selector=manifest["input_row_selector"],
        fold_handling_mode=manifest["fold_handling_mode"],
        capital_reset_policy=manifest["capital_reset_policy"],
        prediction_column_list=tuple(manifest["prediction_column_list"]),
        prediction_source_family=manifest.get("prediction_source_family"),
        rule_strategy_variant=manifest.get("rule_strategy_variant", manifest.get("rule_baseline_recipe")),
        ml_strategy_variant=resolve_ml_strategy_variant(manifest),
        promotion_lane_role=lane_fields["promotion_lane_role"],
        promotion_lane_role_resolution=lane_fields["promotion_lane_role_resolution"],
        ml_score_usage_semantics=manifest.get("ml_score_usage_semantics"),
        missing_prediction_policy=manifest.get("missing_prediction_policy"),
        strategy_validity_truth=manifest.get("strategy_validity_truth"),
        label_formula_family=manifest.get("label_formula_family"),
        target_horizon_family=manifest.get("target_horizon_family"),
        target_horizon_bars=manifest.get("target_horizon_bars"),
        target_alignment_truth=manifest.get("target_alignment_truth"),
        evaluation_family=manifest.get("evaluation_family"),
        valuation_convention=manifest.get("valuation_convention"),
        score_semantics=manifest.get("score_semantics"),
        regime_gate_semantics=manifest.get("regime_gate_semantics"),
        gate_benchmark_symbol=manifest.get("gate_benchmark_symbol"),
        gate_rule=manifest.get("gate_rule"),
        turnover_policy_family=manifest.get("turnover_policy_family"),
        entry_rank_threshold=manifest.get("entry_rank_threshold"),
        exit_rank_threshold=manifest.get("exit_rank_threshold"),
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
        initial_capital=float(manifest["initial_capital"]),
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
        benchmark_price_basis_truth=manifest.get("benchmark_price_basis_truth", manifest.get("price_basis_truth")),
        temporal_evaluation_mode=manifest.get("temporal_evaluation_mode"),
        decision_clock=manifest.get("decision_clock"),
        momentum_formula_family=research_provenance.get("momentum_formula_family"),
        gate_formula_family=research_provenance.get("gate_formula_family"),
        cost_application_truth=resolved_cost_application_truth,
        provenance_resolution=str(research_provenance["provenance_resolution"]),
        adjusted_verification_status=manifest.get("adjusted_verification_status"),
        adjusted_verification_reason=manifest.get("adjusted_verification_reason"),
        classification_truth_status=manifest.get("classification_truth_status"),
        promotion_readiness_status=manifest.get("promotion_readiness_status"),
        promotion_blocker_families=manifest.get("promotion_blocker_families"),
        promotion_blockers_by_family=manifest.get("promotion_blockers_by_family"),
        promotion_blockers=manifest.get("promotion_blockers"),
        benchmark_actionability_status=manifest.get("benchmark_actionability_status"),
        benchmark_actionability_reason=manifest.get("benchmark_actionability_reason"),
        walk_forward_fold_manifest=manifest.get("walk_forward_fold_manifest"),
        walk_forward_fold_manifest_content_hash=manifest.get("walk_forward_fold_manifest_content_hash"),
        walk_forward_fold_policy_hash=manifest.get("walk_forward_fold_policy_hash"),
        candidate_fold_count=manifest.get("candidate_fold_count"),
        realized_fold_count=manifest.get("realized_fold_count"),
        classification_registry_version=manifest.get("classification_registry_version"),
        classification_registry_mode=manifest.get("classification_registry_mode"),
        classification_registry_hash=manifest.get("classification_registry_hash"),
        portfolio_start_ts=manifest["portfolio_start_ts"],
        portfolio_end_ts=manifest["portfolio_end_ts"],
        content_hash=manifest["content_hash"],
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
        run_started_at=manifest["run_started_at"],
        run_completed_at=manifest["run_completed_at"],
    )


def list_simulation_decision_payloads(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    return _read_jsonl(_run_dir(db_path, simulation_run_id) / "decision_log.jsonl")


def list_simulation_order_payloads(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    return _read_jsonl(_run_dir(db_path, simulation_run_id) / "order_log.jsonl")


def list_simulation_fill_payloads(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    return _read_jsonl(_run_dir(db_path, simulation_run_id) / "fill_log.jsonl")


def list_simulation_trade_payloads(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    return _read_jsonl(_run_dir(db_path, simulation_run_id) / "trade_ledger.jsonl")


def list_simulation_position_payloads(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    return _read_jsonl(_run_dir(db_path, simulation_run_id) / "position_timeseries.jsonl")


def list_simulation_portfolio_payloads(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    return _read_jsonl(_run_dir(db_path, simulation_run_id) / "portfolio_timeseries.jsonl")


def get_simulation_summary_metrics_payload(db_path: str, simulation_run_id: str) -> list[dict[str, object]]:
    _validate_prefixed_id(simulation_run_id, "srun_", "simulation_run_id")
    return _read_json(_run_dir(db_path, simulation_run_id) / "summary_metrics.json")["metrics"]


def write_simulation_run_artifact(
    *,
    db_path: str,
    manifest: dict[str, Any],
    decision_payloads: list[dict[str, object]],
    order_payloads: list[dict[str, object]],
    fill_payloads: list[dict[str, object]],
    trade_payloads: list[dict[str, object]],
    position_payloads: list[dict[str, object]],
    portfolio_payloads: list[dict[str, object]],
    summary_metrics_payload: list[dict[str, object]],
) -> dict[str, Any]:
    artifact_dir = _run_dir(db_path, manifest["simulation_run_id"])
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    decision_path = artifact_dir / "decision_log.jsonl"
    order_path = artifact_dir / "order_log.jsonl"
    fill_path = artifact_dir / "fill_log.jsonl"
    trade_path = artifact_dir / "trade_ledger.jsonl"
    position_path = artifact_dir / "position_timeseries.jsonl"
    portfolio_path = artifact_dir / "portfolio_timeseries.jsonl"
    metrics_path = artifact_dir / "summary_metrics.json"

    if not manifest_path.exists():
        _write_json(manifest_path, manifest)
    else:
        manifest = _read_json(manifest_path)
    if not decision_path.exists():
        _write_jsonl(decision_path, decision_payloads)
    else:
        decision_payloads = _read_jsonl(decision_path)
    if not order_path.exists():
        _write_jsonl(order_path, order_payloads)
    else:
        order_payloads = _read_jsonl(order_path)
    if not fill_path.exists():
        _write_jsonl(fill_path, fill_payloads)
    else:
        fill_payloads = _read_jsonl(fill_path)
    if not trade_path.exists():
        _write_jsonl(trade_path, trade_payloads)
    else:
        trade_payloads = _read_jsonl(trade_path)
    if not position_path.exists():
        _write_jsonl(position_path, position_payloads)
    else:
        position_payloads = _read_jsonl(position_path)
    if not portfolio_path.exists():
        _write_jsonl(portfolio_path, portfolio_payloads)
    else:
        portfolio_payloads = _read_jsonl(portfolio_path)
    if not metrics_path.exists():
        _write_json(metrics_path, {"metrics": summary_metrics_payload})
    else:
        summary_metrics_payload = _read_json(metrics_path)["metrics"]

    return {
        "manifest": manifest,
        "manifest_path": str(manifest_path),
        "decision_path": str(decision_path),
        "order_path": str(order_path),
        "fill_path": str(fill_path),
        "trade_path": str(trade_path),
        "position_path": str(position_path),
        "portfolio_path": str(portfolio_path),
        "metrics_path": str(metrics_path),
        "decision_payloads": decision_payloads,
        "order_payloads": order_payloads,
        "fill_payloads": fill_payloads,
        "trade_payloads": trade_payloads,
        "position_payloads": position_payloads,
        "portfolio_payloads": portfolio_payloads,
        "summary_metrics_payload": summary_metrics_payload,
    }


def build_simulation_run_content_hash(
    *,
    prediction_artifact_id: str,
    prediction_run_id: str,
    model_artifact_id: str | None,
    training_run_id: str | None,
    dataset_build_id: str | None,
    simulation_spec_id: str,
    canonical_bar_set_id: str,
    market_data_parent_id: str | None,
    input_row_selector: dict[str, object],
    fold_handling_mode: str,
    capital_reset_policy: str,
    prediction_column_list: list[str],
    prediction_source_family: str | None,
    score_semantics: str | None,
    action_timing_policy: str,
    decision_rule_family: str,
    sizing_policy: dict[str, object],
    order_model: str,
    fill_model: str,
    fee_model: str,
    slippage_model: str,
    mark_price_policy: str,
    missing_market_data_policy: str,
    determinism_mode: str,
    portfolio_base_currency: str,
    initial_capital: str,
    leverage_policy: str,
    shorting_policy: str,
    row_count_input: int,
    row_count_selected: int,
    row_count_selected_by_fold_and_split: dict[str, dict[str, int]],
    excluded_row_count_total: int,
    excluded_row_count_by_reason: dict[str, int],
    decision_count_total: int,
    order_count_total: int,
    rejected_order_count_total: int,
    fill_count_total: int,
    trade_count_total: int,
    benchmark_symbol: str | None,
    basket_target_count: int | None,
    price_basis_truth: str | None,
    temporal_evaluation_mode: str | None,
    portfolio_start_ts: str,
    portfolio_end_ts: str,
    decision_payloads: list[dict[str, object]],
    order_payloads: list[dict[str, object]],
    fill_payloads: list[dict[str, object]],
    trade_payloads: list[dict[str, object]],
    position_payloads: list[dict[str, object]],
    portfolio_payloads: list[dict[str, object]],
    summary_metrics_payload: list[dict[str, object]],
    extra_manifest_fields: dict[str, object] | None = None,
) -> str:
    return sha256_json(
        {
            "prediction_artifact_id": prediction_artifact_id,
            "prediction_run_id": prediction_run_id,
            "model_artifact_id": model_artifact_id,
            "training_run_id": training_run_id,
            "dataset_build_id": dataset_build_id,
            "simulation_spec_id": simulation_spec_id,
            "canonical_bar_set_id": canonical_bar_set_id,
            "market_data_parent_id": market_data_parent_id,
            "input_row_selector": input_row_selector,
            "fold_handling_mode": fold_handling_mode,
            "capital_reset_policy": capital_reset_policy,
            "prediction_column_list": prediction_column_list,
            "prediction_source_family": prediction_source_family,
            "score_semantics": score_semantics,
            "action_timing_policy": action_timing_policy,
            "decision_rule_family": decision_rule_family,
            "sizing_policy": sizing_policy,
            "order_model": order_model,
            "fill_model": fill_model,
            "fee_model": fee_model,
            "slippage_model": slippage_model,
            "mark_price_policy": mark_price_policy,
            "missing_market_data_policy": missing_market_data_policy,
            "determinism_mode": determinism_mode,
            "portfolio_base_currency": portfolio_base_currency,
            "initial_capital": initial_capital,
            "leverage_policy": leverage_policy,
            "shorting_policy": shorting_policy,
            "row_count_input": row_count_input,
            "row_count_selected": row_count_selected,
            "row_count_selected_by_fold_and_split": row_count_selected_by_fold_and_split,
            "excluded_row_count_total": excluded_row_count_total,
            "excluded_row_count_by_reason": excluded_row_count_by_reason,
            "decision_count_total": decision_count_total,
            "order_count_total": order_count_total,
            "rejected_order_count_total": rejected_order_count_total,
            "fill_count_total": fill_count_total,
            "trade_count_total": trade_count_total,
            "benchmark_symbol": benchmark_symbol,
            "basket_target_count": basket_target_count,
            "price_basis_truth": price_basis_truth,
            "temporal_evaluation_mode": temporal_evaluation_mode,
            "portfolio_start_ts": portfolio_start_ts,
            "portfolio_end_ts": portfolio_end_ts,
            "decision_log": decision_payloads,
            "order_log": order_payloads,
            "fill_log": fill_payloads,
            "trade_ledger": trade_payloads,
            "position_timeseries": position_payloads,
            "portfolio_timeseries": portfolio_payloads,
            "summary_metrics": summary_metrics_payload,
            "extra_manifest_fields": {} if extra_manifest_fields is None else extra_manifest_fields,
        }
    )


def _run_dir(db_path: str, simulation_run_id: str) -> Path:
    return get_simulation_artifact_root(db_path) / "simulation_runs" / simulation_run_id


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line:
            rows.append(json.loads(line))
    return rows


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "build_simulation_run_content_hash",
    "get_simulation_artifact_root",
    "get_simulation_run_manifest",
    "get_simulation_run_summary",
    "get_simulation_summary_metrics_payload",
    "list_simulation_decision_payloads",
    "list_simulation_fill_payloads",
    "list_simulation_order_payloads",
    "list_simulation_portfolio_payloads",
    "list_simulation_position_payloads",
    "list_simulation_trade_payloads",
    "utc_now",
    "write_simulation_run_artifact",
]
