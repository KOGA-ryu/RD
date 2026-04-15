from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.artifact_paths import get_artifact_root
from app.hash_utils import sha256_json
from app.ml_strategy_registry import (
    resolve_ml_prediction_provenance,
    resolve_ml_promotion_lane_fields,
    resolve_ml_strategy_variant,
)
from app.predictions.artifact_models import PredictionArtifactSummary, PredictionRow, PredictionRunSummary
from app.predictions.ids import build_prediction_artifact_id
from app.predictions.prediction_spec import get_prediction_spec
from app.rule_strategy_registry import (
    resolve_prediction_research_provenance,
    resolve_rule_promotion_lane_fields,
)


def _resolve_prediction_lane_fields(manifest: dict[str, Any]) -> dict[str, Any]:
    if resolve_ml_strategy_variant(manifest) is not None:
        return resolve_ml_promotion_lane_fields(manifest)
    if manifest.get("prediction_source_family") in {"rule_strategy", "rule_baseline"}:
        return resolve_rule_promotion_lane_fields(manifest)
    return {
        "promotion_lane_role": None,
        "promotion_lane_role_resolution": None,
        "promotion_endpoint_selectable": None,
    }


def get_prediction_artifact_root(db_path: str) -> Path:
    return get_artifact_root(db_path, "prediction_artifacts")


def get_prediction_run_manifest(db_path: str, prediction_run_id: str) -> dict[str, Any]:
    return _read_json(get_prediction_artifact_root(db_path) / "prediction_runs" / prediction_run_id / "manifest.json")


def get_prediction_artifact_manifest(db_path: str, prediction_artifact_id: str) -> dict[str, Any]:
    return _read_json(get_prediction_artifact_root(db_path) / "prediction_artifacts" / prediction_artifact_id / "manifest.json")


def get_prediction_run_summary(db_path: str, prediction_run_id: str) -> PredictionRunSummary:
    manifest = get_prediction_run_manifest(db_path, prediction_run_id)
    prediction_spec = get_prediction_spec(manifest["prediction_spec_id"])
    lane_fields = _resolve_prediction_lane_fields(manifest)
    research_provenance = (
        resolve_ml_prediction_provenance(manifest)
        if resolve_ml_strategy_variant(manifest) is not None
        else resolve_prediction_research_provenance(manifest)
    )
    return PredictionRunSummary(
        prediction_run_id=manifest["prediction_run_id"],
        model_artifact_id=manifest["model_artifact_id"],
        dataset_build_id=manifest["dataset_build_id"],
        market_data_parent_id=manifest.get("market_data_parent_id"),
        prediction_spec_id=manifest["prediction_spec_id"],
        prediction_spec=prediction_spec,
        prediction_source_family=manifest.get("prediction_source_family", "trained_model"),
        rule_strategy_variant=manifest.get("rule_strategy_variant", manifest.get("rule_baseline_recipe")),
        ml_strategy_variant=resolve_ml_strategy_variant(manifest),
        promotion_lane_role=lane_fields["promotion_lane_role"],
        promotion_lane_role_resolution=lane_fields["promotion_lane_role_resolution"],
        ml_score_usage_semantics=manifest.get("ml_score_usage_semantics"),
        missing_prediction_policy=manifest.get("missing_prediction_policy"),
        strategy_validity_truth=manifest.get("strategy_validity_truth"),
        prediction_stage_family=manifest.get("prediction_stage_family"),
        prediction_artifact_role=manifest.get("prediction_artifact_role"),
        source_prediction_artifact_id=manifest.get("source_prediction_artifact_id"),
        source_prediction_artifact_ids=(
            None if manifest.get("source_prediction_artifact_ids") is None else tuple(manifest.get("source_prediction_artifact_ids", []))
        ),
        label_column=manifest.get("label_column"),
        training_target_column=manifest.get("training_target_column"),
        label_formula_family=manifest.get("label_formula_family"),
        target_horizon_family=manifest.get("target_horizon_family"),
        target_horizon_bars=manifest.get("target_horizon_bars"),
        target_alignment_truth=manifest.get("target_alignment_truth"),
        evaluation_family=manifest.get("evaluation_family"),
        valuation_convention=manifest.get("valuation_convention"),
        score_semantics=manifest.get("score_semantics", "regression_forward_return"),
        rule_baseline_recipe=manifest.get("rule_baseline_recipe"),
        regime_gate_semantics=manifest.get("regime_gate_semantics"),
        gate_benchmark_symbol=manifest.get("gate_benchmark_symbol"),
        gate_rule=manifest.get("gate_rule"),
        turnover_policy_family=manifest.get("turnover_policy_family"),
        entry_rank_threshold=manifest.get("entry_rank_threshold"),
        exit_rank_threshold=manifest.get("exit_rank_threshold"),
        selected_fold_list=tuple(manifest["selected_fold_list"]),
        selected_split_list=tuple(manifest["selected_split_list"]),
        feature_column_list=tuple(manifest["feature_column_list"]),
        output_column_list=tuple(manifest["output_column_list"]),
        row_count_by_fold_and_split=manifest["row_count_by_fold_and_split"],
        excluded_membership_count_total=manifest["excluded_membership_count_total"],
        excluded_membership_count_by_reason=manifest["excluded_membership_count_by_reason"],
        prediction_artifact_ids=tuple(manifest["prediction_artifact_ids"]),
        benchmark_symbol=manifest.get("benchmark_symbol"),
        basket_target_count=manifest.get("basket_target_count"),
        price_basis_truth=manifest.get("price_basis_truth"),
        temporal_evaluation_mode=manifest.get("temporal_evaluation_mode"),
        decision_clock=manifest.get("decision_clock"),
        momentum_formula_family=research_provenance.get("momentum_formula_family"),
        gate_formula_family=research_provenance.get("gate_formula_family"),
        cost_application_truth=research_provenance.get("cost_application_truth"),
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
        content_hash=manifest["content_hash"],
        code_version=manifest["code_version"],
        environment_reference=manifest["environment_reference"],
        run_started_at=manifest["run_started_at"],
        run_completed_at=manifest["run_completed_at"],
    )


def get_prediction_artifact_summary(db_path: str, prediction_artifact_id: str) -> PredictionArtifactSummary:
    manifest = get_prediction_artifact_manifest(db_path, prediction_artifact_id)
    prediction_spec = get_prediction_spec(manifest["prediction_spec_id"])
    lane_fields = _resolve_prediction_lane_fields(manifest)
    research_provenance = (
        resolve_ml_prediction_provenance(manifest)
        if resolve_ml_strategy_variant(manifest) is not None
        else resolve_prediction_research_provenance(manifest)
    )
    return PredictionArtifactSummary(
        prediction_artifact_id=manifest["prediction_artifact_id"],
        prediction_run_id=manifest["prediction_run_id"],
        model_artifact_id=manifest["model_artifact_id"],
        training_run_id=manifest["training_run_id"],
        dataset_build_id=manifest["dataset_build_id"],
        market_data_parent_id=manifest.get("market_data_parent_id"),
        prediction_spec_id=manifest["prediction_spec_id"],
        prediction_spec=prediction_spec,
        prediction_source_family=manifest.get("prediction_source_family", "trained_model"),
        rule_strategy_variant=manifest.get("rule_strategy_variant", manifest.get("rule_baseline_recipe")),
        ml_strategy_variant=resolve_ml_strategy_variant(manifest),
        promotion_lane_role=lane_fields["promotion_lane_role"],
        promotion_lane_role_resolution=lane_fields["promotion_lane_role_resolution"],
        ml_score_usage_semantics=manifest.get("ml_score_usage_semantics"),
        missing_prediction_policy=manifest.get("missing_prediction_policy"),
        strategy_validity_truth=manifest.get("strategy_validity_truth"),
        prediction_stage_family=manifest.get("prediction_stage_family"),
        prediction_artifact_role=manifest.get("prediction_artifact_role"),
        source_prediction_artifact_id=manifest.get("source_prediction_artifact_id"),
        source_prediction_artifact_ids=(
            None if manifest.get("source_prediction_artifact_ids") is None else tuple(manifest.get("source_prediction_artifact_ids", []))
        ),
        label_column=manifest.get("label_column"),
        training_target_column=manifest.get("training_target_column"),
        label_formula_family=manifest.get("label_formula_family"),
        target_horizon_family=manifest.get("target_horizon_family"),
        target_horizon_bars=manifest.get("target_horizon_bars"),
        target_alignment_truth=manifest.get("target_alignment_truth"),
        evaluation_family=manifest.get("evaluation_family"),
        valuation_convention=manifest.get("valuation_convention"),
        score_semantics=manifest.get("score_semantics", "regression_forward_return"),
        rule_baseline_recipe=manifest.get("rule_baseline_recipe"),
        regime_gate_semantics=manifest.get("regime_gate_semantics"),
        gate_benchmark_symbol=manifest.get("gate_benchmark_symbol"),
        gate_rule=manifest.get("gate_rule"),
        turnover_policy_family=manifest.get("turnover_policy_family"),
        entry_rank_threshold=manifest.get("entry_rank_threshold"),
        exit_rank_threshold=manifest.get("exit_rank_threshold"),
        model_role=manifest["model_role"],
        input_membership_selector=manifest["input_membership_selector"],
        feature_column_list=tuple(manifest["feature_column_list"]),
        output_column_list=tuple(manifest["output_column_list"]),
        class_ordering=manifest["class_ordering"],
        missing_input_policy=manifest["missing_input_policy"],
        deployability_policy=manifest["deployability_policy"],
        determinism_mode=manifest["determinism_mode"],
        row_count_total=manifest["row_count_total"],
        row_count_by_fold_and_split=manifest["row_count_by_fold_and_split"],
        excluded_membership_count_total=manifest["excluded_membership_count_total"],
        excluded_membership_count_by_reason=manifest["excluded_membership_count_by_reason"],
        benchmark_symbol=manifest.get("benchmark_symbol"),
        basket_target_count=manifest.get("basket_target_count"),
        price_basis_truth=manifest.get("price_basis_truth"),
        temporal_evaluation_mode=manifest.get("temporal_evaluation_mode"),
        decision_clock=manifest.get("decision_clock"),
        momentum_formula_family=research_provenance.get("momentum_formula_family"),
        gate_formula_family=research_provenance.get("gate_formula_family"),
        cost_application_truth=research_provenance.get("cost_application_truth"),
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
        content_hash=manifest["content_hash"],
        created_at=manifest["created_at"],
    )


def list_prediction_artifact_rows(db_path: str, prediction_artifact_id: str) -> list[PredictionRow]:
    return [
        PredictionRow(
            prediction_artifact_id=row["prediction_artifact_id"],
            prediction_run_id=row["prediction_run_id"],
            model_artifact_id=row["model_artifact_id"],
            training_run_id=row["training_run_id"],
            dataset_build_id=row["dataset_build_id"],
            observation_id=row["observation_id"],
            fold_id=row["fold_id"],
            split_name=row["split_name"],
            source_fold_id=row.get("source_fold_id"),
            source_training_run_id=row.get("source_training_run_id"),
            source_prediction_artifact_id=row.get("source_prediction_artifact_id"),
            ticker=row["ticker"],
            timeframe=row["timeframe"],
            as_of_ts=row["as_of_ts"],
            decision_ts=row.get("decision_ts", row["as_of_ts"]),
            prediction_available_ts=row["prediction_available_ts"],
            pred__forward_return_5=None
            if row.get("pred__forward_return_5") is None
            else float(row["pred__forward_return_5"]),
            pred__forward_return_20=None
            if row.get("pred__forward_return_20") is None
            else float(row["pred__forward_return_20"]),
            pred__action_hold_monthly_return=None
            if row.get("pred__action_hold_monthly_return") is None
            else float(row["pred__action_hold_monthly_return"]),
            rank__momentum_score=None
            if row.get("rank__momentum_score") is None
            else float(row["rank__momentum_score"]),
            regime__benchmark_trend_gate=None
            if row.get("regime__benchmark_trend_gate") is None
            else int(row["regime__benchmark_trend_gate"]),
        )
        for row in _read_jsonl(
            get_prediction_artifact_root(db_path)
            / "prediction_artifacts"
            / prediction_artifact_id
            / "rows.jsonl"
        )
    ]


def build_prediction_artifact_content_hash(
    *,
    model_artifact_id: str | None,
    training_run_id: str | None,
    dataset_build_id: str | None,
    market_data_parent_id: str | None,
    prediction_spec_id: str,
    prediction_source_family: str,
    score_semantics: str,
    rule_baseline_recipe: str | None,
    benchmark_symbol: str | None,
    basket_target_count: int | None,
    price_basis_truth: str | None,
    temporal_evaluation_mode: str | None,
    model_role: str,
    input_membership_selector: dict[str, object],
    feature_column_list: list[str],
    output_column_list: list[str],
    class_ordering: str | None,
    missing_input_policy: str,
    deployability_policy: str,
    determinism_mode: str,
    row_count_total: int,
    row_count_by_fold_and_split: dict[str, dict[str, int]],
    excluded_membership_count_total: int,
    excluded_membership_count_by_reason: dict[str, int],
    semantic_row_payloads: list[dict[str, object]],
    extra_manifest_fields: dict[str, object] | None = None,
) -> str:
    return sha256_json(
        {
            "model_artifact_id": model_artifact_id,
            "training_run_id": training_run_id,
            "dataset_build_id": dataset_build_id,
            "market_data_parent_id": market_data_parent_id,
            "prediction_spec_id": prediction_spec_id,
            "prediction_source_family": prediction_source_family,
            "score_semantics": score_semantics,
            "rule_baseline_recipe": rule_baseline_recipe,
            "benchmark_symbol": benchmark_symbol,
            "basket_target_count": basket_target_count,
            "price_basis_truth": price_basis_truth,
            "temporal_evaluation_mode": temporal_evaluation_mode,
            "model_role": model_role,
            "input_membership_selector": input_membership_selector,
            "feature_column_list": feature_column_list,
            "output_column_list": output_column_list,
            "class_ordering": class_ordering,
            "missing_input_policy": missing_input_policy,
            "deployability_policy": deployability_policy,
            "determinism_mode": determinism_mode,
            "row_count_total": row_count_total,
            "row_count_by_fold_and_split": row_count_by_fold_and_split,
            "excluded_membership_count_total": excluded_membership_count_total,
            "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
            "extra_manifest_fields": {} if extra_manifest_fields is None else extra_manifest_fields,
            "rows": semantic_row_payloads,
        }
    )


def build_prediction_run_content_hash(
    *,
    model_artifact_id: str | None,
    dataset_build_id: str | None,
    market_data_parent_id: str | None,
    prediction_spec_id: str,
    prediction_source_family: str,
    score_semantics: str,
    rule_baseline_recipe: str | None,
    benchmark_symbol: str | None,
    basket_target_count: int | None,
    price_basis_truth: str | None,
    temporal_evaluation_mode: str | None,
    selected_fold_list: list[str],
    selected_split_list: list[str],
    feature_column_list: list[str],
    output_column_list: list[str],
    row_count_by_fold_and_split: dict[str, dict[str, int]],
    excluded_membership_count_total: int,
    excluded_membership_count_by_reason: dict[str, int],
    prediction_artifact_content_hashes: list[str],
    extra_manifest_fields: dict[str, object] | None = None,
) -> str:
    return sha256_json(
        {
            "model_artifact_id": model_artifact_id,
            "dataset_build_id": dataset_build_id,
            "market_data_parent_id": market_data_parent_id,
            "prediction_spec_id": prediction_spec_id,
            "prediction_source_family": prediction_source_family,
            "score_semantics": score_semantics,
            "rule_baseline_recipe": rule_baseline_recipe,
            "benchmark_symbol": benchmark_symbol,
            "basket_target_count": basket_target_count,
            "price_basis_truth": price_basis_truth,
            "temporal_evaluation_mode": temporal_evaluation_mode,
            "selected_fold_list": selected_fold_list,
            "selected_split_list": selected_split_list,
            "feature_column_list": feature_column_list,
            "output_column_list": output_column_list,
            "row_count_by_fold_and_split": row_count_by_fold_and_split,
            "excluded_membership_count_total": excluded_membership_count_total,
            "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
            "extra_manifest_fields": {} if extra_manifest_fields is None else extra_manifest_fields,
            "prediction_artifact_content_hashes": prediction_artifact_content_hashes,
        }
    )


def write_prediction_artifact(
    *,
    db_path: str,
    prediction_run_id: str,
    model_artifact_id: str | None,
    training_run_id: str | None,
    dataset_build_id: str | None,
    market_data_parent_id: str | None,
    prediction_spec_id: str,
    prediction_spec_version: str,
    prediction_source_family: str,
    score_semantics: str,
    rule_baseline_recipe: str | None,
    benchmark_symbol: str | None,
    basket_target_count: int | None,
    price_basis_truth: str | None,
    temporal_evaluation_mode: str | None,
    model_role: str,
    input_membership_selector: dict[str, object],
    feature_column_list: list[str],
    output_column_list: list[str],
    class_ordering: str | None,
    missing_input_policy: str,
    deployability_policy: str,
    determinism_mode: str,
    excluded_membership_count_total: int,
    excluded_membership_count_by_reason: dict[str, int],
    semantic_row_payloads: list[dict[str, object]],
    extra_manifest_fields: dict[str, object] | None = None,
) -> dict[str, Any]:
    created_at = _utc_now()
    normalized_row_payloads = _normalize_prediction_row_payloads(semantic_row_payloads)
    row_count_total = len(normalized_row_payloads)
    row_count_by_fold_and_split = _build_row_count_by_fold_and_split(normalized_row_payloads)
    content_hash = build_prediction_artifact_content_hash(
        model_artifact_id=model_artifact_id,
        training_run_id=training_run_id,
        dataset_build_id=dataset_build_id,
        market_data_parent_id=market_data_parent_id,
        prediction_spec_id=prediction_spec_id,
        prediction_source_family=prediction_source_family,
        score_semantics=score_semantics,
        rule_baseline_recipe=rule_baseline_recipe,
        benchmark_symbol=benchmark_symbol,
        basket_target_count=basket_target_count,
        price_basis_truth=price_basis_truth,
        temporal_evaluation_mode=temporal_evaluation_mode,
        model_role=model_role,
        input_membership_selector=input_membership_selector,
        feature_column_list=feature_column_list,
        output_column_list=output_column_list,
        class_ordering=class_ordering,
        missing_input_policy=missing_input_policy,
        deployability_policy=deployability_policy,
        determinism_mode=determinism_mode,
        row_count_total=row_count_total,
        row_count_by_fold_and_split=row_count_by_fold_and_split,
        excluded_membership_count_total=excluded_membership_count_total,
        excluded_membership_count_by_reason=excluded_membership_count_by_reason,
        semantic_row_payloads=normalized_row_payloads,
        extra_manifest_fields=extra_manifest_fields,
    )
    prediction_artifact_id = build_prediction_artifact_id(
        prediction_run_id=prediction_run_id,
        content_hash=content_hash,
    )
    manifest = {
        "artifact_type": "prediction_artifact",
        "prediction_artifact_id": prediction_artifact_id,
        "prediction_run_id": prediction_run_id,
        "model_artifact_id": model_artifact_id,
        "training_run_id": training_run_id,
        "dataset_build_id": dataset_build_id,
        "market_data_parent_id": market_data_parent_id,
        "prediction_spec_id": prediction_spec_id,
        "prediction_spec_version": prediction_spec_version,
        "prediction_source_family": prediction_source_family,
        "score_semantics": score_semantics,
        "rule_baseline_recipe": rule_baseline_recipe,
        "benchmark_symbol": benchmark_symbol,
        "basket_target_count": basket_target_count,
        "price_basis_truth": price_basis_truth,
        "temporal_evaluation_mode": temporal_evaluation_mode,
        "model_role": model_role,
        "input_membership_selector": input_membership_selector,
        "feature_column_list": feature_column_list,
        "output_column_list": output_column_list,
        "class_ordering": class_ordering,
        "missing_input_policy": missing_input_policy,
        "deployability_policy": deployability_policy,
        "determinism_mode": determinism_mode,
        "row_count_total": row_count_total,
        "row_count_by_fold_and_split": row_count_by_fold_and_split,
        "excluded_membership_count_total": excluded_membership_count_total,
        "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
        "content_hash": content_hash,
        "created_at": created_at,
    }
    if extra_manifest_fields:
        manifest.update(extra_manifest_fields)
    stored_rows = [
        {
            "prediction_artifact_id": prediction_artifact_id,
            "prediction_run_id": prediction_run_id,
            **row_payload,
        }
        for row_payload in normalized_row_payloads
    ]
    artifact_dir = get_prediction_artifact_root(db_path) / "prediction_artifacts" / prediction_artifact_id
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    rows_path = artifact_dir / "rows.jsonl"
    if not manifest_path.exists():
        _write_json(manifest_path, manifest)
    else:
        manifest = _read_json(manifest_path)
    if not rows_path.exists():
        _write_jsonl(rows_path, stored_rows)
    else:
        stored_rows = _read_jsonl(rows_path)
    return {
        "manifest": manifest,
        "prediction_artifact_id": manifest["prediction_artifact_id"],
        "content_hash": manifest["content_hash"],
        "manifest_path": str(manifest_path),
        "rows_path": str(rows_path),
        "stored_rows": stored_rows,
    }


def write_prediction_run_artifact(
    *,
    db_path: str,
    manifest: dict[str, Any],
) -> dict[str, Any]:
    artifact_dir = get_prediction_artifact_root(db_path) / "prediction_runs" / manifest["prediction_run_id"]
    artifact_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = artifact_dir / "manifest.json"
    if not manifest_path.exists():
        _write_json(manifest_path, manifest)
    else:
        manifest = _read_json(manifest_path)
    return {
        "manifest": manifest,
        "manifest_path": str(manifest_path),
    }


def _build_row_count_by_fold_and_split(rows: list[dict[str, object]]) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    for row in rows:
        fold_counts = counts.setdefault(str(row["fold_id"]), {})
        split_name = str(row["split_name"])
        fold_counts[split_name] = fold_counts.get(split_name, 0) + 1
    return counts


def _normalize_prediction_row_payloads(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    normalized_rows: list[dict[str, object]] = []
    for row in rows:
        normalized_rows.append(
            {
                **row,
                "source_fold_id": row.get("source_fold_id"),
                "source_training_run_id": row.get("source_training_run_id"),
                "source_prediction_artifact_id": row.get("source_prediction_artifact_id"),
                "pred__forward_return_5": row.get("pred__forward_return_5"),
                "pred__forward_return_20": row.get("pred__forward_return_20"),
                "pred__action_hold_monthly_return": row.get("pred__action_hold_monthly_return"),
                "rank__momentum_score": row.get("rank__momentum_score"),
                "regime__benchmark_trend_gate": row.get("regime__benchmark_trend_gate"),
            }
        )
    return normalized_rows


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


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "build_prediction_artifact_content_hash",
    "build_prediction_run_content_hash",
    "get_prediction_artifact_manifest",
    "get_prediction_artifact_root",
    "get_prediction_artifact_summary",
    "get_prediction_run_manifest",
    "get_prediction_run_summary",
    "list_prediction_artifact_rows",
    "write_prediction_artifact",
    "write_prediction_run_artifact",
]
