from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from app.artifact_paths import get_artifact_root
from app.dataset_builder import get_dataset_fold_memberships, get_dataset_row
from app.dataset_builder import get_dataset_build_summary
from app.dataset_builder.artifact_models import DatasetFoldMembership, DatasetRow
from app.db.connection import get_connection
from app.db.prediction_schema_compat import ensure_prediction_schema_compat
from app.lineage import (
    register_prediction_artifact,
    register_prediction_run,
    register_prediction_spec,
)
from app.market_data import list_market_data_parent_rows_by_id
from app.market_data.artifacts import get_market_data_parent_manifest_by_id
from app.market_data.backtesting_policy import get_classification_registry_provenance
from app.hash_utils import sha256_json
from app.label_store import list_label_set_artifact_rows
from app.market_data.truth_constants import CLASSIFICATION_TRUTH_STATUS
from app.market_data.universe_reporting import build_daily_universe_evaluation_rows, iso_ts_to_date
from app.ml_strategy_promotion import (
    build_ml_strategy_benchmark_preflight,
    build_ml_strategy_decision_ts_values,
    build_ml_strategy_promotion_state,
    payload_matches_profile_for_variant,
)
from app.ml_strategy_registry import (
    ML_STRATEGY_OLS_MONTHLY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
    ML_EVALUATION_FAMILY_WALK_FORWARD,
    PREDICTION_ARTIFACT_ROLE_ORDINARY,
    PREDICTION_ARTIFACT_ROLE_PROJECTION,
    PREDICTION_STAGE_FAMILY_ORDINARY,
    PREDICTION_STAGE_FAMILY_PROJECTION,
    get_ml_strategy_profile,
    PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT,
    resolve_ml_prediction_provenance,
    resolve_ml_promotion_lane_fields,
)
from app.predictions.artifacts import (
    build_prediction_run_content_hash,
    get_prediction_artifact_manifest,
    get_prediction_artifact_summary,
    list_prediction_artifact_rows,
    write_prediction_artifact,
    write_prediction_run_artifact,
)
from app.predictions.ids import build_prediction_run_id
from app.predictions.prediction_spec import (
    PredictionSpec,
    get_default_ml_strategy_model_prediction_spec,
    get_default_prediction_spec,
    get_default_ml_strategy_prediction_spec,
    get_default_rule_baseline_prediction_spec,
    get_default_rule_strategy_prediction_spec,
    get_prediction_spec,
    RULE_STRATEGY_BASELINE_VARIANT,
    RULE_STRATEGY_REGIME_GATED_VARIANT,
    strategy_variant_uses_regime_gate,
)
from app.rule_strategy_registry import (
    PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT as RULE_PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT,
    resolve_rule_promotion_lane_fields,
    rule_strategy_variant_is_promotion_candidate,
)
from app.rule_strategy_promotion import (
    build_rule_strategy_fold_manifest,
    build_rule_strategy_promotion_state,
    list_month_end_dates,
)
from app.ml_strategy_walk_forward import build_ml_walk_forward_fold_manifest_content_hash
from app.predictions.serialization import canonicalize_prediction_float
from app.training import get_model_artifact


def run_prediction(
    *,
    db_path: str,
    model_artifact_id: str,
    dataset_build_id: str,
    prediction_spec_id: str | None = None,
    prediction_spec: PredictionSpec | None = None,
    selected_fold_list: list[str] | None = None,
    selected_split_list: list[str] | None = None,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> dict[str, Any]:
    if prediction_spec is not None and prediction_spec_id is not None:
        raise ValueError("prediction_spec and prediction_spec_id are mutually exclusive")
    prediction_spec = (
        prediction_spec
        if prediction_spec is not None
        else (get_default_prediction_spec() if prediction_spec_id is None else get_prediction_spec(prediction_spec_id))
    )
    model_artifact = get_model_artifact(db_path, model_artifact_id)
    if model_artifact is None:
        raise KeyError(f"unknown model_artifact_id: {model_artifact_id}")
    dataset_build_summary = get_dataset_build_summary(db_path, dataset_build_id)
    strategy_market_data_parent_id = (
        dataset_build_summary.market_data_parent_id
        if prediction_spec.payload.get("ml_strategy_variant") is not None
        else None
    )
    prediction_run_id = build_prediction_run_id()
    run_started_at = _utc_now()
    selector = prediction_spec.payload["input_row_selector"]
    selected_fold_list = list(selector["fold_ids"]) if selected_fold_list is None else list(selected_fold_list)
    selected_split_list = list(selector["split_names"]) if selected_split_list is None else list(selected_split_list)
    selector = {
        **selector,
        "fold_ids": selected_fold_list,
        "split_names": selected_split_list,
    }
    memberships = _load_selected_memberships(
        db_path=db_path,
        dataset_build_id=dataset_build_id,
        selected_fold_list=selected_fold_list,
        selected_split_list=selected_split_list,
    )
    excluded_membership_count_by_reason: dict[str, int] = {}
    if prediction_spec.payload.get("ml_strategy_variant") is not None:
        if strategy_market_data_parent_id is None:
            raise ValueError("ml strategy prediction requires dataset_build market_data_parent_id")
        month_end_decision_ts_values = _resolve_month_end_decision_ts_values(
            db_path=db_path,
            market_data_parent_id=strategy_market_data_parent_id,
        )
        memberships, excluded_membership_count_by_reason = _select_ml_strategy_memberships(
            memberships=memberships,
            month_end_decision_ts_values=month_end_decision_ts_values,
        )
    feature_column_list = list(model_artifact.feature_column_list)
    _validate_feature_resolution(feature_column_list)

    semantic_row_payloads = [
        _score_membership(
            db_path=db_path,
            membership=membership,
            dataset_build_id=dataset_build_id,
            model_artifact=model_artifact,
            feature_column_list=feature_column_list,
            prediction_spec=prediction_spec,
        )
        for membership in memberships
    ]
    excluded_membership_count_total = sum(excluded_membership_count_by_reason.values())
    ml_decision_coverage_rows: list[dict[str, object]] | None = None
    ml_strategy_extra_fields: dict[str, object] | None = None
    if prediction_spec.payload.get("ml_strategy_variant") is not None:
        if strategy_market_data_parent_id is None:
            raise ValueError("ml strategy prediction requires dataset_build market_data_parent_id")
        ml_decision_coverage_rows = _build_ml_strategy_decision_coverage_rows(
            db_path=db_path,
            market_data_parent_id=strategy_market_data_parent_id,
            dataset_build_summary=dataset_build_summary,
            semantic_row_payloads=semantic_row_payloads,
            classification_registry_path=classification_registry_path,
            classification_overrides=classification_overrides,
        )
        ml_parent_manifest = get_market_data_parent_manifest_by_id(db_path, strategy_market_data_parent_id)
        ml_parent_rows = list_market_data_parent_rows_by_id(db_path, strategy_market_data_parent_id)
        ml_strategy_variant = str(prediction_spec.payload["ml_strategy_variant"])
        ml_profile = get_ml_strategy_profile(ml_strategy_variant)
        ml_provenance = resolve_ml_prediction_provenance(prediction_spec.payload)
        benchmark_preflight = build_ml_strategy_benchmark_preflight(
            parent_rows=ml_parent_rows,
            decision_ts_values=build_ml_strategy_decision_ts_values(
                {"decision_coverage_rows": ml_decision_coverage_rows}
            ),
            benchmark_symbol=ml_profile.benchmark_symbol,
            expected_decision_clock=ml_profile.decision_clock,
            expected_action_timing_policy=ml_profile.action_timing_policy,
            expected_valuation_convention=ml_profile.valuation_convention,
            observed_decision_clock=(
                None
                if prediction_spec.payload.get("decision_clock") is None
                else str(prediction_spec.payload.get("decision_clock"))
            ),
            observed_action_timing_policy=(
                None
                if prediction_spec.payload.get("action_timing_policy") is None
                else str(prediction_spec.payload.get("action_timing_policy"))
            ),
            observed_valuation_convention=(
                None
                if prediction_spec.payload.get("valuation_convention") is None
                else str(prediction_spec.payload.get("valuation_convention"))
            ),
            target_horizon_family=(
                None
                if prediction_spec.payload.get("target_horizon_family") is None
                else str(prediction_spec.payload.get("target_horizon_family"))
            ),
            parent_adjusted_open_provenance_status=(
                None
                if ml_parent_manifest.get("adjusted_open_provenance_status") is None
                else str(ml_parent_manifest.get("adjusted_open_provenance_status"))
            ),
        )
        promotion_state = build_ml_strategy_promotion_state(
            profile=ml_profile,
            parent_adjusted_verification_status=(
                None
                if ml_parent_manifest.get("adjusted_verification_status") is None
                else str(ml_parent_manifest.get("adjusted_verification_status"))
            ),
            parent_adjusted_verification_reason=(
                None
                if ml_parent_manifest.get("adjusted_verification_reason") is None
                else str(ml_parent_manifest.get("adjusted_verification_reason"))
            ),
            parent_adjusted_open_provenance_status=(
                None
                if ml_parent_manifest.get("adjusted_open_provenance_status") is None
                else str(ml_parent_manifest.get("adjusted_open_provenance_status"))
            ),
            parent_adjusted_open_provenance_reason=(
                None
                if ml_parent_manifest.get("adjusted_open_provenance_reason") is None
                else str(ml_parent_manifest.get("adjusted_open_provenance_reason"))
            ),
            classification_truth_status=str(
                get_classification_registry_provenance(
                    classification_registry_path=classification_registry_path,
                )["classification_truth_status"]
            ),
            provenance_resolution=str(ml_provenance["provenance_resolution"]),
            semantic_payload_matches=payload_matches_profile_for_variant(prediction_spec.payload, ml_profile),
            benchmark_preflight=benchmark_preflight,
        )
        ml_strategy_extra_fields = _build_ml_strategy_promotion_extra_fields(
            payload=prediction_spec.payload,
            market_data_parent_id=strategy_market_data_parent_id,
            decision_coverage_rows=ml_decision_coverage_rows,
            classification_registry_path=classification_registry_path,
            benchmark_preflight=benchmark_preflight,
            promotion_state=promotion_state,
            provenance_resolution=str(ml_provenance["provenance_resolution"]),
        )
    schema_compat = ensure_prediction_schema_compat(db_path)
    prediction_artifact = write_prediction_artifact(
        db_path=db_path,
        prediction_run_id=prediction_run_id,
        model_artifact_id=model_artifact.model_artifact_id,
        training_run_id=model_artifact.training_run_id,
        dataset_build_id=dataset_build_id,
        market_data_parent_id=strategy_market_data_parent_id,
        prediction_spec_id=prediction_spec.prediction_spec_id,
        prediction_spec_version=prediction_spec.version,
        prediction_source_family=prediction_spec.payload["prediction_source_family"],
        score_semantics=prediction_spec.payload["score_semantics"],
        rule_baseline_recipe=prediction_spec.payload["rule_baseline_recipe"],
        benchmark_symbol=prediction_spec.payload["benchmark_symbol"],
        basket_target_count=prediction_spec.payload["basket_target_count"],
        price_basis_truth=prediction_spec.payload["price_basis_truth"],
        temporal_evaluation_mode=prediction_spec.payload["temporal_evaluation_mode"],
        model_role=model_artifact.model_role,
        input_membership_selector=selector,
        feature_column_list=feature_column_list,
        output_column_list=list(prediction_spec.output_column_list),
        class_ordering=None,
        missing_input_policy=prediction_spec.payload["missing_input_policy"],
        deployability_policy=prediction_spec.payload["deployability_policy"],
        determinism_mode=prediction_spec.payload["determinism_mode"],
        excluded_membership_count_total=excluded_membership_count_total,
        excluded_membership_count_by_reason=excluded_membership_count_by_reason,
        semantic_row_payloads=semantic_row_payloads,
        extra_manifest_fields=_merge_manifest_extra_fields(
            _prediction_stage_extra_fields(prediction_spec.payload),
            _prediction_research_extra_fields(prediction_spec.payload),
            ml_strategy_extra_fields,
        ),
    )
    run_completed_at = _utc_now()
    run_manifest = {
        "artifact_type": "prediction_run",
        "prediction_run_id": prediction_run_id,
        "model_artifact_id": model_artifact.model_artifact_id,
        "dataset_build_id": dataset_build_id,
        "market_data_parent_id": strategy_market_data_parent_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_spec_version": prediction_spec.version,
        "prediction_source_family": prediction_spec.payload["prediction_source_family"],
        "score_semantics": prediction_spec.payload["score_semantics"],
        "rule_baseline_recipe": prediction_spec.payload["rule_baseline_recipe"],
        "benchmark_symbol": prediction_spec.payload["benchmark_symbol"],
        "basket_target_count": prediction_spec.payload["basket_target_count"],
        "price_basis_truth": prediction_spec.payload["price_basis_truth"],
        "temporal_evaluation_mode": prediction_spec.payload["temporal_evaluation_mode"],
        "ml_strategy_variant": prediction_spec.payload.get("ml_strategy_variant"),
        "ml_score_usage_semantics": prediction_spec.payload.get("ml_score_usage_semantics"),
        "missing_prediction_policy": prediction_spec.payload.get("missing_prediction_policy"),
        "strategy_validity_truth": prediction_spec.payload.get("strategy_validity_truth"),
        "prediction_stage_family": prediction_spec.payload.get("prediction_stage_family"),
        "prediction_artifact_role": prediction_spec.payload.get("prediction_artifact_role"),
        "source_prediction_artifact_id": prediction_spec.payload.get("source_prediction_artifact_id"),
        "label_formula_family": prediction_spec.payload.get("label_formula_family"),
        "target_horizon_family": prediction_spec.payload.get("target_horizon_family"),
        "target_horizon_bars": prediction_spec.payload.get("target_horizon_bars"),
        "target_alignment_truth": prediction_spec.payload.get("target_alignment_truth"),
        "evaluation_family": prediction_spec.payload.get("evaluation_family"),
        "valuation_convention": prediction_spec.payload.get("valuation_convention"),
        "cost_application_truth": prediction_spec.payload.get("cost_application_truth"),
        "momentum_formula_family": prediction_spec.payload.get("momentum_formula_family"),
        "gate_formula_family": prediction_spec.payload.get("gate_formula_family"),
        "selected_fold_list": selected_fold_list,
        "selected_split_list": selected_split_list,
        "feature_column_list": feature_column_list,
        "output_column_list": list(prediction_spec.output_column_list),
        "row_count_by_fold_and_split": prediction_artifact["manifest"]["row_count_by_fold_and_split"],
        "excluded_membership_count_total": excluded_membership_count_total,
        "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
        "prediction_artifact_ids": [prediction_artifact["prediction_artifact_id"]],
        "content_hash": build_prediction_run_content_hash(
            model_artifact_id=model_artifact.model_artifact_id,
            dataset_build_id=dataset_build_id,
            market_data_parent_id=strategy_market_data_parent_id,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            prediction_source_family=prediction_spec.payload["prediction_source_family"],
            score_semantics=prediction_spec.payload["score_semantics"],
            rule_baseline_recipe=prediction_spec.payload["rule_baseline_recipe"],
            benchmark_symbol=prediction_spec.payload["benchmark_symbol"],
            basket_target_count=prediction_spec.payload["basket_target_count"],
            price_basis_truth=prediction_spec.payload["price_basis_truth"],
            temporal_evaluation_mode=prediction_spec.payload["temporal_evaluation_mode"],
            selected_fold_list=selected_fold_list,
            selected_split_list=selected_split_list,
            feature_column_list=feature_column_list,
            output_column_list=list(prediction_spec.output_column_list),
            row_count_by_fold_and_split=prediction_artifact["manifest"]["row_count_by_fold_and_split"],
            excluded_membership_count_total=excluded_membership_count_total,
            excluded_membership_count_by_reason=excluded_membership_count_by_reason,
            prediction_artifact_content_hashes=[prediction_artifact["content_hash"]],
            extra_manifest_fields=_merge_manifest_extra_fields(
                _prediction_stage_extra_fields(prediction_spec.payload),
                _prediction_research_extra_fields(prediction_spec.payload),
                ml_strategy_extra_fields,
            ),
        ),
        "code_version": None,
        "environment_reference": None,
        "run_started_at": run_started_at,
        "run_completed_at": run_completed_at,
    }
    prediction_run = write_prediction_run_artifact(db_path=db_path, manifest=run_manifest)

    with get_connection(db_path) as conn:
        _persist_prediction_run(conn, prediction_run["manifest"])
        _persist_prediction_artifact(conn, prediction_artifact["manifest"])
        _persist_prediction_rows(conn, prediction_artifact["stored_rows"])
        register_prediction_spec(
            conn,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            version=prediction_spec.version,
            content_hash=prediction_spec.content_hash,
            registered_at=run_started_at,
        )
        register_prediction_run(
            conn,
            manifest=prediction_run["manifest"],
            materialized_at=run_completed_at,
            manifest_path=prediction_run["manifest_path"],
        )
        register_prediction_artifact(
            conn,
            manifest=prediction_artifact["manifest"],
            materialized_at=prediction_artifact["manifest"]["created_at"],
            manifest_path=prediction_artifact["manifest_path"],
            rows_path=prediction_artifact["rows_path"],
        )
        conn.commit()

    return {
        "prediction_run_id": prediction_run_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_artifact_id": prediction_artifact["prediction_artifact_id"],
        "content_hash": prediction_artifact["content_hash"],
        "schema_compat": schema_compat.to_dict(),
    }


def run_rule_strategy_prediction(
    *,
    db_path: str,
    market_data_parent_id: str,
    strategy_variant: str = RULE_STRATEGY_BASELINE_VARIANT,
    evaluation_mode: str = "provisional_full_history",
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
    prediction_spec_id: str | None = None,
) -> dict[str, Any]:
    prediction_spec = (
        get_default_rule_strategy_prediction_spec(
            strategy_variant=strategy_variant,
            evaluation_mode=evaluation_mode,
        )
        if prediction_spec_id is None
        else get_prediction_spec(prediction_spec_id)
    )
    if prediction_spec.payload["prediction_source_family"] not in {"rule_strategy", "rule_baseline"}:
        raise ValueError("rule strategy prediction requires a rule_strategy-compatible prediction_spec")
    resolved_strategy_variant = str(
        prediction_spec.payload.get("rule_strategy_variant", prediction_spec.payload.get("rule_baseline_recipe"))
    )
    parent_manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    parent_price_basis_truth = _resolve_parent_price_basis_truth(parent_manifest)
    if prediction_spec_id is None:
        prediction_spec = get_default_rule_strategy_prediction_spec(
            strategy_variant=resolved_strategy_variant,
            evaluation_mode=evaluation_mode,
            price_basis_truth=parent_price_basis_truth,
        )

    evaluation_rows = build_daily_universe_evaluation_rows(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    if not evaluation_rows:
        raise ValueError("market_data_parent has no evaluation rows for rule strategy scoring")
    fold_manifest = build_rule_strategy_fold_manifest(
        parent_rows=list_market_data_parent_rows_by_id(db_path, market_data_parent_id),
        evaluation_rows=evaluation_rows,
        strategy_variant=resolved_strategy_variant,
        benchmark_symbol=str(prediction_spec.payload["benchmark_symbol"]),
    )
    if evaluation_mode == "promotion_walk_forward":
        if not rule_strategy_variant_is_promotion_candidate(resolved_strategy_variant):
            raise ValueError("promotion_walk_forward requires a promotion_candidate_in_principle rule strategy variant")
        if parent_manifest.get("adjusted_verification_status") != "verified":
            raise ValueError("promotion_walk_forward requires adjusted_verification_status=verified for market_data_parent")

    prediction_run_id = build_prediction_run_id()
    run_started_at = _utc_now()
    selector = prediction_spec.payload["input_row_selector"]
    semantic_row_payloads, excluded_membership_count_by_reason = _build_rule_strategy_row_payloads(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        prediction_spec=prediction_spec,
        evaluation_rows=evaluation_rows,
        fold_manifest=fold_manifest,
    )
    if evaluation_mode == "promotion_walk_forward" and not semantic_row_payloads:
        raise ValueError("promotion_walk_forward could not realize any eligible walk-forward folds")
    excluded_membership_count_total = sum(excluded_membership_count_by_reason.values())
    selected_fold_list = sorted({str(row["fold_id"]) for row in semantic_row_payloads})
    selected_split_list = sorted({str(row["split_name"]) for row in semantic_row_payloads})
    registry_provenance = get_classification_registry_provenance(
        classification_registry_path=classification_registry_path,
    )
    promotion_state = build_rule_strategy_promotion_state(
        parent_adjusted_verification_status=(
            None
            if parent_manifest.get("adjusted_verification_status") is None
            else str(parent_manifest.get("adjusted_verification_status"))
        ),
        parent_adjusted_verification_reason=(
            None
            if parent_manifest.get("adjusted_verification_reason") is None
            else str(parent_manifest.get("adjusted_verification_reason"))
        ),
        classification_truth_status=(
            None
            if registry_provenance.get("classification_truth_status") is None
            else str(registry_provenance.get("classification_truth_status"))
        ),
        classification_registry_version=(
            None
            if registry_provenance.get("classification_registry_version") is None
            else str(registry_provenance.get("classification_registry_version"))
        ),
        classification_registry_mode=(
            None
            if registry_provenance.get("classification_registry_mode") is None
            else str(registry_provenance.get("classification_registry_mode"))
        ),
        classification_registry_hash=(
            None
            if registry_provenance.get("classification_registry_hash") is None
            else str(registry_provenance.get("classification_registry_hash"))
        ),
        fold_manifest=fold_manifest,
    )
    if evaluation_mode == "promotion_walk_forward" and promotion_state["promotion_readiness_status"] != "ready":
        raise ValueError(f"promotion_walk_forward blocked: {', '.join(promotion_state['promotion_blockers'])}")
    promotion_fields = _rule_strategy_promotion_extra_fields(
        parent_manifest=parent_manifest,
        fold_manifest=fold_manifest,
        registry_provenance=registry_provenance,
        promotion_state=promotion_state,
        strategy_variant=resolved_strategy_variant,
    )
    schema_compat = ensure_prediction_schema_compat(db_path)
    prediction_artifact = write_prediction_artifact(
        db_path=db_path,
        prediction_run_id=prediction_run_id,
        model_artifact_id=None,
        training_run_id=None,
        dataset_build_id=None,
        market_data_parent_id=market_data_parent_id,
        prediction_spec_id=prediction_spec.prediction_spec_id,
        prediction_spec_version=prediction_spec.version,
        prediction_source_family=prediction_spec.payload["prediction_source_family"],
        score_semantics=prediction_spec.payload["score_semantics"],
        rule_baseline_recipe=prediction_spec.payload["rule_baseline_recipe"],
        benchmark_symbol=prediction_spec.payload["benchmark_symbol"],
        basket_target_count=prediction_spec.payload["basket_target_count"],
        price_basis_truth=parent_price_basis_truth,
        temporal_evaluation_mode=prediction_spec.payload["temporal_evaluation_mode"],
        model_role="rule_baseline",
        input_membership_selector=selector,
        feature_column_list=[],
        output_column_list=list(prediction_spec.output_column_list),
        class_ordering=None,
        missing_input_policy=prediction_spec.payload["missing_input_policy"],
        deployability_policy=prediction_spec.payload["deployability_policy"],
        determinism_mode=prediction_spec.payload["determinism_mode"],
        excluded_membership_count_total=excluded_membership_count_total,
        excluded_membership_count_by_reason=excluded_membership_count_by_reason,
        semantic_row_payloads=semantic_row_payloads,
        extra_manifest_fields={
            "decision_clock": prediction_spec.payload["decision_clock"],
            "rule_strategy_variant": resolved_strategy_variant,
            "momentum_formula_family": prediction_spec.payload.get("momentum_formula_family"),
            "gate_formula_family": prediction_spec.payload.get("gate_formula_family"),
            "regime_gate_semantics": prediction_spec.payload.get("regime_gate_semantics"),
            "gate_benchmark_symbol": prediction_spec.payload.get("gate_benchmark_symbol"),
            "gate_rule": prediction_spec.payload.get("gate_rule"),
            "turnover_policy_family": prediction_spec.payload.get("turnover_policy_family"),
            "entry_rank_threshold": prediction_spec.payload.get("entry_rank_threshold"),
            "exit_rank_threshold": prediction_spec.payload.get("exit_rank_threshold"),
            **promotion_fields,
        },
    )
    run_completed_at = _utc_now()
    run_manifest = {
        "artifact_type": "prediction_run",
        "prediction_run_id": prediction_run_id,
        "model_artifact_id": None,
        "dataset_build_id": None,
        "market_data_parent_id": market_data_parent_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_spec_version": prediction_spec.version,
        "prediction_source_family": prediction_spec.payload["prediction_source_family"],
        "rule_strategy_variant": resolved_strategy_variant,
        "score_semantics": prediction_spec.payload["score_semantics"],
        "rule_baseline_recipe": prediction_spec.payload["rule_baseline_recipe"],
        "regime_gate_semantics": prediction_spec.payload.get("regime_gate_semantics"),
        "gate_benchmark_symbol": prediction_spec.payload.get("gate_benchmark_symbol"),
        "gate_rule": prediction_spec.payload.get("gate_rule"),
        "turnover_policy_family": prediction_spec.payload.get("turnover_policy_family"),
        "entry_rank_threshold": prediction_spec.payload.get("entry_rank_threshold"),
        "exit_rank_threshold": prediction_spec.payload.get("exit_rank_threshold"),
        "benchmark_symbol": prediction_spec.payload["benchmark_symbol"],
        "basket_target_count": prediction_spec.payload["basket_target_count"],
        "price_basis_truth": parent_price_basis_truth,
        "temporal_evaluation_mode": prediction_spec.payload["temporal_evaluation_mode"],
        "decision_clock": prediction_spec.payload["decision_clock"],
        "momentum_formula_family": prediction_spec.payload.get("momentum_formula_family"),
        "gate_formula_family": prediction_spec.payload.get("gate_formula_family"),
        "cost_application_truth": None,
        "selected_fold_list": selected_fold_list,
        "selected_split_list": selected_split_list,
        "feature_column_list": [],
        "output_column_list": list(prediction_spec.output_column_list),
        "row_count_by_fold_and_split": prediction_artifact["manifest"]["row_count_by_fold_and_split"],
        "excluded_membership_count_total": excluded_membership_count_total,
        "excluded_membership_count_by_reason": excluded_membership_count_by_reason,
        "prediction_artifact_ids": [prediction_artifact["prediction_artifact_id"]],
        **promotion_fields,
        "content_hash": build_prediction_run_content_hash(
            model_artifact_id=None,
            dataset_build_id=None,
            market_data_parent_id=market_data_parent_id,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            prediction_source_family=prediction_spec.payload["prediction_source_family"],
            score_semantics=prediction_spec.payload["score_semantics"],
            rule_baseline_recipe=prediction_spec.payload["rule_baseline_recipe"],
            benchmark_symbol=prediction_spec.payload["benchmark_symbol"],
            basket_target_count=prediction_spec.payload["basket_target_count"],
            price_basis_truth=parent_price_basis_truth,
            temporal_evaluation_mode=prediction_spec.payload["temporal_evaluation_mode"],
            selected_fold_list=selected_fold_list,
            selected_split_list=selected_split_list,
            feature_column_list=[],
            output_column_list=list(prediction_spec.output_column_list),
            row_count_by_fold_and_split=prediction_artifact["manifest"]["row_count_by_fold_and_split"],
            excluded_membership_count_total=excluded_membership_count_total,
            excluded_membership_count_by_reason=excluded_membership_count_by_reason,
            prediction_artifact_content_hashes=[prediction_artifact["content_hash"]],
            extra_manifest_fields={
                "decision_clock": prediction_spec.payload["decision_clock"],
                "rule_strategy_variant": resolved_strategy_variant,
                "momentum_formula_family": prediction_spec.payload.get("momentum_formula_family"),
                "gate_formula_family": prediction_spec.payload.get("gate_formula_family"),
                "regime_gate_semantics": prediction_spec.payload.get("regime_gate_semantics"),
                "gate_benchmark_symbol": prediction_spec.payload.get("gate_benchmark_symbol"),
                "gate_rule": prediction_spec.payload.get("gate_rule"),
                "turnover_policy_family": prediction_spec.payload.get("turnover_policy_family"),
                "entry_rank_threshold": prediction_spec.payload.get("entry_rank_threshold"),
                "exit_rank_threshold": prediction_spec.payload.get("exit_rank_threshold"),
                **promotion_fields,
            },
        ),
        "code_version": None,
        "environment_reference": None,
        "run_started_at": run_started_at,
        "run_completed_at": run_completed_at,
    }
    prediction_run = write_prediction_run_artifact(db_path=db_path, manifest=run_manifest)

    with get_connection(db_path) as conn:
        _persist_prediction_run(conn, prediction_run["manifest"])
        _persist_prediction_artifact(conn, prediction_artifact["manifest"])
        _persist_prediction_rows(conn, prediction_artifact["stored_rows"])
        register_prediction_spec(
            conn,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            version=prediction_spec.version,
            content_hash=prediction_spec.content_hash,
            registered_at=run_started_at,
        )
        register_prediction_run(
            conn,
            manifest=prediction_run["manifest"],
            materialized_at=run_completed_at,
            manifest_path=prediction_run["manifest_path"],
        )
        register_prediction_artifact(
            conn,
            manifest=prediction_artifact["manifest"],
            materialized_at=prediction_artifact["manifest"]["created_at"],
            manifest_path=prediction_artifact["manifest_path"],
            rows_path=prediction_artifact["rows_path"],
        )
        conn.commit()

    return {
        "prediction_run_id": prediction_run_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_artifact_id": prediction_artifact["prediction_artifact_id"],
        "content_hash": prediction_artifact["content_hash"],
        "row_count_total": prediction_artifact["manifest"]["row_count_total"],
        "schema_compat": schema_compat.to_dict(),
    }


def run_ml_strategy_prediction(
    *,
    db_path: str,
    model_artifact_id: str,
    dataset_build_id: str,
    market_data_parent_id: str,
    prediction_spec_id: str | None = None,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> dict[str, Any]:
    prediction_spec = (
        get_default_ml_strategy_prediction_spec()
        if prediction_spec_id is None
        else get_prediction_spec(prediction_spec_id)
    )
    if prediction_spec.payload.get("ml_strategy_variant") is None:
        raise ValueError("ml strategy prediction requires an ml_strategy prediction spec")
    dataset_build_summary = get_dataset_build_summary(db_path, dataset_build_id)
    if dataset_build_summary.market_data_parent_id != market_data_parent_id:
        raise ValueError("ml strategy prediction parent does not match dataset_build market_data_parent_id")
    ml_profile = get_ml_strategy_profile(str(prediction_spec.payload["ml_strategy_variant"]))
    ordinary_prediction = run_prediction(
        db_path=db_path,
        model_artifact_id=model_artifact_id,
        dataset_build_id=dataset_build_id,
        prediction_spec_id=get_default_ml_strategy_model_prediction_spec(
            ml_strategy_variant=ml_profile.ml_strategy_variant
        ).prediction_spec_id,
    )
    projection = run_ml_strategy_projection(
        db_path=db_path,
        source_prediction_artifact_id=ordinary_prediction["prediction_artifact_id"],
        market_data_parent_id=market_data_parent_id,
        prediction_spec_id=prediction_spec.prediction_spec_id,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    return {
        **projection,
        "model_prediction_artifact_id": ordinary_prediction["prediction_artifact_id"],
        "source_prediction_run_id": ordinary_prediction["prediction_run_id"],
    }


def run_ml_strategy_projection(
    *,
    db_path: str,
    source_prediction_artifact_id: str,
    market_data_parent_id: str,
    prediction_spec_id: str | None = None,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> dict[str, Any]:
    prediction_spec = (
        get_default_ml_strategy_prediction_spec()
        if prediction_spec_id is None
        else get_prediction_spec(prediction_spec_id)
    )
    if prediction_spec.payload.get("prediction_stage_family") != PREDICTION_STAGE_FAMILY_PROJECTION:
        raise ValueError("ml strategy projection requires a projection-stage prediction spec")
    source_summary = get_prediction_artifact_summary(db_path, source_prediction_artifact_id)
    source_manifest = get_prediction_artifact_manifest(db_path, source_prediction_artifact_id)
    if source_summary.prediction_artifact_role != PREDICTION_ARTIFACT_ROLE_ORDINARY:
        raise ValueError("ml strategy projection requires an ordinary_model_output source artifact")
    ml_strategy_variant = str(prediction_spec.payload["ml_strategy_variant"])
    ml_profile = get_ml_strategy_profile(ml_strategy_variant)
    if source_summary.output_column_list != (ml_profile.prediction_column,):
        raise ValueError("source prediction artifact output column does not match ml strategy target column")
    if source_summary.dataset_build_id is None:
        raise ValueError("ml strategy projection requires dataset_build-backed source predictions")
    source_rows = list_prediction_artifact_rows(db_path, source_prediction_artifact_id)
    month_end_decision_ts_values = _resolve_month_end_decision_ts_values(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
    )
    semantic_row_payloads = [
        {
            "model_artifact_id": row.model_artifact_id,
            "training_run_id": row.training_run_id,
            "dataset_build_id": row.dataset_build_id,
            "observation_id": row.observation_id,
            "fold_id": row.fold_id,
            "split_name": row.split_name,
            "ticker": row.ticker,
            "timeframe": row.timeframe,
            "as_of_ts": row.as_of_ts,
            "decision_ts": row.decision_ts,
            "prediction_available_ts": row.prediction_available_ts,
            "pred__forward_return_5": row.pred__forward_return_5,
            "pred__forward_return_20": row.pred__forward_return_20,
            "pred__action_hold_monthly_return": row.pred__action_hold_monthly_return,
            "rank__momentum_score": None,
            "regime__benchmark_trend_gate": None,
        }
        for row in source_rows
        if row.decision_ts in month_end_decision_ts_values
    ]
    semantic_row_payloads.sort(key=lambda row: (str(row["decision_ts"]), str(row["ticker"]), str(row["observation_id"])))
    dataset_build_summary = get_dataset_build_summary(db_path, source_summary.dataset_build_id)
    decision_coverage_rows = _build_ml_strategy_decision_coverage_rows(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        dataset_build_summary=dataset_build_summary,
        semantic_row_payloads=semantic_row_payloads,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    ml_parent_manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    ml_parent_rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    ml_provenance = resolve_ml_prediction_provenance(prediction_spec.payload)
    benchmark_preflight = build_ml_strategy_benchmark_preflight(
        parent_rows=ml_parent_rows,
        decision_ts_values=build_ml_strategy_decision_ts_values({"decision_coverage_rows": decision_coverage_rows}),
        benchmark_symbol=ml_profile.benchmark_symbol,
        expected_decision_clock=ml_profile.decision_clock,
        expected_action_timing_policy=ml_profile.action_timing_policy,
        expected_valuation_convention=ml_profile.valuation_convention,
        observed_decision_clock=str(prediction_spec.payload.get("decision_clock")),
        observed_action_timing_policy=str(prediction_spec.payload.get("action_timing_policy")),
        observed_valuation_convention=str(prediction_spec.payload.get("valuation_convention")),
        target_horizon_family=str(prediction_spec.payload.get("target_horizon_family")) if prediction_spec.payload.get("target_horizon_family") is not None else None,
        parent_adjusted_open_provenance_status=(
            None if ml_parent_manifest.get("adjusted_open_provenance_status") is None else str(ml_parent_manifest.get("adjusted_open_provenance_status"))
        ),
    )
    promotion_state = build_ml_strategy_promotion_state(
        profile=ml_profile,
        parent_adjusted_verification_status=(
            None if ml_parent_manifest.get("adjusted_verification_status") is None else str(ml_parent_manifest.get("adjusted_verification_status"))
        ),
        parent_adjusted_verification_reason=(
            None if ml_parent_manifest.get("adjusted_verification_reason") is None else str(ml_parent_manifest.get("adjusted_verification_reason"))
        ),
        parent_adjusted_open_provenance_status=(
            None if ml_parent_manifest.get("adjusted_open_provenance_status") is None else str(ml_parent_manifest.get("adjusted_open_provenance_status"))
        ),
        parent_adjusted_open_provenance_reason=(
            None if ml_parent_manifest.get("adjusted_open_provenance_reason") is None else str(ml_parent_manifest.get("adjusted_open_provenance_reason"))
        ),
        classification_truth_status=str(
            get_classification_registry_provenance(
                classification_registry_path=classification_registry_path,
            )["classification_truth_status"]
        ),
        provenance_resolution=str(ml_provenance["provenance_resolution"]),
        semantic_payload_matches=payload_matches_profile_for_variant(prediction_spec.payload, ml_profile),
        benchmark_preflight=benchmark_preflight,
    )
    extra_manifest_fields = _merge_manifest_extra_fields(
        _prediction_research_extra_fields(prediction_spec.payload),
        _build_ml_strategy_promotion_extra_fields(
            payload=prediction_spec.payload,
            market_data_parent_id=market_data_parent_id,
            decision_coverage_rows=decision_coverage_rows,
            classification_registry_path=classification_registry_path,
            benchmark_preflight=benchmark_preflight,
            promotion_state=promotion_state,
            provenance_resolution=str(ml_provenance["provenance_resolution"]),
        ),
        {
            "prediction_stage_family": PREDICTION_STAGE_FAMILY_PROJECTION,
            "prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_PROJECTION,
            "source_prediction_artifact_id": source_prediction_artifact_id,
        },
    )
    prediction_run_id = build_prediction_run_id()
    run_started_at = _utc_now()
    schema_compat = ensure_prediction_schema_compat(db_path)
    prediction_artifact = write_prediction_artifact(
        db_path=db_path,
        prediction_run_id=prediction_run_id,
        model_artifact_id=source_summary.model_artifact_id,
        training_run_id=source_summary.training_run_id,
        dataset_build_id=source_summary.dataset_build_id,
        market_data_parent_id=market_data_parent_id,
        prediction_spec_id=prediction_spec.prediction_spec_id,
        prediction_spec_version=prediction_spec.version,
        prediction_source_family=prediction_spec.payload["prediction_source_family"],
        score_semantics=prediction_spec.payload["score_semantics"],
        rule_baseline_recipe=None,
        benchmark_symbol=prediction_spec.payload["benchmark_symbol"],
        basket_target_count=prediction_spec.payload["basket_target_count"],
        price_basis_truth=None,
        temporal_evaluation_mode=prediction_spec.payload["temporal_evaluation_mode"],
        model_role=source_summary.model_role,
        input_membership_selector=prediction_spec.payload["input_row_selector"],
        feature_column_list=list(source_summary.feature_column_list),
        output_column_list=list(prediction_spec.output_column_list),
        class_ordering=None,
        missing_input_policy=prediction_spec.payload["missing_input_policy"],
        deployability_policy=prediction_spec.payload["deployability_policy"],
        determinism_mode=prediction_spec.payload["determinism_mode"],
        excluded_membership_count_total=0,
        excluded_membership_count_by_reason={},
        semantic_row_payloads=semantic_row_payloads,
        extra_manifest_fields=extra_manifest_fields,
    )
    run_completed_at = _utc_now()
    run_manifest = {
        "artifact_type": "prediction_run",
        "prediction_run_id": prediction_run_id,
        "model_artifact_id": source_summary.model_artifact_id,
        "dataset_build_id": source_summary.dataset_build_id,
        "market_data_parent_id": market_data_parent_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_spec_version": prediction_spec.version,
        "prediction_source_family": prediction_spec.payload["prediction_source_family"],
        "score_semantics": prediction_spec.payload["score_semantics"],
        "rule_baseline_recipe": None,
        "benchmark_symbol": prediction_spec.payload["benchmark_symbol"],
        "basket_target_count": prediction_spec.payload["basket_target_count"],
        "price_basis_truth": None,
        "temporal_evaluation_mode": prediction_spec.payload["temporal_evaluation_mode"],
        "ml_strategy_variant": prediction_spec.payload.get("ml_strategy_variant"),
        "ml_score_usage_semantics": prediction_spec.payload.get("ml_score_usage_semantics"),
        "missing_prediction_policy": prediction_spec.payload.get("missing_prediction_policy"),
        "strategy_validity_truth": prediction_spec.payload.get("strategy_validity_truth"),
        "prediction_stage_family": PREDICTION_STAGE_FAMILY_PROJECTION,
        "prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_PROJECTION,
        "source_prediction_artifact_id": source_prediction_artifact_id,
        "label_formula_family": prediction_spec.payload.get("label_formula_family"),
        "target_horizon_bars": prediction_spec.payload.get("target_horizon_bars"),
        "target_alignment_truth": prediction_spec.payload.get("target_alignment_truth"),
        "evaluation_family": prediction_spec.payload.get("evaluation_family"),
        "valuation_convention": prediction_spec.payload.get("valuation_convention"),
        "cost_application_truth": prediction_spec.payload.get("cost_application_truth"),
        "selected_fold_list": ["fold_000"],
        "selected_split_list": ["test"],
        "feature_column_list": list(source_summary.feature_column_list),
        "output_column_list": list(prediction_spec.output_column_list),
        "row_count_by_fold_and_split": prediction_artifact["manifest"]["row_count_by_fold_and_split"],
        "excluded_membership_count_total": 0,
        "excluded_membership_count_by_reason": {},
        "prediction_artifact_ids": [prediction_artifact["prediction_artifact_id"]],
        "content_hash": build_prediction_run_content_hash(
            model_artifact_id=source_summary.model_artifact_id,
            dataset_build_id=source_summary.dataset_build_id,
            market_data_parent_id=market_data_parent_id,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            prediction_source_family=prediction_spec.payload["prediction_source_family"],
            score_semantics=prediction_spec.payload["score_semantics"],
            rule_baseline_recipe=None,
            benchmark_symbol=prediction_spec.payload["benchmark_symbol"],
            basket_target_count=prediction_spec.payload["basket_target_count"],
            price_basis_truth=None,
            temporal_evaluation_mode=prediction_spec.payload["temporal_evaluation_mode"],
            selected_fold_list=["fold_000"],
            selected_split_list=["test"],
            feature_column_list=list(source_summary.feature_column_list),
            output_column_list=list(prediction_spec.output_column_list),
            row_count_by_fold_and_split=prediction_artifact["manifest"]["row_count_by_fold_and_split"],
            excluded_membership_count_total=0,
            excluded_membership_count_by_reason={},
            prediction_artifact_content_hashes=[prediction_artifact["content_hash"]],
            extra_manifest_fields={
                "prediction_stage_family": PREDICTION_STAGE_FAMILY_PROJECTION,
                "prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_PROJECTION,
                "source_prediction_artifact_id": source_prediction_artifact_id,
            },
        ),
        "code_version": None,
        "environment_reference": None,
        "run_started_at": run_started_at,
        "run_completed_at": run_completed_at,
    }
    prediction_run = write_prediction_run_artifact(db_path=db_path, manifest=run_manifest)
    with get_connection(db_path) as conn:
        _persist_prediction_run(conn, prediction_run["manifest"])
        _persist_prediction_artifact(conn, prediction_artifact["manifest"])
        _persist_prediction_rows(conn, prediction_artifact["stored_rows"])
        register_prediction_spec(
            conn,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            version=prediction_spec.version,
            content_hash=prediction_spec.content_hash,
            registered_at=run_started_at,
        )
        register_prediction_run(
            conn,
            manifest=prediction_run["manifest"],
            materialized_at=run_completed_at,
            manifest_path=prediction_run["manifest_path"],
        )
        register_prediction_artifact(
            conn,
            manifest=prediction_artifact["manifest"],
            materialized_at=prediction_artifact["manifest"]["created_at"],
            manifest_path=prediction_artifact["manifest_path"],
            rows_path=prediction_artifact["rows_path"],
        )
        conn.commit()
    return {
        "prediction_run_id": prediction_run_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_artifact_id": prediction_artifact["prediction_artifact_id"],
        "content_hash": prediction_artifact["content_hash"],
        "row_count_total": prediction_artifact["manifest"]["row_count_total"],
        "schema_compat": schema_compat.to_dict(),
    }


def run_ml_strategy_walk_forward_projection(
    *,
    db_path: str,
    source_prediction_artifact_ids: list[str],
    market_data_parent_id: str,
    fold_manifest: dict[str, object],
    prediction_spec_id: str | None = None,
    prediction_spec: PredictionSpec | None = None,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
) -> dict[str, Any]:
    if not source_prediction_artifact_ids:
        raise ValueError("walk-forward projection requires at least one source prediction artifact")
    if prediction_spec is not None and prediction_spec_id is not None:
        raise ValueError("prediction_spec and prediction_spec_id are mutually exclusive")
    prediction_spec = (
        prediction_spec
        if prediction_spec is not None
        else (
            get_default_ml_strategy_prediction_spec(
                ml_strategy_variant=ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
                evaluation_mode=ML_EVALUATION_FAMILY_WALK_FORWARD,
            )
            if prediction_spec_id is None
            else get_prediction_spec(prediction_spec_id)
        )
    )
    if prediction_spec.payload.get("prediction_stage_family") != PREDICTION_STAGE_FAMILY_PROJECTION:
        raise ValueError("walk-forward projection requires a projection-stage prediction spec")
    ml_strategy_variant = str(prediction_spec.payload["ml_strategy_variant"])
    ml_profile = get_ml_strategy_profile(ml_strategy_variant)
    source_summaries = [
        get_prediction_artifact_summary(db_path, source_prediction_artifact_id)
        for source_prediction_artifact_id in source_prediction_artifact_ids
    ]
    dataset_build_ids = {summary.dataset_build_id for summary in source_summaries}
    if len(dataset_build_ids) != 1 or None in dataset_build_ids:
        raise ValueError("walk-forward projection source artifacts must share one dataset_build_id")
    dataset_build_id = str(next(iter(dataset_build_ids)))
    if any(summary.prediction_artifact_role != PREDICTION_ARTIFACT_ROLE_ORDINARY for summary in source_summaries):
        raise ValueError("walk-forward projection requires ordinary_model_output source artifacts")
    if any(summary.output_column_list != (ml_profile.prediction_column,) for summary in source_summaries):
        raise ValueError("walk-forward projection source artifact output column does not match ml strategy target column")
    dataset_build_summary = get_dataset_build_summary(db_path, dataset_build_id)
    month_end_decision_ts_values = _resolve_month_end_decision_ts_values(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
    )
    fold_rows = list(fold_manifest["folds"])
    owner_rows, candidate_rows, duplicate_count = _build_walk_forward_owner_rows(
        db_path=db_path,
        source_prediction_artifact_ids=source_prediction_artifact_ids,
        fold_manifest=fold_rows,
        month_end_decision_ts_values=month_end_decision_ts_values,
    )
    decision_coverage_rows = _build_ml_strategy_decision_coverage_rows(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        dataset_build_summary=dataset_build_summary,
        semantic_row_payloads=owner_rows,
        candidate_row_payloads=candidate_rows,
        fold_manifest_rows=fold_rows,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    for row in decision_coverage_rows:
        row["duplicate_candidate_pair_count_resolved_by_owner_rule"] = duplicate_count.get(str(row["decision_ts"]), 0)
    closure_issues = validate_ml_walk_forward_projection_closure(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        source_prediction_artifact_ids=source_prediction_artifact_ids,
        fold_manifest=fold_rows,
        owner_rows=owner_rows,
    )
    if closure_issues:
        raise ValueError(f"walk-forward projection closure failed: {', '.join(closure_issues)}")
    fold_manifest_hash = build_ml_walk_forward_fold_manifest_content_hash(fold_manifest)
    ml_parent_manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    ml_parent_rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    ml_provenance = resolve_ml_prediction_provenance(prediction_spec.payload)
    benchmark_preflight = build_ml_strategy_benchmark_preflight(
        parent_rows=ml_parent_rows,
        decision_ts_values=build_ml_strategy_decision_ts_values({"decision_coverage_rows": decision_coverage_rows}),
        benchmark_symbol=ml_profile.benchmark_symbol,
        expected_decision_clock=ml_profile.decision_clock,
        expected_action_timing_policy=ml_profile.action_timing_policy,
        expected_valuation_convention=ml_profile.valuation_convention,
        observed_decision_clock=str(prediction_spec.payload.get("decision_clock")),
        observed_action_timing_policy=str(prediction_spec.payload.get("action_timing_policy")),
        observed_valuation_convention=str(prediction_spec.payload.get("valuation_convention")),
        target_horizon_family=str(prediction_spec.payload.get("target_horizon_family")) if prediction_spec.payload.get("target_horizon_family") is not None else None,
        parent_adjusted_open_provenance_status=(
            None if ml_parent_manifest.get("adjusted_open_provenance_status") is None else str(ml_parent_manifest.get("adjusted_open_provenance_status"))
        ),
    )
    promotion_state = build_ml_strategy_promotion_state(
        profile=ml_profile,
        parent_adjusted_verification_status=(
            None if ml_parent_manifest.get("adjusted_verification_status") is None else str(ml_parent_manifest.get("adjusted_verification_status"))
        ),
        parent_adjusted_verification_reason=(
            None if ml_parent_manifest.get("adjusted_verification_reason") is None else str(ml_parent_manifest.get("adjusted_verification_reason"))
        ),
        parent_adjusted_open_provenance_status=(
            None if ml_parent_manifest.get("adjusted_open_provenance_status") is None else str(ml_parent_manifest.get("adjusted_open_provenance_status"))
        ),
        parent_adjusted_open_provenance_reason=(
            None if ml_parent_manifest.get("adjusted_open_provenance_reason") is None else str(ml_parent_manifest.get("adjusted_open_provenance_reason"))
        ),
        classification_truth_status=str(
            get_classification_registry_provenance(
                classification_registry_path=classification_registry_path,
            )["classification_truth_status"]
        ),
        provenance_resolution=str(ml_provenance["provenance_resolution"]),
        semantic_payload_matches=payload_matches_profile_for_variant(prediction_spec.payload, ml_profile),
        benchmark_preflight=benchmark_preflight,
    )
    extra_manifest_fields = _merge_manifest_extra_fields(
        _prediction_research_extra_fields(prediction_spec.payload),
        _build_ml_strategy_promotion_extra_fields(
            payload=prediction_spec.payload,
            market_data_parent_id=market_data_parent_id,
            decision_coverage_rows=decision_coverage_rows,
            classification_registry_path=classification_registry_path,
            benchmark_preflight=benchmark_preflight,
            promotion_state=promotion_state,
            provenance_resolution=str(ml_provenance["provenance_resolution"]),
        ),
        {
            "prediction_stage_family": PREDICTION_STAGE_FAMILY_PROJECTION,
            "prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_PROJECTION,
            "source_prediction_artifact_ids": list(source_prediction_artifact_ids),
            "walk_forward_fold_manifest": fold_rows,
            "walk_forward_fold_manifest_content_hash": fold_manifest_hash,
            "walk_forward_fold_policy_hash": fold_manifest.get("walk_forward_fold_policy_hash"),
            "candidate_fold_count": int(fold_manifest.get("candidate_fold_count", len(fold_rows))),
            "realized_fold_count": int(
                fold_manifest.get(
                    "realized_fold_count",
                    sum(1 for fold in fold_rows if str(fold.get("fold_status")) == "realized"),
                )
            ),
        },
    )
    prediction_run_id = build_prediction_run_id()
    run_started_at = _utc_now()
    schema_compat = ensure_prediction_schema_compat(db_path)
    prediction_artifact = write_prediction_artifact(
        db_path=db_path,
        prediction_run_id=prediction_run_id,
        model_artifact_id=None,
        training_run_id=None,
        dataset_build_id=dataset_build_id,
        market_data_parent_id=market_data_parent_id,
        prediction_spec_id=prediction_spec.prediction_spec_id,
        prediction_spec_version=prediction_spec.version,
        prediction_source_family=prediction_spec.payload["prediction_source_family"],
        score_semantics=prediction_spec.payload["score_semantics"],
        rule_baseline_recipe=None,
        benchmark_symbol=prediction_spec.payload["benchmark_symbol"],
        basket_target_count=prediction_spec.payload["basket_target_count"],
        price_basis_truth=None,
        temporal_evaluation_mode=prediction_spec.payload["temporal_evaluation_mode"],
        model_role="walk_forward_projection",
        input_membership_selector={
            "fold_ids": [str(fold["fold_id"]) for fold in fold_rows],
            "split_names": ["test"],
            "fold_selection_mode": "owner_projection_only",
        },
        feature_column_list=[],
        output_column_list=list(prediction_spec.output_column_list),
        class_ordering=None,
        missing_input_policy=prediction_spec.payload["missing_input_policy"],
        deployability_policy=prediction_spec.payload["deployability_policy"],
        determinism_mode=prediction_spec.payload["determinism_mode"],
        excluded_membership_count_total=0,
        excluded_membership_count_by_reason={},
        semantic_row_payloads=owner_rows,
        extra_manifest_fields=extra_manifest_fields,
    )
    run_completed_at = _utc_now()
    run_manifest = {
        "artifact_type": "prediction_run",
        "prediction_run_id": prediction_run_id,
        "model_artifact_id": None,
        "dataset_build_id": dataset_build_id,
        "market_data_parent_id": market_data_parent_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_spec_version": prediction_spec.version,
        "prediction_source_family": prediction_spec.payload["prediction_source_family"],
        "score_semantics": prediction_spec.payload["score_semantics"],
        "rule_baseline_recipe": None,
        "benchmark_symbol": prediction_spec.payload["benchmark_symbol"],
        "basket_target_count": prediction_spec.payload["basket_target_count"],
        "price_basis_truth": None,
        "temporal_evaluation_mode": prediction_spec.payload["temporal_evaluation_mode"],
        "ml_strategy_variant": prediction_spec.payload.get("ml_strategy_variant"),
        "ml_score_usage_semantics": prediction_spec.payload.get("ml_score_usage_semantics"),
        "missing_prediction_policy": prediction_spec.payload.get("missing_prediction_policy"),
        "strategy_validity_truth": prediction_spec.payload.get("strategy_validity_truth"),
        "prediction_stage_family": PREDICTION_STAGE_FAMILY_PROJECTION,
        "prediction_artifact_role": PREDICTION_ARTIFACT_ROLE_PROJECTION,
        "source_prediction_artifact_ids": list(source_prediction_artifact_ids),
        "label_formula_family": prediction_spec.payload.get("label_formula_family"),
        "target_horizon_bars": prediction_spec.payload.get("target_horizon_bars"),
        "target_alignment_truth": prediction_spec.payload.get("target_alignment_truth"),
        "evaluation_family": prediction_spec.payload.get("evaluation_family"),
        "valuation_convention": prediction_spec.payload.get("valuation_convention"),
        "cost_application_truth": prediction_spec.payload.get("cost_application_truth"),
        "selected_fold_list": [str(fold["fold_id"]) for fold in fold_rows],
        "selected_split_list": ["test"],
        "feature_column_list": [],
        "output_column_list": list(prediction_spec.output_column_list),
        "row_count_by_fold_and_split": prediction_artifact["manifest"]["row_count_by_fold_and_split"],
        "excluded_membership_count_total": 0,
        "excluded_membership_count_by_reason": {},
        "prediction_artifact_ids": [prediction_artifact["prediction_artifact_id"]],
        "content_hash": build_prediction_run_content_hash(
            model_artifact_id=None,
            dataset_build_id=dataset_build_id,
            market_data_parent_id=market_data_parent_id,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            prediction_source_family=prediction_spec.payload["prediction_source_family"],
            score_semantics=prediction_spec.payload["score_semantics"],
            rule_baseline_recipe=None,
            benchmark_symbol=prediction_spec.payload["benchmark_symbol"],
            basket_target_count=prediction_spec.payload["basket_target_count"],
            price_basis_truth=None,
            temporal_evaluation_mode=prediction_spec.payload["temporal_evaluation_mode"],
            selected_fold_list=[str(fold["fold_id"]) for fold in fold_rows],
            selected_split_list=["test"],
            feature_column_list=[],
            output_column_list=list(prediction_spec.output_column_list),
            row_count_by_fold_and_split=prediction_artifact["manifest"]["row_count_by_fold_and_split"],
            excluded_membership_count_total=0,
            excluded_membership_count_by_reason={},
            prediction_artifact_content_hashes=[prediction_artifact["content_hash"]],
            extra_manifest_fields=extra_manifest_fields,
        ),
        "code_version": None,
        "environment_reference": None,
        "run_started_at": run_started_at,
        "run_completed_at": run_completed_at,
    }
    prediction_run = write_prediction_run_artifact(db_path=db_path, manifest=run_manifest)
    with get_connection(db_path) as conn:
        _persist_prediction_run(conn, prediction_run["manifest"])
        _persist_prediction_artifact(conn, prediction_artifact["manifest"])
        _persist_prediction_rows(conn, prediction_artifact["stored_rows"])
        register_prediction_spec(
            conn,
            prediction_spec_id=prediction_spec.prediction_spec_id,
            version=prediction_spec.version,
            content_hash=prediction_spec.content_hash,
            registered_at=run_started_at,
        )
        register_prediction_run(
            conn,
            manifest=prediction_run["manifest"],
            materialized_at=run_completed_at,
            manifest_path=prediction_run["manifest_path"],
        )
        register_prediction_artifact(
            conn,
            manifest=prediction_artifact["manifest"],
            materialized_at=prediction_artifact["manifest"]["created_at"],
            manifest_path=prediction_artifact["manifest_path"],
            rows_path=prediction_artifact["rows_path"],
        )
        conn.commit()
    return {
        "prediction_run_id": prediction_run_id,
        "prediction_spec_id": prediction_spec.prediction_spec_id,
        "prediction_artifact_id": prediction_artifact["prediction_artifact_id"],
        "content_hash": prediction_artifact["content_hash"],
        "row_count_total": prediction_artifact["manifest"]["row_count_total"],
        "schema_compat": schema_compat.to_dict(),
    }


def run_rule_baseline_prediction(
    *,
    db_path: str,
    market_data_parent_id: str,
    evaluation_mode: str = "provisional_full_history",
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
    prediction_spec_id: str | None = None,
) -> dict[str, Any]:
    return run_rule_strategy_prediction(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        strategy_variant=RULE_STRATEGY_BASELINE_VARIANT,
        evaluation_mode=evaluation_mode,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
        prediction_spec_id=prediction_spec_id,
    )


def _load_selected_memberships(
    *,
    db_path: str,
    dataset_build_id: str,
    selected_fold_list: list[str],
    selected_split_list: list[str],
) -> list[DatasetFoldMembership]:
    memberships: list[DatasetFoldMembership] = []
    for fold_id in selected_fold_list:
        for split_name in selected_split_list:
            memberships.extend(
                get_dataset_fold_memberships(
                    db_path,
                    dataset_build_id,
                    fold_id=fold_id,
                    split_name=split_name,
                )
            )
    memberships.sort(key=lambda membership: (membership.fold_id, membership.split_name, membership.as_of_ts, membership.ticker, membership.observation_id))
    return memberships


def _resolve_month_end_decision_ts_values(
    *,
    db_path: str,
    market_data_parent_id: str,
) -> set[str]:
    parent_rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    trading_dates = sorted({iso_ts_to_date(str(row["ts"])) for row in parent_rows})
    month_end_dates = list_month_end_dates(trading_dates)
    decision_ts_by_date: dict[date, str] = {}
    for row in parent_rows:
        trade_date = iso_ts_to_date(str(row["ts"]))
        if trade_date in month_end_dates:
            decision_ts_by_date.setdefault(trade_date, str(row["ts"]))
    return {decision_ts_by_date[trade_date] for trade_date in month_end_dates if trade_date in decision_ts_by_date}


def _select_ml_strategy_memberships(
    *,
    memberships: list[DatasetFoldMembership],
    month_end_decision_ts_values: set[str],
) -> tuple[list[DatasetFoldMembership], dict[str, int]]:
    selected: list[DatasetFoldMembership] = []
    excluded: dict[str, int] = defaultdict(int)
    for membership in memberships:
        if membership.as_of_ts not in month_end_decision_ts_values:
            excluded["non_month_end_decision_ts"] += 1
            continue
        selected.append(membership)
    selected.sort(
        key=lambda membership: (
            membership.fold_id,
            membership.split_name,
            membership.as_of_ts,
            membership.ticker,
            membership.observation_id,
        )
    )
    return selected, dict(sorted(excluded.items()))


def _prediction_research_extra_fields(payload: dict[str, object]) -> dict[str, object] | None:
    extra_fields = {
        "momentum_formula_family": payload.get("momentum_formula_family"),
        "gate_formula_family": payload.get("gate_formula_family"),
        "label_column": payload.get("label_column"),
        "training_target_column": payload.get("training_target_column"),
        "label_formula_family": payload.get("label_formula_family"),
        "target_horizon_family": payload.get("target_horizon_family"),
        "target_horizon_bars": payload.get("target_horizon_bars"),
        "target_alignment_truth": payload.get("target_alignment_truth"),
        "valuation_convention": payload.get("valuation_convention"),
    }
    extra_fields = {key: value for key, value in extra_fields.items() if value is not None}
    if not extra_fields:
        return None
    return extra_fields


def _prediction_stage_extra_fields(payload: dict[str, object]) -> dict[str, object] | None:
    extra_fields = {
        "prediction_stage_family": payload.get("prediction_stage_family"),
        "prediction_artifact_role": payload.get("prediction_artifact_role"),
        "source_prediction_artifact_id": payload.get("source_prediction_artifact_id"),
    }
    extra_fields = {key: value for key, value in extra_fields.items() if value is not None}
    if not extra_fields:
        return None
    return extra_fields


def _build_ml_strategy_promotion_extra_fields(
    *,
    payload: dict[str, object],
    market_data_parent_id: str | None,
    decision_coverage_rows: list[dict[str, object]] | None,
    classification_registry_path: str | None,
    benchmark_preflight: dict[str, object],
    promotion_state: dict[str, object],
    provenance_resolution: str,
) -> dict[str, object] | None:
    ml_fields = {
        "ml_strategy_variant": payload.get("ml_strategy_variant"),
        "ml_score_usage_semantics": payload.get("ml_score_usage_semantics"),
        "missing_prediction_policy": payload.get("missing_prediction_policy"),
        "rebalance_frequency": payload.get("rebalance_frequency"),
        "rebalance_calendar_basis": payload.get("rebalance_calendar_basis"),
        "benchmark_symbol": payload.get("benchmark_symbol"),
        "basket_target_count": payload.get("basket_target_count"),
        "action_timing_policy": payload.get("action_timing_policy"),
        "temporal_evaluation_mode": payload.get("temporal_evaluation_mode"),
        "promotion_readiness_status": payload.get("promotion_readiness_status"),
        "strategy_validity_truth": payload.get("strategy_validity_truth"),
        "label_column": payload.get("label_column"),
        "training_target_column": payload.get("training_target_column"),
        "label_formula_family": payload.get("label_formula_family"),
        "target_horizon_family": payload.get("target_horizon_family"),
        "target_horizon_bars": payload.get("target_horizon_bars"),
        "target_alignment_truth": payload.get("target_alignment_truth"),
        "evaluation_family": payload.get("evaluation_family"),
        "valuation_convention": payload.get("valuation_convention"),
        "cost_application_truth": payload.get("cost_application_truth"),
    }
    if all(value is None for value in ml_fields.values()) and decision_coverage_rows is None:
        return None
    extra_fields = {
        **ml_fields,
        "market_data_parent_id": market_data_parent_id,
        "decision_clock": payload.get("decision_clock"),
        "provenance_resolution": provenance_resolution,
        "promotion_readiness_status": promotion_state["promotion_readiness_status"],
        "promotion_blocker_families": promotion_state["promotion_blocker_families"],
        "promotion_blockers_by_family": promotion_state["promotion_blockers_by_family"],
        "promotion_blockers": promotion_state["promotion_blockers"],
        "benchmark_actionability_status": benchmark_preflight["benchmark_actionability_status"],
        "benchmark_actionability_reason": benchmark_preflight["benchmark_actionability_reason"],
        "decision_coverage_rows": [] if decision_coverage_rows is None else decision_coverage_rows,
        **get_classification_registry_provenance(
            classification_registry_path=classification_registry_path,
        ),
        "promotion_lane_role": resolve_ml_promotion_lane_fields(payload)["promotion_lane_role"],
        "promotion_lane_role_resolution": PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT,
        "classification_truth_status": CLASSIFICATION_TRUTH_STATUS,
    }
    return extra_fields or None


def _merge_manifest_extra_fields(*extra_sets: dict[str, object] | None) -> dict[str, object] | None:
    merged: dict[str, object] = {}
    for extra_set in extra_sets:
        if extra_set:
            merged.update(extra_set)
    return merged or None


def _build_ml_strategy_decision_coverage_rows(
    *,
    db_path: str,
    market_data_parent_id: str,
    dataset_build_summary,
    semantic_row_payloads: list[dict[str, object]],
    candidate_row_payloads: list[dict[str, object]] | None = None,
    fold_manifest_rows: list[dict[str, object]] | None = None,
    classification_registry_path: str | None,
    classification_overrides: dict[str, str] | None,
) -> list[dict[str, object]]:
    owner_tickers_by_decision_ts: dict[str, set[str]] = defaultdict(set)
    for row in semantic_row_payloads:
        owner_tickers_by_decision_ts[str(row["decision_ts"])].add(str(row["ticker"]))
    candidate_tickers_by_decision_ts: dict[str, set[str]] = defaultdict(set)
    for row in semantic_row_payloads if candidate_row_payloads is None else candidate_row_payloads:
        candidate_tickers_by_decision_ts[str(row["decision_ts"])].add(str(row["ticker"]))

    evaluation_rows = build_daily_universe_evaluation_rows(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    eligible_by_decision_ts: dict[str, set[str]] = defaultdict(set)
    decision_ts_by_date = _resolve_decision_ts_by_trading_date(db_path=db_path, market_data_parent_id=market_data_parent_id)
    month_end_decision_ts_set = _resolve_month_end_decision_ts_values(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
    )
    for row in evaluation_rows:
        if not bool(row["eligible"]):
            continue
        trade_date = iso_ts_to_date(str(row["trading_date"]))
        decision_ts = decision_ts_by_date.get(trade_date)
        if decision_ts is None or decision_ts not in month_end_decision_ts_set:
            continue
        eligible_by_decision_ts[decision_ts].add(str(row["ticker"]))

    label_tickers_by_decision_ts: dict[str, set[str]] = defaultdict(set)
    active_label_column = str(dataset_build_summary.label_column_list[0])
    for row in list_label_set_artifact_rows(db_path, dataset_build_summary.label_set_id):
        decision_ts = str(row.as_of_ts)
        if decision_ts in month_end_decision_ts_set:
            target_value = getattr(row, active_label_column)
            if target_value is not None:
                label_tickers_by_decision_ts[decision_ts].add(str(row.ticker))

    test_windows: list[dict[str, str]] = []
    if fold_manifest_rows is not None:
        for fold in fold_manifest_rows:
            if str(fold.get("fold_status", "realized")) != "realized":
                continue
            test_windows.append(
                {
                    "start_ts": str(fold["test_start_decision_ts"]),
                    "end_ts": str(fold["test_end_decision_ts_exclusive"]),
                }
            )
    else:
        for fold in dataset_build_summary.split_config.payload["fold_definition_payload"]["folds"]:
            test_windows.extend(list(fold["splits"].get("test", [])))
    month_end_decision_ts_values = sorted(
        decision_ts
        for decision_ts in (
            owner_tickers_by_decision_ts.keys()
            | candidate_tickers_by_decision_ts.keys()
            | eligible_by_decision_ts.keys()
            | label_tickers_by_decision_ts.keys()
        )
        if any(window["start_ts"] <= decision_ts < window["end_ts"] for window in test_windows)
    )
    coverage_rows: list[dict[str, object]] = []
    for decision_ts in month_end_decision_ts_values:
        eligible_tickers = eligible_by_decision_ts.get(decision_ts, set())
        owner_tickers = owner_tickers_by_decision_ts.get(decision_ts, set())
        candidate_tickers = candidate_tickers_by_decision_ts.get(decision_ts, set())
        label_tickers = label_tickers_by_decision_ts.get(decision_ts, set())
        coverage_rows.append(
            {
                "decision_ts": decision_ts,
                "eligible_symbol_count": len(eligible_tickers),
                "predicted_symbol_count": len(owner_tickers),
                "missing_prediction_symbol_count": max(0, len(eligible_tickers - owner_tickers)),
                "projected_owner_row_count": len(owner_tickers),
                "eligible_candidate_pair_count": len(eligible_tickers),
                "missing_label_candidate_pair_count": max(0, len(eligible_tickers - label_tickers)),
                "missing_fold_local_prediction_pair_count": max(
                    0,
                    len((eligible_tickers & label_tickers) - candidate_tickers),
                ),
                "duplicate_candidate_pair_count_resolved_by_owner_rule": max(0, len(candidate_tickers) - len(owner_tickers)),
            }
        )
    return coverage_rows


def _build_walk_forward_owner_rows(
    *,
    db_path: str,
    source_prediction_artifact_ids: list[str],
    fold_manifest: list[dict[str, object]],
    month_end_decision_ts_values: set[str],
) -> tuple[list[dict[str, object]], list[dict[str, object]], dict[str, int]]:
    fold_order_map = {
        str(fold["fold_id"]): str(fold["test_start_decision_ts"])
        for fold in fold_manifest
    }
    source_order_map = {
        source_prediction_artifact_id: index
        for index, source_prediction_artifact_id in enumerate(source_prediction_artifact_ids)
    }
    candidate_rows_by_key: dict[tuple[str, str], list[dict[str, object]]] = defaultdict(list)
    duplicate_count_by_decision_ts: dict[str, int] = defaultdict(int)
    for source_prediction_artifact_id in source_prediction_artifact_ids:
        for row in list_prediction_artifact_rows(db_path, source_prediction_artifact_id):
            if row.decision_ts not in month_end_decision_ts_values:
                continue
            if row.split_name != "test":
                continue
            candidate_payload = {
                "model_artifact_id": row.model_artifact_id,
                "training_run_id": row.training_run_id,
                "dataset_build_id": row.dataset_build_id,
                "observation_id": row.observation_id,
                "fold_id": row.fold_id,
                "split_name": row.split_name,
                "source_fold_id": row.fold_id,
                "source_training_run_id": row.training_run_id,
                "source_prediction_artifact_id": source_prediction_artifact_id,
                "ticker": row.ticker,
                "timeframe": row.timeframe,
                "as_of_ts": row.as_of_ts,
                "decision_ts": row.decision_ts,
                "prediction_available_ts": row.prediction_available_ts,
                "pred__forward_return_5": row.pred__forward_return_5,
                "pred__forward_return_20": row.pred__forward_return_20,
                "pred__action_hold_monthly_return": row.pred__action_hold_monthly_return,
                "rank__momentum_score": row.rank__momentum_score,
                "regime__benchmark_trend_gate": row.regime__benchmark_trend_gate,
            }
            candidate_rows_by_key[(row.ticker, row.decision_ts)].append(candidate_payload)
    owner_rows: list[dict[str, object]] = []
    candidate_rows: list[dict[str, object]] = []
    for key in sorted(candidate_rows_by_key.keys(), key=lambda item: (item[1], item[0])):
        candidates = sorted(
            candidate_rows_by_key[key],
            key=lambda row: (
                fold_order_map.get(str(row["source_fold_id"]), ""),
                -source_order_map.get(str(row["source_prediction_artifact_id"]), -1),
                str(row["observation_id"]),
            ),
            reverse=True,
        )
        owner_rows.append(candidates[0])
        candidate_rows.extend(candidates)
        duplicate_count_by_decision_ts[str(candidates[0]["decision_ts"])] += max(0, len(candidates) - 1)
    owner_rows.sort(key=lambda row: (str(row["decision_ts"]), str(row["ticker"]), str(row["observation_id"])))
    candidate_rows.sort(key=lambda row: (str(row["decision_ts"]), str(row["ticker"]), str(row["observation_id"]), str(row["source_prediction_artifact_id"])))
    return owner_rows, candidate_rows, dict(duplicate_count_by_decision_ts)


def validate_ml_walk_forward_projection_closure(
    *,
    db_path: str,
    market_data_parent_id: str,
    source_prediction_artifact_ids: list[str],
    fold_manifest: list[dict[str, object]],
    owner_rows: list[dict[str, object]] | None = None,
    prediction_artifact_id: str | None = None,
) -> list[str]:
    if prediction_artifact_id is not None and owner_rows is not None:
        raise ValueError("prediction_artifact_id and owner_rows are mutually exclusive")
    if prediction_artifact_id is None and owner_rows is None:
        raise ValueError("prediction_artifact_id or owner_rows is required")
    issues: list[str] = []
    ordered_source_ids = list(source_prediction_artifact_ids)
    if len(ordered_source_ids) != len(set(ordered_source_ids)):
        issues.append("duplicate_source_prediction_artifact_ids")
    month_end_decision_ts_values = _resolve_month_end_decision_ts_values(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
    )
    expected_owner_rows, _, _ = _build_walk_forward_owner_rows(
        db_path=db_path,
        source_prediction_artifact_ids=ordered_source_ids,
        fold_manifest=fold_manifest,
        month_end_decision_ts_values=month_end_decision_ts_values,
    )
    actual_rows = (
        list_prediction_artifact_rows(db_path, prediction_artifact_id)
        if prediction_artifact_id is not None
        else owner_rows
    )
    assert actual_rows is not None
    def _resolve_row_value(row: Any, field_name: str) -> object:
        if isinstance(row, dict):
            return row.get(field_name)
        return getattr(row, field_name)

    actual_row_payloads = [
        {
            "ticker": _resolve_row_value(row, "ticker"),
            "decision_ts": _resolve_row_value(row, "decision_ts"),
            "pred__forward_return_5": _resolve_row_value(row, "pred__forward_return_5"),
            "pred__forward_return_20": _resolve_row_value(row, "pred__forward_return_20"),
            "pred__action_hold_monthly_return": _resolve_row_value(row, "pred__action_hold_monthly_return"),
            "source_fold_id": _resolve_row_value(row, "source_fold_id"),
            "source_training_run_id": _resolve_row_value(row, "source_training_run_id"),
            "source_prediction_artifact_id": _resolve_row_value(row, "source_prediction_artifact_id"),
        }
        for row in actual_rows
    ]
    for row in actual_row_payloads:
        if row["source_prediction_artifact_id"] not in ordered_source_ids:
            issues.append("row_source_prediction_artifact_outside_ordered_source_prediction_artifact_ids")
            break
    expected_by_key = {
        (str(row["ticker"]), str(row["decision_ts"])): row
        for row in expected_owner_rows
    }
    actual_by_key = {
        (str(row["ticker"]), str(row["decision_ts"])): row
        for row in actual_row_payloads
    }
    if len(actual_by_key) != len(actual_row_payloads):
        issues.append("duplicate_projected_rows_for_ticker_decision_ts")
    if set(actual_by_key) != set(expected_by_key):
        issues.append("projected_owner_key_set_not_reproducible_from_source_prediction_artifact_ids")
    for key in sorted(set(actual_by_key) & set(expected_by_key)):
        actual = actual_by_key[key]
        expected = expected_by_key[key]
        if (
            actual["source_fold_id"] != expected["source_fold_id"]
            or actual["source_training_run_id"] != expected["source_training_run_id"]
            or actual["source_prediction_artifact_id"] != expected["source_prediction_artifact_id"]
            or actual["pred__forward_return_5"] != expected["pred__forward_return_5"]
            or actual["pred__forward_return_20"] != expected["pred__forward_return_20"]
            or actual["pred__action_hold_monthly_return"] != expected["pred__action_hold_monthly_return"]
        ):
            issues.append("projected_owner_assignment_not_reproducible_from_fold_manifest")
            break
    return sorted(set(issues))


def _resolve_decision_ts_by_trading_date(
    *,
    db_path: str,
    market_data_parent_id: str,
) -> dict[date, str]:
    parent_rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    return {
        iso_ts_to_date(str(row["ts"])): str(row["ts"])
        for row in parent_rows
    }


def _rule_strategy_promotion_extra_fields(
    *,
    parent_manifest: dict[str, object],
    fold_manifest: dict[str, Any],
    registry_provenance: dict[str, str],
    promotion_state: dict[str, object],
    strategy_variant: str,
) -> dict[str, object]:
    lane_fields = resolve_rule_promotion_lane_fields({}, strategy_variant=strategy_variant)
    extra_fields = {
        **registry_provenance,
        "adjusted_verification_status": parent_manifest.get("adjusted_verification_status", "blocked"),
        "adjusted_verification_reason": parent_manifest.get("adjusted_verification_reason"),
        "classification_truth_status": registry_provenance.get("classification_truth_status"),
        "promotion_lane_role": lane_fields["promotion_lane_role"],
        "promotion_lane_role_resolution": RULE_PROMOTION_LANE_ROLE_RESOLUTION_EXPLICIT,
        "promotion_readiness_status": promotion_state["promotion_readiness_status"],
        "promotion_blockers": list(promotion_state["promotion_blockers"]),
        "benchmark_actionability_status": promotion_state["benchmark_actionability_status"],
        "benchmark_actionability_reason": promotion_state["benchmark_actionability_reason"],
        "walk_forward_fold_manifest": list(fold_manifest["folds"]),
        "walk_forward_fold_manifest_content_hash": fold_manifest["walk_forward_fold_manifest_content_hash"],
        "walk_forward_fold_policy_hash": fold_manifest["walk_forward_fold_policy_hash"],
        "candidate_fold_count": fold_manifest["candidate_fold_count"],
        "realized_fold_count": fold_manifest["realized_fold_count"],
    }
    return {key: value for key, value in extra_fields.items() if value is not None}


def _validate_feature_resolution(feature_column_list: list[str]) -> None:
    if not feature_column_list:
        raise ValueError("prediction requires at least one feature column")
    if any(not column_name.startswith("f__") for column_name in feature_column_list):
        raise ValueError("prediction feature resolution may not include non-feature columns")
    if any(column_name.startswith("y__") for column_name in feature_column_list):
        raise ValueError("prediction feature resolution may not include label columns")


def _score_membership(
    *,
    db_path: str,
    membership: DatasetFoldMembership,
    dataset_build_id: str,
    model_artifact,
    feature_column_list: list[str],
    prediction_spec: PredictionSpec,
) -> dict[str, object]:
    dataset_row = get_dataset_row(db_path, dataset_build_id, membership.observation_id)
    if dataset_row is None:
        raise ValueError(f"missing dataset row for selected observation_id: {membership.observation_id}")
    model_payload = _read_model_payload(db_path, model_artifact.model_artifact_id)
    if tuple(model_payload["feature_column_list"]) != tuple(feature_column_list):
        raise ValueError("model payload feature_column_list does not match manifest feature_column_list")
    target_column_list = tuple(model_payload["target_column_list"])
    if len(target_column_list) != 1:
        raise ValueError("model payload must resolve to exactly one active target column")
    output_column = prediction_spec.output_column_list[0]
    prediction_value = _predict(dataset_row, feature_column_list, model_payload)
    row_payload = {
        "model_artifact_id": model_artifact.model_artifact_id,
        "training_run_id": model_artifact.training_run_id,
        "dataset_build_id": dataset_build_id,
        "observation_id": membership.observation_id,
        "fold_id": membership.fold_id,
        "split_name": membership.split_name,
        "ticker": membership.ticker,
        "timeframe": membership.timeframe,
        "as_of_ts": membership.as_of_ts,
        "decision_ts": membership.as_of_ts,
        "prediction_available_ts": membership.as_of_ts,
        "pred__forward_return_5": None,
        "pred__forward_return_20": None,
        "pred__action_hold_monthly_return": None,
        "rank__momentum_score": None,
        "regime__benchmark_trend_gate": None,
    }
    if output_column not in {"pred__forward_return_5", "pred__forward_return_20", "pred__action_hold_monthly_return"}:
        raise ValueError(f"unsupported trained-model prediction output column: {output_column}")
    row_payload[output_column] = canonicalize_prediction_float(prediction_value)
    return row_payload


def _predict(dataset_row: DatasetRow, feature_column_list: list[str], model_payload: dict[str, object]) -> float:
    prediction = float(model_payload["intercept"])
    for coefficient, column_name in zip(model_payload["coefficients"], feature_column_list, strict=True):
        prediction += float(coefficient) * float(getattr(dataset_row, column_name))
    return prediction


def _read_model_payload(db_path: str, model_artifact_id: str) -> dict[str, Any]:
    path = get_artifact_root(db_path, "training_artifacts") / "model_artifacts" / model_artifact_id / "model.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _persist_prediction_run(conn, manifest: dict[str, object]) -> None:
    conn.execute(
        """
        INSERT INTO prediction_runs (
            prediction_run_id,
            model_artifact_id,
            dataset_build_id,
            prediction_spec_id,
            prediction_spec_version,
            prediction_source_family,
            score_semantics,
            market_data_parent_id,
            rule_baseline_recipe,
            benchmark_symbol,
            basket_target_count,
            price_basis_truth,
            temporal_evaluation_mode,
            prediction_stage_family,
            prediction_artifact_role,
            source_prediction_artifact_id,
            selected_fold_list_json,
            selected_split_list_json,
            feature_column_list_json,
            output_column_list_json,
            row_count_by_fold_and_split_json,
            excluded_membership_count_total,
            excluded_membership_count_by_reason_json,
            prediction_artifact_ids_json,
            content_hash,
            code_version,
            environment_reference,
            run_started_at,
            run_completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            manifest["prediction_run_id"],
            manifest["model_artifact_id"],
            manifest["dataset_build_id"],
            manifest["prediction_spec_id"],
            manifest["prediction_spec_version"],
            manifest["prediction_source_family"],
            manifest["score_semantics"],
            manifest["market_data_parent_id"],
            manifest["rule_baseline_recipe"],
            manifest["benchmark_symbol"],
            manifest["basket_target_count"],
            manifest["price_basis_truth"],
            manifest["temporal_evaluation_mode"],
            manifest.get("prediction_stage_family"),
            manifest.get("prediction_artifact_role"),
            manifest.get("source_prediction_artifact_id"),
            json.dumps(manifest["selected_fold_list"], sort_keys=True),
            json.dumps(manifest["selected_split_list"], sort_keys=True),
            json.dumps(manifest["feature_column_list"], sort_keys=True),
            json.dumps(manifest["output_column_list"], sort_keys=True),
            json.dumps(manifest["row_count_by_fold_and_split"], sort_keys=True),
            manifest["excluded_membership_count_total"],
            json.dumps(manifest["excluded_membership_count_by_reason"], sort_keys=True),
            json.dumps(manifest["prediction_artifact_ids"], sort_keys=True),
            manifest["content_hash"],
            manifest["code_version"],
            manifest["environment_reference"],
            manifest["run_started_at"],
            manifest["run_completed_at"],
        ),
    )


def _persist_prediction_artifact(conn, manifest: dict[str, object]) -> None:
    conn.execute(
        """
        INSERT INTO prediction_artifacts (
            prediction_artifact_id,
            prediction_run_id,
            model_artifact_id,
            training_run_id,
            dataset_build_id,
            market_data_parent_id,
            prediction_spec_id,
            prediction_spec_version,
            prediction_source_family,
            score_semantics,
            rule_baseline_recipe,
            benchmark_symbol,
            basket_target_count,
            price_basis_truth,
            temporal_evaluation_mode,
            prediction_stage_family,
            prediction_artifact_role,
            source_prediction_artifact_id,
            model_role,
            input_membership_selector_json,
            feature_column_list_json,
            output_column_list_json,
            class_ordering,
            missing_input_policy,
            deployability_policy,
            determinism_mode,
            row_count_total,
            row_count_by_fold_and_split_json,
            excluded_membership_count_total,
            excluded_membership_count_by_reason_json,
            content_hash,
            created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            manifest["prediction_artifact_id"],
            manifest["prediction_run_id"],
            manifest["model_artifact_id"],
            manifest["training_run_id"],
            manifest["dataset_build_id"],
            manifest["market_data_parent_id"],
            manifest["prediction_spec_id"],
            manifest["prediction_spec_version"],
            manifest["prediction_source_family"],
            manifest["score_semantics"],
            manifest["rule_baseline_recipe"],
            manifest["benchmark_symbol"],
            manifest["basket_target_count"],
            manifest["price_basis_truth"],
            manifest["temporal_evaluation_mode"],
            manifest.get("prediction_stage_family"),
            manifest.get("prediction_artifact_role"),
            manifest.get("source_prediction_artifact_id"),
            manifest["model_role"],
            json.dumps(manifest["input_membership_selector"], sort_keys=True),
            json.dumps(manifest["feature_column_list"], sort_keys=True),
            json.dumps(manifest["output_column_list"], sort_keys=True),
            manifest["class_ordering"],
            manifest["missing_input_policy"],
            manifest["deployability_policy"],
            manifest["determinism_mode"],
            manifest["row_count_total"],
            json.dumps(manifest["row_count_by_fold_and_split"], sort_keys=True),
            manifest["excluded_membership_count_total"],
            json.dumps(manifest["excluded_membership_count_by_reason"], sort_keys=True),
            manifest["content_hash"],
            manifest["created_at"],
        ),
    )


def _persist_prediction_rows(conn, stored_rows: list[dict[str, object]]) -> None:
    for row in stored_rows:
        conn.execute(
            """
            INSERT INTO prediction_rows (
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
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["prediction_artifact_id"],
                row["prediction_run_id"],
                row["model_artifact_id"],
                row["training_run_id"],
                row["dataset_build_id"],
                row["observation_id"],
                row["fold_id"],
                row["split_name"],
                row.get("source_fold_id"),
                row.get("source_training_run_id"),
                row.get("source_prediction_artifact_id"),
                row["ticker"],
                row["timeframe"],
                row["as_of_ts"],
                row["decision_ts"],
                row["prediction_available_ts"],
                None if row["pred__forward_return_5"] is None else float(row["pred__forward_return_5"]),
                None if row.get("pred__forward_return_20") is None else float(row["pred__forward_return_20"]),
                None if row.get("pred__action_hold_monthly_return") is None else float(row["pred__action_hold_monthly_return"]),
                None if row["rank__momentum_score"] is None else float(row["rank__momentum_score"]),
                None if row.get("regime__benchmark_trend_gate") is None else int(row["regime__benchmark_trend_gate"]),
            ),
        )


def _build_rule_strategy_row_payloads(
    *,
    db_path: str,
    market_data_parent_id: str,
    prediction_spec: PredictionSpec,
    evaluation_rows: list[dict[str, object]],
    fold_manifest: dict[str, Any],
) -> tuple[list[dict[str, object]], dict[str, int]]:
    parent_rows = list_market_data_parent_rows_by_id(db_path, market_data_parent_id)
    row_by_ticker_and_date: dict[str, dict[date, dict[str, object]]] = defaultdict(dict)
    decision_ts_by_date: dict[date, str] = {}
    timeframe_by_ticker: dict[str, str] = {}
    for row in parent_rows:
        ticker = str(row["ticker"])
        trade_date = iso_ts_to_date(str(row["ts"]))
        row_by_ticker_and_date[ticker][trade_date] = row
        timeframe_by_ticker[ticker] = str(row["timeframe"])
        decision_ts_by_date.setdefault(trade_date, str(row["ts"]))

    eligible_by_date: dict[date, set[str]] = defaultdict(set)
    trading_dates = sorted({iso_ts_to_date(str(row["trading_date"])) for row in evaluation_rows})
    for row in evaluation_rows:
        if bool(row["eligible"]):
            eligible_by_date[iso_ts_to_date(str(row["trading_date"]))].add(str(row["ticker"]))

    month_end_dates = list_month_end_dates(trading_dates)
    benchmark_by_date = row_by_ticker_and_date.get("SPY", {})
    row_payloads: list[dict[str, object]] = []
    excluded: dict[str, int] = defaultdict(int)
    strategy_variant = str(
        prediction_spec.payload.get("rule_strategy_variant", prediction_spec.payload.get("rule_baseline_recipe"))
    )
    for month_end_index, decision_date in enumerate(month_end_dates):
        if month_end_index < 12:
            continue
        lookback_start_date = month_end_dates[month_end_index - 12]
        lookback_end_date = month_end_dates[month_end_index - 1]
        decision_ts = decision_ts_by_date[decision_date]
        regime_gate_value: int | None = None
        if strategy_variant_uses_regime_gate(strategy_variant):
            regime_window_dates = month_end_dates[month_end_index - 9 : month_end_index + 1]
            benchmark_rows = [benchmark_by_date.get(month_end_date) for month_end_date in regime_window_dates]
            if any(row is None for row in benchmark_rows):
                raise ValueError("rule strategy regime gate requires SPY month-end bars for every 10-month anchor")
            benchmark_closes = [float(row["close"]) for row in benchmark_rows if row is not None]
            benchmark_close = benchmark_closes[-1]
            benchmark_10m_sma = sum(benchmark_closes) / len(benchmark_closes)
            regime_gate_value = 1 if benchmark_close > benchmark_10m_sma else 0
        scored_rows_for_date: list[dict[str, object]] = []
        for ticker in sorted(eligible_by_date.get(decision_date, set())):
            ticker_rows = row_by_ticker_and_date.get(ticker, {})
            start_row = ticker_rows.get(lookback_start_date)
            end_row = ticker_rows.get(lookback_end_date)
            if start_row is None or end_row is None:
                excluded["missing_month_end_anchor"] += 1
                continue
            start_close = float(start_row["close"])
            end_close = float(end_row["close"])
            if start_close <= 0:
                excluded["invalid_month_end_anchor_price"] += 1
                continue
            score = end_close / start_close - 1.0
            timeframe = timeframe_by_ticker[ticker]
            scored_rows_for_date.append(
                {
                    "model_artifact_id": None,
                    "training_run_id": None,
                    "dataset_build_id": None,
                    "observation_id": _build_rule_baseline_observation_id(
                        prediction_spec_id=prediction_spec.prediction_spec_id,
                        market_data_parent_id=market_data_parent_id,
                        ticker=ticker,
                        timeframe=timeframe,
                        decision_ts=decision_ts,
                    ),
                    "ticker": ticker,
                    "timeframe": timeframe,
                    "as_of_ts": decision_ts,
                    "decision_ts": decision_ts,
                    "prediction_available_ts": decision_ts,
                    "pred__forward_return_5": None,
                    "rank__momentum_score": canonicalize_prediction_float(score),
                    "regime__benchmark_trend_gate": regime_gate_value,
                }
            )
        scored_rows_for_date.sort(
            key=lambda row: (
                -float(row["rank__momentum_score"]),
                str(row["ticker"]),
                str(row["observation_id"]),
            )
        )
        memberships = _resolve_rule_strategy_fold_memberships(
            prediction_spec=prediction_spec,
            decision_ts=decision_ts,
            fold_manifest=fold_manifest,
        )
        if not memberships:
            continue
        for base_row in scored_rows_for_date:
            for fold_id, split_name in memberships:
                row_payloads.append(
                    {
                        **base_row,
                        "fold_id": fold_id,
                        "split_name": split_name,
                    }
                )
    row_payloads.sort(key=lambda row: (str(row["decision_ts"]), str(row["ticker"]), str(row["observation_id"])))
    return row_payloads, dict(sorted(excluded.items()))


def _resolve_rule_strategy_fold_memberships(
    *,
    prediction_spec: PredictionSpec,
    decision_ts: str,
    fold_manifest: dict[str, Any],
) -> list[tuple[str, str]]:
    evaluation_mode = prediction_spec.payload.get("evaluation_mode", "provisional_full_history")
    if evaluation_mode != "promotion_walk_forward":
        return [("fold_000", "test")]
    memberships: list[tuple[str, str]] = []
    for fold in fold_manifest["folds"]:
        if fold["fold_status"] != "realized":
            continue
        if decision_ts < fold["train_start_decision_ts"] or decision_ts >= fold["test_end_decision_ts_exclusive"]:
            continue
        split_name = "train" if decision_ts < fold["test_start_decision_ts"] else "test"
        memberships.append((str(fold["fold_id"]), split_name))
    return memberships


def _resolve_parent_price_basis_truth(parent_manifest: dict[str, object]) -> str:
    if parent_manifest.get("adjusted_verification_status") == "verified":
        return "split_adjusted_verified"
    return "raw_only_provisional"


def _build_rule_baseline_observation_id(
    *,
    prediction_spec_id: str,
    market_data_parent_id: str,
    ticker: str,
    timeframe: str,
    decision_ts: str,
) -> str:
    return f"obs_{sha256_json({'prediction_spec_id': prediction_spec_id, 'market_data_parent_id': market_data_parent_id, 'ticker': ticker, 'timeframe': timeframe, 'decision_ts': decision_ts})}"


def _utc_now() -> str:
    from app.training.artifacts import utc_now

    return utc_now()


__all__ = [
    "run_prediction",
    "run_ml_strategy_prediction",
    "run_ml_strategy_projection",
    "run_ml_strategy_walk_forward_projection",
    "run_rule_baseline_prediction",
    "run_rule_strategy_prediction",
    "validate_ml_walk_forward_projection_closure",
]
