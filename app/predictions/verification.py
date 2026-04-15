from __future__ import annotations

import json
from pathlib import Path

from app.artifact_paths import get_artifact_root
from app.db.connection import get_connection
from app.lineage import list_lineage_parents
from app.ml_strategy_registry import resolve_ml_promotion_lane_fields
from app.rule_strategy_registry import resolve_rule_promotion_lane_fields
from app.predictions.artifact_models import PredictionRunVerification
from app.predictions.artifacts import (
    build_prediction_artifact_content_hash,
    build_prediction_run_content_hash,
    get_prediction_artifact_manifest,
    get_prediction_run_manifest,
)
from app.predictions.ids import _validate_prefixed_id


def verify_prediction_run(db_path: str, prediction_run_id: str) -> PredictionRunVerification | None:
    _validate_prefixed_id(prediction_run_id, "prun_", "prediction_run_id")
    try:
        run_manifest = get_prediction_run_manifest(db_path, prediction_run_id)
    except FileNotFoundError:
        return None
    issues: list[str] = []
    artifact_ids = list(run_manifest["prediction_artifact_ids"])
    artifact_manifests = [get_prediction_artifact_manifest(db_path, artifact_id) for artifact_id in artifact_ids]
    artifact_content_hashes = [manifest["content_hash"] for manifest in artifact_manifests]
    computed_run_hash = build_prediction_run_content_hash(
        model_artifact_id=run_manifest["model_artifact_id"],
        dataset_build_id=run_manifest["dataset_build_id"],
        market_data_parent_id=run_manifest.get("market_data_parent_id"),
        prediction_spec_id=run_manifest["prediction_spec_id"],
        prediction_source_family=run_manifest.get("prediction_source_family", "trained_model"),
        score_semantics=run_manifest.get("score_semantics", "regression_forward_return"),
        rule_baseline_recipe=run_manifest.get("rule_baseline_recipe"),
        benchmark_symbol=run_manifest.get("benchmark_symbol"),
        basket_target_count=run_manifest.get("basket_target_count"),
        price_basis_truth=run_manifest.get("price_basis_truth"),
        temporal_evaluation_mode=run_manifest.get("temporal_evaluation_mode"),
        selected_fold_list=run_manifest["selected_fold_list"],
        selected_split_list=run_manifest["selected_split_list"],
        feature_column_list=run_manifest["feature_column_list"],
        output_column_list=run_manifest["output_column_list"],
        row_count_by_fold_and_split=run_manifest["row_count_by_fold_and_split"],
        excluded_membership_count_total=run_manifest["excluded_membership_count_total"],
        excluded_membership_count_by_reason=run_manifest["excluded_membership_count_by_reason"],
        prediction_artifact_content_hashes=artifact_content_hashes,
        extra_manifest_fields=_prediction_manifest_extra_fields(run_manifest),
    )
    if computed_run_hash != run_manifest["content_hash"]:
        issues.append("prediction_run manifest content_hash does not match computed payload hash")

    run_parent_map = {item["parent_role"]: item["parent_typed_id"] for item in list_lineage_parents(db_path, prediction_run_id)}
    if run_manifest.get("source_prediction_artifact_ids") is not None:
        expected_parent_map = {
            **{
                f"source_prediction_artifact_id__{index:03d}": source_prediction_artifact_id
                for index, source_prediction_artifact_id in enumerate(run_manifest["source_prediction_artifact_ids"])
            },
            "market_data_parent_id": run_manifest["market_data_parent_id"],
            "prediction_spec_id": run_manifest["prediction_spec_id"],
        }
        if run_parent_map != expected_parent_map:
            issues.append("prediction run lineage source_prediction_artifact_ids do not match manifest")
    elif run_manifest.get("source_prediction_artifact_id") is not None:
        if run_parent_map.get("source_prediction_artifact_id") != run_manifest["source_prediction_artifact_id"]:
            issues.append("prediction run lineage source_prediction_artifact_id does not match manifest")
        if run_parent_map.get("market_data_parent_id") != run_manifest["market_data_parent_id"]:
            issues.append("prediction run lineage market_data_parent_id does not match manifest")
    elif run_manifest.get("market_data_parent_id") is not None:
        if run_parent_map.get("market_data_parent_id") != run_manifest["market_data_parent_id"]:
            issues.append("prediction run lineage market_data_parent_id does not match manifest")
    else:
        if run_parent_map.get("model_artifact_id") != run_manifest["model_artifact_id"]:
            issues.append("prediction run lineage model_artifact_id does not match manifest")
        if run_parent_map.get("dataset_build_id") != run_manifest["dataset_build_id"]:
            issues.append("prediction run lineage dataset_build_id does not match manifest")
    if run_parent_map.get("prediction_spec_id") != run_manifest["prediction_spec_id"]:
        issues.append("prediction run lineage prediction_spec_id does not match manifest")
    if (
        run_manifest.get("ml_strategy_variant") is not None
        and run_manifest.get("prediction_stage_family") == "ml_strategy_month_end_projection"
        and run_manifest.get("promotion_lane_role") is not None
    ):
        lane_fields = resolve_ml_promotion_lane_fields(run_manifest)
        if run_manifest.get("promotion_lane_role") != lane_fields["promotion_lane_role"]:
            issues.append("prediction run promotion_lane_role does not match registry truth")
        if run_manifest.get("promotion_lane_role_resolution") != "explicit":
            issues.append("prediction run promotion_lane_role_resolution does not satisfy projection requirements")
    if (
        run_manifest.get("prediction_source_family") in {"rule_strategy", "rule_baseline"}
        and run_manifest.get("promotion_lane_role") is not None
    ):
        lane_fields = resolve_rule_promotion_lane_fields(run_manifest)
        if run_manifest.get("promotion_lane_role") != lane_fields["promotion_lane_role"]:
            issues.append("prediction run promotion_lane_role does not match registry truth")
        if run_manifest.get("promotion_lane_role_resolution") != "explicit":
            issues.append("prediction run promotion_lane_role_resolution does not satisfy strategy manifest requirements")

    for artifact_manifest in artifact_manifests:
        if artifact_manifest["prediction_run_id"] != prediction_run_id:
            issues.append("prediction artifact prediction_run_id does not match requested prediction run")
            continue
        rows_payload = _read_rows_payload(db_path, artifact_manifest["prediction_artifact_id"])
        semantic_rows = [_to_semantic_row_payload(row) for row in rows_payload]
        computed_artifact_hash = build_prediction_artifact_content_hash(
            model_artifact_id=artifact_manifest["model_artifact_id"],
            training_run_id=artifact_manifest["training_run_id"],
            dataset_build_id=artifact_manifest["dataset_build_id"],
            market_data_parent_id=artifact_manifest.get("market_data_parent_id"),
            prediction_spec_id=artifact_manifest["prediction_spec_id"],
            prediction_source_family=artifact_manifest.get("prediction_source_family", "trained_model"),
            score_semantics=artifact_manifest.get("score_semantics", "regression_forward_return"),
            rule_baseline_recipe=artifact_manifest.get("rule_baseline_recipe"),
            benchmark_symbol=artifact_manifest.get("benchmark_symbol"),
            basket_target_count=artifact_manifest.get("basket_target_count"),
            price_basis_truth=artifact_manifest.get("price_basis_truth"),
            temporal_evaluation_mode=artifact_manifest.get("temporal_evaluation_mode"),
            model_role=artifact_manifest["model_role"],
            input_membership_selector=artifact_manifest["input_membership_selector"],
            feature_column_list=artifact_manifest["feature_column_list"],
            output_column_list=artifact_manifest["output_column_list"],
            class_ordering=artifact_manifest["class_ordering"],
            missing_input_policy=artifact_manifest["missing_input_policy"],
            deployability_policy=artifact_manifest["deployability_policy"],
            determinism_mode=artifact_manifest["determinism_mode"],
            row_count_total=artifact_manifest["row_count_total"],
            row_count_by_fold_and_split=artifact_manifest["row_count_by_fold_and_split"],
            excluded_membership_count_total=artifact_manifest["excluded_membership_count_total"],
            excluded_membership_count_by_reason=artifact_manifest["excluded_membership_count_by_reason"],
            semantic_row_payloads=semantic_rows,
            extra_manifest_fields=_prediction_manifest_extra_fields(artifact_manifest),
        )
        if computed_artifact_hash != artifact_manifest["content_hash"]:
            issues.append("prediction artifact payload does not match manifest content_hash")
        db_rows = _list_prediction_row_payloads_from_db(db_path, artifact_manifest["prediction_artifact_id"])
        if rows_payload != db_rows:
            issues.append("prediction rows payload does not match db prediction_rows")
        artifact_parent_map = {
            item["parent_role"]: item["parent_typed_id"]
            for item in list_lineage_parents(db_path, artifact_manifest["prediction_artifact_id"])
        }
        if artifact_parent_map.get("prediction_run_id") != prediction_run_id:
            issues.append("prediction artifact lineage prediction_run_id does not match manifest")
        if (
            artifact_manifest.get("ml_strategy_variant") is not None
            and artifact_manifest.get("prediction_stage_family") == "ml_strategy_month_end_projection"
            and artifact_manifest.get("promotion_lane_role") is not None
        ):
            lane_fields = resolve_ml_promotion_lane_fields(artifact_manifest)
            if artifact_manifest.get("promotion_lane_role") != lane_fields["promotion_lane_role"]:
                issues.append("prediction artifact promotion_lane_role does not match registry truth")
            if artifact_manifest.get("promotion_lane_role_resolution") != "explicit":
                issues.append("prediction artifact promotion_lane_role_resolution does not satisfy projection requirements")
        if (
            artifact_manifest.get("prediction_source_family") in {"rule_strategy", "rule_baseline"}
            and artifact_manifest.get("promotion_lane_role") is not None
        ):
            lane_fields = resolve_rule_promotion_lane_fields(artifact_manifest)
            if artifact_manifest.get("promotion_lane_role") != lane_fields["promotion_lane_role"]:
                issues.append("prediction artifact promotion_lane_role does not match registry truth")
            if artifact_manifest.get("promotion_lane_role_resolution") != "explicit":
                issues.append("prediction artifact promotion_lane_role_resolution does not satisfy strategy manifest requirements")

    return PredictionRunVerification(prediction_run_id=prediction_run_id, ok=not issues, issues=tuple(issues))


def _read_rows_payload(db_path: str, prediction_artifact_id: str) -> list[dict[str, object]]:
    path = (
        get_artifact_root(db_path, "prediction_artifacts")
        / "prediction_artifacts"
        / prediction_artifact_id
        / "rows.jsonl"
    )
    rows: list[dict[str, object]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line:
            rows.append(json.loads(line))
    return rows


def _list_prediction_row_payloads_from_db(db_path: str, prediction_artifact_id: str) -> list[dict[str, object]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                prediction_artifact_id,
                prediction_run_id,
                model_artifact_id,
                training_run_id,
                dataset_build_id,
                observation_id,
                fold_id,
                split_name,
                source_fold_id,
                source_training_run_id,
                source_prediction_artifact_id,
                ticker,
                timeframe,
                as_of_ts,
                decision_ts,
                prediction_available_ts,
                pred__forward_return_5,
                pred__forward_return_20,
                pred__action_hold_monthly_return,
                rank__momentum_score,
                regime__benchmark_trend_gate
            FROM prediction_rows
            WHERE prediction_artifact_id = ?
            ORDER BY decision_ts ASC, ticker ASC, observation_id ASC
            """,
            (prediction_artifact_id,),
        ).fetchall()
    payloads = []
    for row in rows:
        payload = dict(row)
        if payload["pred__forward_return_5"] is not None:
            payload["pred__forward_return_5"] = f"{float(payload['pred__forward_return_5']):.12f}"
        if payload["pred__forward_return_20"] is not None:
            payload["pred__forward_return_20"] = f"{float(payload['pred__forward_return_20']):.12f}"
        if payload["pred__action_hold_monthly_return"] is not None:
            payload["pred__action_hold_monthly_return"] = f"{float(payload['pred__action_hold_monthly_return']):.12f}"
        if payload["rank__momentum_score"] is not None:
            payload["rank__momentum_score"] = f"{float(payload['rank__momentum_score']):.12f}"
        if payload["regime__benchmark_trend_gate"] is not None:
            payload["regime__benchmark_trend_gate"] = int(payload["regime__benchmark_trend_gate"])
        payloads.append(payload)
    return payloads


def _to_semantic_row_payload(row: dict[str, object]) -> dict[str, object]:
    return {
        "model_artifact_id": row["model_artifact_id"],
        "training_run_id": row["training_run_id"],
        "dataset_build_id": row["dataset_build_id"],
        "observation_id": row["observation_id"],
        "fold_id": row["fold_id"],
        "split_name": row["split_name"],
        "source_fold_id": row.get("source_fold_id"),
        "source_training_run_id": row.get("source_training_run_id"),
        "source_prediction_artifact_id": row.get("source_prediction_artifact_id"),
        "ticker": row["ticker"],
        "timeframe": row["timeframe"],
        "as_of_ts": row["as_of_ts"],
        "decision_ts": row.get("decision_ts", row["as_of_ts"]),
        "prediction_available_ts": row["prediction_available_ts"],
        "pred__forward_return_5": row["pred__forward_return_5"],
        "pred__forward_return_20": row.get("pred__forward_return_20"),
        "pred__action_hold_monthly_return": row.get("pred__action_hold_monthly_return"),
        "rank__momentum_score": row.get("rank__momentum_score"),
        "regime__benchmark_trend_gate": row.get("regime__benchmark_trend_gate"),
    }


def _prediction_manifest_extra_fields(manifest: dict[str, object]) -> dict[str, object] | None:
    extra_fields = {
        "label_column": manifest.get("label_column"),
        "training_target_column": manifest.get("training_target_column"),
        "label_formula_family": manifest.get("label_formula_family"),
        "target_horizon_family": manifest.get("target_horizon_family"),
        "target_horizon_bars": manifest.get("target_horizon_bars"),
        "target_alignment_truth": manifest.get("target_alignment_truth"),
        "valuation_convention": manifest.get("valuation_convention"),
        "decision_clock": manifest.get("decision_clock"),
        "action_timing_policy": manifest.get("action_timing_policy"),
        "rule_strategy_variant": manifest.get("rule_strategy_variant"),
        "momentum_formula_family": manifest.get("momentum_formula_family"),
        "gate_formula_family": manifest.get("gate_formula_family"),
        "regime_gate_semantics": manifest.get("regime_gate_semantics"),
        "gate_benchmark_symbol": manifest.get("gate_benchmark_symbol"),
        "gate_rule": manifest.get("gate_rule"),
        "turnover_policy_family": manifest.get("turnover_policy_family"),
        "entry_rank_threshold": manifest.get("entry_rank_threshold"),
        "exit_rank_threshold": manifest.get("exit_rank_threshold"),
        "classification_registry_version": manifest.get("classification_registry_version"),
        "classification_registry_mode": manifest.get("classification_registry_mode"),
        "classification_registry_hash": manifest.get("classification_registry_hash"),
        "classification_truth_status": manifest.get("classification_truth_status"),
        "adjusted_verification_status": manifest.get("adjusted_verification_status"),
        "adjusted_verification_reason": manifest.get("adjusted_verification_reason"),
        "promotion_readiness_status": manifest.get("promotion_readiness_status"),
        "promotion_lane_role": manifest.get("promotion_lane_role"),
        "promotion_lane_role_resolution": manifest.get("promotion_lane_role_resolution"),
        "promotion_blockers": manifest.get("promotion_blockers"),
        "benchmark_actionability_status": manifest.get("benchmark_actionability_status"),
        "benchmark_actionability_reason": manifest.get("benchmark_actionability_reason"),
        "walk_forward_fold_manifest": manifest.get("walk_forward_fold_manifest"),
        "walk_forward_fold_manifest_content_hash": manifest.get("walk_forward_fold_manifest_content_hash"),
        "walk_forward_fold_policy_hash": manifest.get("walk_forward_fold_policy_hash"),
        "candidate_fold_count": manifest.get("candidate_fold_count"),
        "realized_fold_count": manifest.get("realized_fold_count"),
        "prediction_stage_family": manifest.get("prediction_stage_family"),
        "prediction_artifact_role": manifest.get("prediction_artifact_role"),
        "source_prediction_artifact_id": manifest.get("source_prediction_artifact_id"),
        "source_prediction_artifact_ids": manifest.get("source_prediction_artifact_ids"),
    }
    if manifest.get("ml_strategy_variant") is not None:
        extra_fields.update(
            {
                "ml_strategy_variant": manifest.get("ml_strategy_variant"),
                "ml_score_usage_semantics": manifest.get("ml_score_usage_semantics"),
                "missing_prediction_policy": manifest.get("missing_prediction_policy"),
                "strategy_validity_truth": manifest.get("strategy_validity_truth"),
                "evaluation_family": manifest.get("evaluation_family"),
                "cost_application_truth": manifest.get("cost_application_truth"),
                "provenance_resolution": manifest.get("provenance_resolution"),
                "promotion_blocker_families": manifest.get("promotion_blocker_families"),
                "promotion_blockers_by_family": manifest.get("promotion_blockers_by_family"),
                "decision_coverage_rows": manifest.get("decision_coverage_rows"),
            }
        )
    extra_fields = {key: value for key, value in extra_fields.items() if value is not None}
    if not extra_fields:
        return None
    return extra_fields


__all__ = ["verify_prediction_run"]
