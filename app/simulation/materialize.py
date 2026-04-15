from __future__ import annotations

import json
from collections import defaultdict
from bisect import bisect_right
from typing import Any

from app.dataset_builder import get_dataset_build_summary
from app.db.connection import get_connection
from app.market_data import list_market_data_parent_rows_by_id
from app.market_data.artifacts import get_canonical_bar_set_manifest_by_id, get_market_data_parent_manifest_by_id, list_canonical_bar_set_rows
from app.market_data.classification_registry import list_classification_registry_provenance_issues
from app.market_data.truth_constants import (
    classification_truth_is_operational_ticker_keyed_not_historical,
)
from app.lineage import register_simulation_run, register_simulation_spec
from app.ml_strategy_promotion import (
    BENCHMARK_ACTIONABILITY_READY,
    build_ml_strategy_benchmark_preflight,
    build_ml_strategy_decision_ts_values,
    payload_matches_profile_for_variant,
)
from app.predictions import (
    get_prediction_artifact_summary,
    list_prediction_artifact_rows,
    validate_ml_walk_forward_projection_closure,
)
from app.predictions.artifacts import get_prediction_artifact_manifest
from app.ml_strategy_registry import (
    get_ml_strategy_profile,
    resolve_ml_promotion_lane_fields,
    resolve_ml_simulation_provenance,
    resolve_ml_strategy_variant,
)
from app.rule_strategy_registry import (
    resolve_prediction_research_provenance,
    resolve_rule_promotion_lane_fields,
)
from app.rule_strategy_promotion import build_rule_strategy_fold_manifest_content_hash
from app.rule_strategy_promotion import (
    build_rule_strategy_promotion_state,
    summarize_rule_strategy_fold_manifest,
)
from app.rule_selection import resolve_ranked_basket_selection
from app.simulation.artifacts import (
    build_simulation_run_content_hash,
    utc_now,
    write_simulation_run_artifact,
)
from app.simulation.ids import build_simulation_run_id
from app.simulation.serialization import canonicalize_simulation_float
from app.simulation.simulation_spec import get_default_simulation_spec, get_simulation_spec


def run_simulation(
    *,
    db_path: str,
    prediction_artifact_id: str,
    simulation_spec_id: str | None = None,
) -> dict[str, Any]:
    simulation_spec = get_default_simulation_spec() if simulation_spec_id is None else get_simulation_spec(simulation_spec_id)
    prediction_artifact = get_prediction_artifact_summary(db_path, prediction_artifact_id)
    prediction_manifest = get_prediction_artifact_manifest(db_path, prediction_artifact_id)
    _validate_prediction_artifact_compatibility(
        db_path=db_path,
        prediction_artifact=prediction_artifact,
        prediction_manifest=prediction_manifest,
        simulation_spec=simulation_spec,
    )
    canonical_bar_set_id: str | None
    if prediction_artifact.dataset_build_id is not None:
        dataset_build = get_dataset_build_summary(db_path, prediction_artifact.dataset_build_id)
        canonical_bar_set_id = dataset_build.canonical_bar_set_id
        canonical_manifest = get_canonical_bar_set_manifest_by_id(db_path, canonical_bar_set_id)
        replay_rows = list_canonical_bar_set_rows(db_path, canonical_manifest["content_hash"])
    else:
        dataset_build = None
        if prediction_artifact.market_data_parent_id is None:
            raise ValueError("rule-baseline simulation requires market_data_parent_id on prediction artifact")
        canonical_bar_set_id = prediction_artifact.market_data_parent_id
        replay_rows = list_market_data_parent_rows_by_id(db_path, prediction_artifact.market_data_parent_id)
    input_rows = list_prediction_artifact_rows(db_path, prediction_artifact_id)
    selected_rows, excluded_row_count_by_reason = _select_prediction_rows(input_rows, simulation_spec.payload["input_row_selector"])
    ml_hardening_fields: dict[str, object] | None = None
    if resolve_ml_strategy_variant(prediction_manifest) is not None:
        if prediction_artifact.market_data_parent_id is None:
            raise ValueError("ml strategy simulation requires market_data_parent_id on prediction artifact")
        ml_profile = get_ml_strategy_profile(resolve_ml_strategy_variant(prediction_manifest) or "")
        parent_rows = list_market_data_parent_rows_by_id(db_path, prediction_artifact.market_data_parent_id)
        parent_manifest = get_market_data_parent_manifest_by_id(db_path, prediction_artifact.market_data_parent_id)
        benchmark_preflight = build_ml_strategy_benchmark_preflight(
            parent_rows=parent_rows,
            decision_ts_values=build_ml_strategy_decision_ts_values(prediction_manifest),
            benchmark_symbol=ml_profile.benchmark_symbol,
            expected_decision_clock=ml_profile.decision_clock,
            expected_action_timing_policy=ml_profile.action_timing_policy,
            expected_valuation_convention=ml_profile.valuation_convention,
            observed_decision_clock=(
                None
                if prediction_manifest.get("decision_clock") is None
                else str(prediction_manifest.get("decision_clock"))
            ),
            observed_action_timing_policy=str(simulation_spec.payload.get("action_timing_policy")),
            observed_valuation_convention=(
                None
                if prediction_manifest.get("valuation_convention") is None
                else str(prediction_manifest.get("valuation_convention"))
            ),
            target_horizon_family=(
                None
                if prediction_manifest.get("target_horizon_family") is None
                else str(prediction_manifest.get("target_horizon_family"))
            ),
            parent_adjusted_open_provenance_status=(
                None
                if parent_manifest.get("adjusted_open_provenance_status") is None
                else str(parent_manifest.get("adjusted_open_provenance_status"))
            ),
        )
        ml_provenance = resolve_ml_simulation_provenance(prediction_manifest)
        ml_hardening_fields = {
            "label_formula_family": prediction_manifest.get("label_formula_family"),
            "target_horizon_family": prediction_manifest.get("target_horizon_family"),
            "target_horizon_bars": prediction_manifest.get("target_horizon_bars"),
            "target_alignment_truth": prediction_manifest.get("target_alignment_truth"),
            "evaluation_family": prediction_manifest.get("evaluation_family"),
            "valuation_convention": prediction_manifest.get("valuation_convention"),
            "cost_application_truth": prediction_manifest.get("cost_application_truth", simulation_spec.payload.get("cost_application_truth")),
            "provenance_resolution": str(ml_provenance["provenance_resolution"]),
            "promotion_readiness_status": prediction_manifest.get("promotion_readiness_status"),
            "promotion_blocker_families": prediction_manifest.get("promotion_blocker_families"),
            "promotion_blockers_by_family": prediction_manifest.get("promotion_blockers_by_family"),
            "promotion_blockers": prediction_manifest.get("promotion_blockers"),
            "benchmark_actionability_status": benchmark_preflight["benchmark_actionability_status"],
            "benchmark_actionability_reason": benchmark_preflight["benchmark_actionability_reason"],
        }
    if simulation_spec.payload["decision_rule_family"] == "ranked_long_only_monthly_rebalance":
        payloads = _build_ranked_basket_run_payloads(
            selected_rows=selected_rows,
            replay_rows=replay_rows,
            initial_capital=float(simulation_spec.payload["initial_capital"]),
            basket_target_count=int(simulation_spec.payload["basket_target_count"]),
            benchmark_symbol=str(simulation_spec.payload["benchmark_symbol"]),
            fold_handling_mode=str(simulation_spec.payload["fold_handling_mode"]),
            strategy_variant=str(prediction_manifest.get("rule_strategy_variant", prediction_manifest.get("rule_baseline_recipe"))),
            ml_strategy_variant=resolve_ml_strategy_variant(prediction_manifest),
            ranking_column=str(simulation_spec.payload["decision_rule_parameters"]["prediction_column"]),
            regime_gate_column=simulation_spec.payload["decision_rule_parameters"].get("regime_gate_column"),
            gate_off_behavior=simulation_spec.payload["decision_rule_parameters"].get("gate_off_behavior"),
            turnover_policy_family=str(simulation_spec.payload["decision_rule_parameters"].get("turnover_policy_family", "none")),
            entry_rank_threshold=simulation_spec.payload["decision_rule_parameters"].get("entry_rank_threshold"),
            exit_rank_threshold=simulation_spec.payload["decision_rule_parameters"].get("exit_rank_threshold"),
        )
    else:
        payloads = _build_run_payloads(
            selected_rows=selected_rows,
            replay_rows=replay_rows,
            initial_capital=float(simulation_spec.payload["initial_capital"]),
        )

    simulation_run_id = build_simulation_run_id()
    run_started_at = utc_now()
    run_completed_at = utc_now()
    manifest = {
        "artifact_type": "simulation_run",
        "simulation_run_id": simulation_run_id,
        "prediction_artifact_id": prediction_artifact.prediction_artifact_id,
        "prediction_run_id": prediction_artifact.prediction_run_id,
        "model_artifact_id": prediction_artifact.model_artifact_id,
        "training_run_id": prediction_artifact.training_run_id,
        "dataset_build_id": prediction_artifact.dataset_build_id,
        "simulation_spec_id": simulation_spec.simulation_spec_id,
        "simulation_spec_version": simulation_spec.version,
        "canonical_bar_set_id": canonical_bar_set_id,
        "market_data_parent_id": prediction_artifact.market_data_parent_id,
        "input_row_selector": simulation_spec.payload["input_row_selector"],
        "fold_handling_mode": simulation_spec.payload["fold_handling_mode"],
        "capital_reset_policy": simulation_spec.payload["capital_reset_policy"],
        "prediction_column_list": list(simulation_spec.payload["required_prediction_columns"]),
        "prediction_source_family": prediction_artifact.prediction_source_family,
        "rule_strategy_variant": prediction_manifest.get("rule_strategy_variant", prediction_manifest.get("rule_baseline_recipe")),
        "ml_strategy_variant": resolve_ml_strategy_variant(prediction_manifest),
        "ml_score_usage_semantics": prediction_manifest.get("ml_score_usage_semantics"),
        "missing_prediction_policy": prediction_manifest.get("missing_prediction_policy"),
        "strategy_validity_truth": prediction_manifest.get("strategy_validity_truth"),
        "label_formula_family": prediction_manifest.get("label_formula_family"),
        "target_horizon_family": prediction_manifest.get("target_horizon_family"),
        "target_horizon_bars": prediction_manifest.get("target_horizon_bars"),
        "target_alignment_truth": prediction_manifest.get("target_alignment_truth"),
        "evaluation_family": prediction_manifest.get("evaluation_family"),
        "valuation_convention": prediction_manifest.get("valuation_convention"),
        "decision_coverage_rows": prediction_manifest.get("decision_coverage_rows"),
        "score_semantics": prediction_artifact.score_semantics,
        "regime_gate_semantics": prediction_manifest.get("regime_gate_semantics"),
        "gate_benchmark_symbol": prediction_manifest.get("gate_benchmark_symbol"),
        "gate_rule": prediction_manifest.get("gate_rule"),
        "momentum_formula_family": prediction_manifest.get("momentum_formula_family"),
        "gate_formula_family": prediction_manifest.get("gate_formula_family"),
        "cost_application_truth": (
            simulation_spec.payload.get("cost_application_truth")
            if ml_hardening_fields is None
            else ml_hardening_fields["cost_application_truth"]
        ),
        "turnover_policy_family": prediction_manifest.get("turnover_policy_family"),
        "entry_rank_threshold": prediction_manifest.get("entry_rank_threshold"),
        "exit_rank_threshold": prediction_manifest.get("exit_rank_threshold"),
        "action_timing_policy": simulation_spec.payload["action_timing_policy"],
        "decision_rule_family": simulation_spec.payload["decision_rule_family"],
        "sizing_policy": simulation_spec.payload["sizing_policy"],
        "order_model": simulation_spec.payload["order_model"],
        "fill_model": simulation_spec.payload["fill_model"],
        "fee_model": simulation_spec.payload["fee_model"],
        "slippage_model": simulation_spec.payload["slippage_model"],
        "mark_price_policy": simulation_spec.payload["mark_price_policy"],
        "missing_market_data_policy": simulation_spec.payload["missing_market_data_policy"],
        "determinism_mode": simulation_spec.payload["determinism_mode"],
        "portfolio_base_currency": simulation_spec.payload["portfolio_base_currency"],
        "initial_capital": simulation_spec.payload["initial_capital"],
        "leverage_policy": simulation_spec.payload["leverage_policy"],
        "shorting_policy": simulation_spec.payload["shorting_policy"],
        "row_count_input": len(input_rows),
        "row_count_selected": len(selected_rows),
        "row_count_selected_by_fold_and_split": _count_by_fold_and_split(selected_rows),
        "excluded_row_count_total": sum(excluded_row_count_by_reason.values()),
        "excluded_row_count_by_reason": excluded_row_count_by_reason,
        "decision_count_total": len(payloads["decision_payloads"]),
        "order_count_total": len(payloads["order_payloads"]),
        "rejected_order_count_total": 0,
        "fill_count_total": len(payloads["fill_payloads"]),
        "trade_count_total": len(payloads["trade_payloads"]),
        "benchmark_symbol": simulation_spec.payload.get("benchmark_symbol"),
        "basket_target_count": simulation_spec.payload.get("basket_target_count"),
        "price_basis_truth": prediction_artifact.price_basis_truth,
        "benchmark_price_basis_truth": prediction_artifact.price_basis_truth,
        "temporal_evaluation_mode": prediction_artifact.temporal_evaluation_mode,
        "decision_clock": prediction_manifest.get("decision_clock"),
        "classification_registry_version": prediction_manifest.get("classification_registry_version"),
        "classification_registry_mode": prediction_manifest.get("classification_registry_mode"),
        "classification_registry_hash": prediction_manifest.get("classification_registry_hash"),
        "classification_truth_status": prediction_manifest.get("classification_truth_status"),
        "adjusted_verification_status": prediction_manifest.get("adjusted_verification_status"),
        "adjusted_verification_reason": prediction_manifest.get("adjusted_verification_reason"),
        "provenance_resolution": (
            None if ml_hardening_fields is None else ml_hardening_fields["provenance_resolution"]
        ),
        "promotion_readiness_status": (
            prediction_manifest.get("promotion_readiness_status")
            if ml_hardening_fields is None
            else ml_hardening_fields["promotion_readiness_status"]
        ),
        "promotion_lane_role": prediction_manifest.get("promotion_lane_role"),
        "promotion_lane_role_resolution": prediction_manifest.get("promotion_lane_role_resolution"),
        "promotion_blocker_families": (
            None if ml_hardening_fields is None else ml_hardening_fields["promotion_blocker_families"]
        ),
        "promotion_blockers_by_family": (
            None if ml_hardening_fields is None else ml_hardening_fields["promotion_blockers_by_family"]
        ),
        "promotion_blockers": (
            prediction_manifest.get("promotion_blockers")
            if ml_hardening_fields is None
            else ml_hardening_fields["promotion_blockers"]
        ),
        "benchmark_actionability_status": (
            prediction_manifest.get("benchmark_actionability_status")
            if ml_hardening_fields is None
            else ml_hardening_fields["benchmark_actionability_status"]
        ),
        "benchmark_actionability_reason": (
            prediction_manifest.get("benchmark_actionability_reason")
            if ml_hardening_fields is None
            else ml_hardening_fields["benchmark_actionability_reason"]
        ),
        "walk_forward_fold_manifest": prediction_manifest.get("walk_forward_fold_manifest"),
        "walk_forward_fold_manifest_content_hash": prediction_manifest.get("walk_forward_fold_manifest_content_hash"),
        "walk_forward_fold_policy_hash": prediction_manifest.get("walk_forward_fold_policy_hash"),
        "candidate_fold_count": prediction_manifest.get("candidate_fold_count"),
        "realized_fold_count": prediction_manifest.get("realized_fold_count"),
        "portfolio_start_ts": payloads["portfolio_start_ts"],
        "portfolio_end_ts": payloads["portfolio_end_ts"],
        "code_version": None,
        "environment_reference": None,
        "run_started_at": run_started_at,
        "run_completed_at": run_completed_at,
    }
    manifest["content_hash"] = build_simulation_run_content_hash(
        prediction_artifact_id=manifest["prediction_artifact_id"],
        prediction_run_id=manifest["prediction_run_id"],
        model_artifact_id=manifest["model_artifact_id"],
        training_run_id=manifest["training_run_id"],
        dataset_build_id=manifest["dataset_build_id"],
        simulation_spec_id=manifest["simulation_spec_id"],
        canonical_bar_set_id=manifest["canonical_bar_set_id"],
        market_data_parent_id=manifest["market_data_parent_id"],
        input_row_selector=manifest["input_row_selector"],
        fold_handling_mode=manifest["fold_handling_mode"],
        capital_reset_policy=manifest["capital_reset_policy"],
        prediction_column_list=manifest["prediction_column_list"],
        prediction_source_family=manifest["prediction_source_family"],
        score_semantics=manifest["score_semantics"],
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
        initial_capital=manifest["initial_capital"],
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
        benchmark_symbol=manifest["benchmark_symbol"],
        basket_target_count=manifest["basket_target_count"],
        price_basis_truth=manifest["price_basis_truth"],
        temporal_evaluation_mode=manifest["temporal_evaluation_mode"],
        portfolio_start_ts=manifest["portfolio_start_ts"],
        portfolio_end_ts=manifest["portfolio_end_ts"],
        decision_payloads=payloads["decision_payloads"],
        order_payloads=payloads["order_payloads"],
        fill_payloads=payloads["fill_payloads"],
        trade_payloads=payloads["trade_payloads"],
        position_payloads=payloads["position_payloads"],
        portfolio_payloads=payloads["portfolio_payloads"],
        summary_metrics_payload=payloads["summary_metrics_payload"],
        extra_manifest_fields=_simulation_manifest_extra_fields(manifest),
    )
    artifact = write_simulation_run_artifact(
        db_path=db_path,
        manifest=manifest,
        decision_payloads=payloads["decision_payloads"],
        order_payloads=payloads["order_payloads"],
        fill_payloads=payloads["fill_payloads"],
        trade_payloads=payloads["trade_payloads"],
        position_payloads=payloads["position_payloads"],
        portfolio_payloads=payloads["portfolio_payloads"],
        summary_metrics_payload=payloads["summary_metrics_payload"],
    )

    with get_connection(db_path) as conn:
        _persist_simulation_run(conn, artifact["manifest"])
        _persist_summary_metrics(conn, simulation_run_id, artifact["summary_metrics_payload"])
        _persist_decision_rows(conn, simulation_run_id, artifact["decision_payloads"])
        _persist_fill_rows(conn, simulation_run_id, artifact["fill_payloads"])
        _persist_position_rows(conn, simulation_run_id, artifact["position_payloads"])
        register_simulation_spec(
            conn,
            simulation_spec_id=simulation_spec.simulation_spec_id,
            version=simulation_spec.version,
            content_hash=simulation_spec.content_hash,
            registered_at=run_started_at,
        )
        register_simulation_run(
            conn,
            manifest=artifact["manifest"],
            materialized_at=run_completed_at,
            manifest_path=artifact["manifest_path"],
            decision_path=artifact["decision_path"],
            order_path=artifact["order_path"],
            fill_path=artifact["fill_path"],
            trade_path=artifact["trade_path"],
            position_path=artifact["position_path"],
            portfolio_path=artifact["portfolio_path"],
            metrics_path=artifact["metrics_path"],
        )
        conn.commit()

    return {
        "simulation_run_id": simulation_run_id,
        "simulation_spec_id": simulation_spec.simulation_spec_id,
        "content_hash": artifact["manifest"]["content_hash"],
    }


def _simulation_manifest_extra_fields(manifest: dict[str, Any]) -> dict[str, object] | None:
    rule_fields = {
        "decision_clock": manifest["decision_clock"],
        "rule_strategy_variant": manifest["rule_strategy_variant"],
        "momentum_formula_family": manifest["momentum_formula_family"],
        "gate_formula_family": manifest["gate_formula_family"],
        "cost_application_truth": manifest["cost_application_truth"],
        "regime_gate_semantics": manifest["regime_gate_semantics"],
        "gate_benchmark_symbol": manifest["gate_benchmark_symbol"],
        "gate_rule": manifest["gate_rule"],
        "turnover_policy_family": manifest["turnover_policy_family"],
        "entry_rank_threshold": manifest["entry_rank_threshold"],
        "exit_rank_threshold": manifest["exit_rank_threshold"],
        "benchmark_price_basis_truth": manifest["benchmark_price_basis_truth"],
        "classification_registry_version": manifest["classification_registry_version"],
        "classification_registry_mode": manifest["classification_registry_mode"],
        "classification_registry_hash": manifest["classification_registry_hash"],
        "classification_truth_status": manifest["classification_truth_status"],
        "adjusted_verification_status": manifest["adjusted_verification_status"],
        "adjusted_verification_reason": manifest["adjusted_verification_reason"],
        "promotion_readiness_status": manifest["promotion_readiness_status"],
        "promotion_blockers": manifest["promotion_blockers"],
        "benchmark_actionability_status": manifest["benchmark_actionability_status"],
        "benchmark_actionability_reason": manifest["benchmark_actionability_reason"],
        "walk_forward_fold_manifest": manifest["walk_forward_fold_manifest"],
        "walk_forward_fold_manifest_content_hash": manifest["walk_forward_fold_manifest_content_hash"],
        "walk_forward_fold_policy_hash": manifest["walk_forward_fold_policy_hash"],
        "candidate_fold_count": manifest["candidate_fold_count"],
        "realized_fold_count": manifest["realized_fold_count"],
    }
    ml_fields = (
        {
            "ml_strategy_variant": manifest["ml_strategy_variant"],
            "ml_score_usage_semantics": manifest["ml_score_usage_semantics"],
            "missing_prediction_policy": manifest["missing_prediction_policy"],
            "strategy_validity_truth": manifest["strategy_validity_truth"],
            "label_formula_family": manifest.get("label_formula_family"),
            "target_horizon_family": manifest.get("target_horizon_family"),
            "target_horizon_bars": manifest.get("target_horizon_bars"),
            "target_alignment_truth": manifest.get("target_alignment_truth"),
            "evaluation_family": manifest.get("evaluation_family"),
            "valuation_convention": manifest.get("valuation_convention"),
            "cost_application_truth": manifest.get("cost_application_truth"),
            "provenance_resolution": manifest.get("provenance_resolution"),
            "promotion_readiness_status": manifest.get("promotion_readiness_status"),
            "promotion_lane_role": manifest.get("promotion_lane_role"),
            "promotion_lane_role_resolution": manifest.get("promotion_lane_role_resolution"),
            "benchmark_actionability_status": manifest.get("benchmark_actionability_status"),
            "benchmark_actionability_reason": manifest.get("benchmark_actionability_reason"),
            "promotion_blocker_families": manifest.get("promotion_blocker_families"),
            "promotion_blockers_by_family": manifest.get("promotion_blockers_by_family"),
            "promotion_blockers": manifest.get("promotion_blockers"),
            "decision_coverage_rows": manifest["decision_coverage_rows"],
        }
        if manifest.get("ml_strategy_variant") is not None
        else {}
    )
    merged = {**rule_fields, **ml_fields}
    return None if all(value is None for value in merged.values()) else merged


def _validate_prediction_artifact_compatibility(*, db_path: str, prediction_artifact, prediction_manifest, simulation_spec) -> None:
    expected_source_family = simulation_spec.payload.get("accepted_prediction_source_family")
    legacy_source_families = set(simulation_spec.payload.get("legacy_accepted_prediction_source_families", []))
    expected_score_semantics = simulation_spec.payload.get("accepted_score_semantics")
    required_columns = tuple(simulation_spec.payload["required_prediction_columns"])
    expected_prediction_stage_family = simulation_spec.payload.get("accepted_prediction_stage_family")
    expected_prediction_artifact_role = simulation_spec.payload.get("accepted_prediction_artifact_role")
    if (
        expected_source_family is not None
        and prediction_artifact.prediction_source_family != expected_source_family
        and prediction_artifact.prediction_source_family not in legacy_source_families
    ):
        raise ValueError("prediction artifact source family does not satisfy simulation spec")
    if expected_score_semantics is not None and prediction_artifact.score_semantics != expected_score_semantics:
        raise ValueError("prediction artifact score semantics do not satisfy simulation spec")
    if tuple(prediction_artifact.output_column_list) != required_columns:
        raise ValueError("prediction artifact output columns do not satisfy simulation spec")
    expected_price_basis_truth = simulation_spec.payload.get("price_basis_truth")
    if expected_price_basis_truth is not None and prediction_artifact.price_basis_truth != expected_price_basis_truth:
        raise ValueError("prediction artifact price basis truth does not satisfy simulation spec")
    expected_strategy_variant = simulation_spec.payload.get("accepted_rule_strategy_variant")
    manifest_strategy_variant = prediction_manifest.get("rule_strategy_variant", prediction_manifest.get("rule_baseline_recipe"))
    if expected_strategy_variant is not None and manifest_strategy_variant != expected_strategy_variant:
        raise ValueError("prediction artifact rule strategy variant does not satisfy simulation spec")
    expected_ml_strategy_variant = simulation_spec.payload.get("accepted_ml_strategy_variant")
    manifest_ml_strategy_variant = resolve_ml_strategy_variant(prediction_manifest)
    if expected_ml_strategy_variant is not None and manifest_ml_strategy_variant != expected_ml_strategy_variant:
        raise ValueError("prediction artifact ml strategy variant does not satisfy simulation spec")
    if (
        expected_prediction_stage_family is not None
        and prediction_manifest.get("prediction_stage_family") != expected_prediction_stage_family
    ):
        raise ValueError("prediction artifact stage family does not satisfy simulation spec")
    if (
        expected_prediction_artifact_role is not None
        and prediction_manifest.get("prediction_artifact_role") != expected_prediction_artifact_role
    ):
        raise ValueError("prediction artifact role does not satisfy simulation spec")
    expected_ml_score_usage_semantics = simulation_spec.payload.get("accepted_ml_score_usage_semantics")
    if (
        expected_ml_score_usage_semantics is not None
        and prediction_manifest.get("ml_score_usage_semantics") != expected_ml_score_usage_semantics
    ):
        raise ValueError("prediction artifact ml score usage semantics do not satisfy simulation spec")
    expected_missing_prediction_policy = simulation_spec.payload.get("accepted_missing_prediction_policy")
    if (
        expected_missing_prediction_policy is not None
        and prediction_manifest.get("missing_prediction_policy") != expected_missing_prediction_policy
    ):
        raise ValueError("prediction artifact missing prediction policy does not satisfy simulation spec")
    expected_decision_clock = simulation_spec.payload.get("accepted_decision_clock")
    if expected_decision_clock is not None and prediction_manifest.get("decision_clock") != expected_decision_clock:
        raise ValueError("prediction artifact decision clock does not satisfy simulation spec")
    expected_provisional_temporal_mode = simulation_spec.payload.get("accepted_temporal_evaluation_mode")
    if (
        expected_provisional_temporal_mode is not None
        and prediction_artifact.temporal_evaluation_mode != expected_provisional_temporal_mode
    ):
        raise ValueError("prediction artifact temporal evaluation mode does not satisfy simulation spec")
    expected_promotion_status = simulation_spec.payload.get("accepted_promotion_readiness_status")
    if (
        expected_promotion_status is not None
        and prediction_manifest.get("promotion_readiness_status") != expected_promotion_status
    ):
        raise ValueError("prediction artifact promotion readiness status does not satisfy simulation spec")
    expected_strategy_validity_truth = simulation_spec.payload.get("accepted_strategy_validity_truth")
    if (
        expected_strategy_validity_truth is not None
        and prediction_manifest.get("strategy_validity_truth") != expected_strategy_validity_truth
    ):
        raise ValueError("prediction artifact strategy validity truth does not satisfy simulation spec")
    expected_label_formula_family = simulation_spec.payload.get("accepted_label_formula_family")
    if (
        expected_label_formula_family is not None
        and prediction_manifest.get("label_formula_family") != expected_label_formula_family
    ):
        raise ValueError("prediction artifact label formula family does not satisfy simulation spec")
    expected_target_horizon_bars = simulation_spec.payload.get("accepted_target_horizon_bars")
    expected_target_horizon_family = simulation_spec.payload.get("accepted_target_horizon_family")
    if (
        expected_target_horizon_family is not None
        and prediction_manifest.get("target_horizon_family") != expected_target_horizon_family
    ):
        raise ValueError("prediction artifact target horizon family does not satisfy simulation spec")
    if (
        expected_target_horizon_bars is not None
        and prediction_manifest.get("target_horizon_bars") != expected_target_horizon_bars
    ):
        raise ValueError("prediction artifact target horizon bars do not satisfy simulation spec")
    expected_target_alignment_truth = simulation_spec.payload.get("accepted_target_alignment_truth")
    if (
        expected_target_alignment_truth is not None
        and prediction_manifest.get("target_alignment_truth") != expected_target_alignment_truth
    ):
        raise ValueError("prediction artifact target alignment truth does not satisfy simulation spec")
    expected_evaluation_family = simulation_spec.payload.get("accepted_evaluation_family")
    if (
        expected_evaluation_family is not None
        and prediction_manifest.get("evaluation_family") != expected_evaluation_family
    ):
        raise ValueError("prediction artifact evaluation family does not satisfy simulation spec")
    expected_valuation_convention = simulation_spec.payload.get("accepted_valuation_convention")
    if (
        expected_valuation_convention is not None
        and prediction_manifest.get("valuation_convention") != expected_valuation_convention
    ):
        raise ValueError("prediction artifact valuation convention does not satisfy simulation spec")
    expected_cost_application_truth = simulation_spec.payload.get("accepted_cost_application_truth")
    if (
        expected_cost_application_truth is not None
        and prediction_manifest.get("cost_application_truth") != expected_cost_application_truth
    ):
        raise ValueError("prediction artifact cost application truth does not satisfy simulation spec")
    expected_temporal_mode = simulation_spec.payload.get("temporal_evaluation_mode")
    if expected_temporal_mode is not None and prediction_artifact.temporal_evaluation_mode != expected_temporal_mode:
        raise ValueError("prediction artifact temporal evaluation mode does not satisfy simulation spec")
    expected_momentum_formula_family = simulation_spec.payload.get("accepted_momentum_formula_family")
    expected_gate_formula_family = simulation_spec.payload.get("accepted_gate_formula_family")
    if (
        expected_strategy_variant is not None
        or expected_momentum_formula_family is not None
        or expected_gate_formula_family is not None
    ):
        research_provenance = resolve_prediction_research_provenance(prediction_manifest)
        if research_provenance["provenance_resolution"] == "unresolved":
            if (
                expected_momentum_formula_family is not None
                and prediction_manifest.get("momentum_formula_family") is not None
                and prediction_manifest.get("momentum_formula_family") != expected_momentum_formula_family
            ):
                raise ValueError("prediction artifact momentum formula family does not satisfy simulation spec")
            if (
                expected_gate_formula_family is not None
                and prediction_manifest.get("gate_formula_family") is not None
                and prediction_manifest.get("gate_formula_family") != expected_gate_formula_family
            ):
                raise ValueError("prediction artifact gate formula family does not satisfy simulation spec")
            raise ValueError("prediction artifact research provenance is unresolved")
        if expected_momentum_formula_family is not None and research_provenance.get("momentum_formula_family") != expected_momentum_formula_family:
            raise ValueError("prediction artifact momentum formula family does not satisfy simulation spec")
        if expected_gate_formula_family is not None and research_provenance.get("gate_formula_family") != expected_gate_formula_family:
            raise ValueError("prediction artifact gate formula family does not satisfy simulation spec")
    required_provenance_resolution = simulation_spec.payload.get("required_provenance_resolution")
    if required_provenance_resolution is not None and research_provenance["provenance_resolution"] != required_provenance_resolution:
        raise ValueError("prediction artifact provenance resolution does not satisfy simulation spec")
    if expected_ml_strategy_variant is not None:
        ml_research_provenance = resolve_ml_simulation_provenance(prediction_manifest)
        if ml_research_provenance["provenance_resolution"] == "unresolved":
            raise ValueError("prediction artifact ml hardening provenance is unresolved")
        if not payload_matches_profile_for_variant(
            {
                **prediction_manifest,
                "action_timing_policy": simulation_spec.payload.get("action_timing_policy"),
                "cost_application_truth": prediction_manifest.get("cost_application_truth"),
            },
            get_ml_strategy_profile(expected_ml_strategy_variant),
        ):
            raise ValueError("prediction artifact ml hardening payload does not satisfy simulation spec")
        if prediction_manifest.get("promotion_blocker_families") is None:
            raise ValueError("prediction artifact promotion blocker families are required for ml hardening")
        if prediction_manifest.get("promotion_blockers_by_family") is None:
            raise ValueError("prediction artifact promotion blockers by family are required for ml hardening")
        lane_fields = resolve_ml_promotion_lane_fields(prediction_manifest)
        if (
            prediction_manifest.get("prediction_stage_family") == "ml_strategy_month_end_projection"
            and prediction_manifest.get("promotion_lane_role") is not None
        ):
            if prediction_manifest.get("promotion_lane_role") != lane_fields["promotion_lane_role"]:
                raise ValueError("prediction artifact promotion lane role does not satisfy registry truth")
            if prediction_manifest.get("promotion_lane_role_resolution") != "explicit":
                raise ValueError("prediction artifact promotion lane role resolution does not satisfy strategy projection requirements")
        if prediction_artifact.market_data_parent_id is None:
            raise ValueError("prediction artifact market_data_parent_id is required for ml hardening")
        parent_manifest = get_market_data_parent_manifest_by_id(db_path, prediction_artifact.market_data_parent_id)
        benchmark_preflight = build_ml_strategy_benchmark_preflight(
            parent_rows=list_market_data_parent_rows_by_id(db_path, prediction_artifact.market_data_parent_id),
            decision_ts_values=build_ml_strategy_decision_ts_values(prediction_manifest),
            benchmark_symbol=str(simulation_spec.payload.get("benchmark_symbol")),
            expected_decision_clock=str(simulation_spec.payload.get("accepted_decision_clock")),
            expected_action_timing_policy=str(simulation_spec.payload.get("action_timing_policy")),
            expected_valuation_convention=str(expected_valuation_convention),
            observed_decision_clock=(
                None
                if prediction_manifest.get("decision_clock") is None
                else str(prediction_manifest.get("decision_clock"))
            ),
            observed_action_timing_policy=str(simulation_spec.payload.get("action_timing_policy")),
            observed_valuation_convention=(
                None
                if prediction_manifest.get("valuation_convention") is None
                else str(prediction_manifest.get("valuation_convention"))
            ),
            target_horizon_family=(
                None
                if prediction_manifest.get("target_horizon_family") is None
                else str(prediction_manifest.get("target_horizon_family"))
            ),
            parent_adjusted_open_provenance_status=(
                None
                if parent_manifest.get("adjusted_open_provenance_status") is None
                else str(parent_manifest.get("adjusted_open_provenance_status"))
            ),
        )
        if prediction_manifest.get("benchmark_actionability_status") != benchmark_preflight["benchmark_actionability_status"]:
            raise ValueError("prediction artifact benchmark actionability status does not satisfy ml hardening helper")
        if prediction_manifest.get("benchmark_actionability_reason") != benchmark_preflight["benchmark_actionability_reason"]:
            raise ValueError("prediction artifact benchmark actionability reason does not satisfy ml hardening helper")
        if benchmark_preflight["benchmark_actionability_status"] != BENCHMARK_ACTIONABILITY_READY:
            raise ValueError("prediction artifact benchmark actionability status does not satisfy simulation spec")
        if not classification_truth_is_operational_ticker_keyed_not_historical(
            None
            if prediction_manifest.get("classification_truth_status") is None
            else str(prediction_manifest.get("classification_truth_status"))
        ):
            raise ValueError("prediction artifact classification truth status does not satisfy ml strategy simulation requirements")
        if prediction_artifact.temporal_evaluation_mode == "rolling_walk_forward_36m_train_12m_test_1m":
            if prediction_manifest.get("source_prediction_artifact_ids") is None:
                raise ValueError("prediction artifact source_prediction_artifact_ids are required for walk-forward ml simulation")
            closure_issues = validate_ml_walk_forward_projection_closure(
                db_path=db_path,
                market_data_parent_id=prediction_artifact.market_data_parent_id,
                source_prediction_artifact_ids=list(prediction_manifest.get("source_prediction_artifact_ids", [])),
                fold_manifest=list(prediction_manifest.get("walk_forward_fold_manifest", [])),
                prediction_artifact_id=prediction_artifact.prediction_artifact_id,
            )
            if closure_issues:
                raise ValueError("prediction artifact walk-forward provenance closure does not satisfy simulation spec")
    if expected_source_family in {"rule_strategy", "rule_baseline"} and prediction_manifest.get("promotion_lane_role") is not None:
        lane_fields = resolve_rule_promotion_lane_fields(prediction_manifest)
        if prediction_manifest.get("promotion_lane_role") != lane_fields["promotion_lane_role"]:
            raise ValueError("prediction artifact promotion lane role does not satisfy registry truth")
        if prediction_manifest.get("promotion_lane_role_resolution") != "explicit":
            raise ValueError("prediction artifact promotion lane role resolution does not satisfy strategy manifest requirements")
    if expected_source_family in {"rule_strategy", "rule_baseline"} and not classification_truth_is_operational_ticker_keyed_not_historical(
        None
        if prediction_manifest.get("classification_truth_status") is None
        else str(prediction_manifest.get("classification_truth_status"))
    ):
        raise ValueError("prediction artifact classification truth status does not satisfy simulation spec")
    if expected_source_family in {"rule_strategy", "rule_baseline"}:
        classification_issues = list_classification_registry_provenance_issues(
            {
                "classification_truth_status": prediction_manifest.get("classification_truth_status"),
                "classification_registry_version": prediction_manifest.get("classification_registry_version"),
                "classification_registry_mode": prediction_manifest.get("classification_registry_mode"),
                "classification_registry_hash": prediction_manifest.get("classification_registry_hash"),
            }
        )
        if classification_issues:
            raise ValueError("prediction artifact classification registry provenance does not satisfy simulation spec")
    if simulation_spec.payload.get("evaluation_mode") == "promotion_walk_forward":
        if prediction_manifest.get("adjusted_verification_status") != "verified":
            raise ValueError("prediction artifact adjusted verification status does not satisfy simulation spec")
        fold_manifest = prediction_manifest.get("walk_forward_fold_manifest")
        if not isinstance(fold_manifest, list):
            raise ValueError("prediction artifact walk-forward fold manifest is required for promotion mode")
        fold_summary = summarize_rule_strategy_fold_manifest(fold_manifest)
        promotion_state = build_rule_strategy_promotion_state(
            parent_adjusted_verification_status=(
                None
                if prediction_manifest.get("adjusted_verification_status") is None
                else str(prediction_manifest.get("adjusted_verification_status"))
            ),
            parent_adjusted_verification_reason=(
                None
                if prediction_manifest.get("adjusted_verification_reason") is None
                else str(prediction_manifest.get("adjusted_verification_reason"))
            ),
            classification_truth_status=(
                None
                if prediction_manifest.get("classification_truth_status") is None
                else str(prediction_manifest.get("classification_truth_status"))
            ),
            classification_registry_version=(
                None
                if prediction_manifest.get("classification_registry_version") is None
                else str(prediction_manifest.get("classification_registry_version"))
            ),
            classification_registry_mode=(
                None
                if prediction_manifest.get("classification_registry_mode") is None
                else str(prediction_manifest.get("classification_registry_mode"))
            ),
            classification_registry_hash=(
                None
                if prediction_manifest.get("classification_registry_hash") is None
                else str(prediction_manifest.get("classification_registry_hash"))
            ),
            fold_manifest={
                **fold_summary,
                "folds": fold_manifest,
            },
        )
        if prediction_manifest.get("promotion_readiness_status") != promotion_state["promotion_readiness_status"]:
            raise ValueError("prediction artifact promotion readiness status does not satisfy simulation spec")
        if prediction_manifest.get("promotion_blockers") != promotion_state["promotion_blockers"]:
            raise ValueError("prediction artifact promotion blockers do not satisfy simulation spec")
        if prediction_manifest.get("benchmark_actionability_status") != promotion_state["benchmark_actionability_status"]:
            raise ValueError("prediction artifact benchmark actionability status does not satisfy simulation spec")
        if prediction_manifest.get("benchmark_actionability_reason") != promotion_state["benchmark_actionability_reason"]:
            raise ValueError("prediction artifact benchmark actionability reason does not satisfy simulation spec")
        if prediction_manifest.get("promotion_readiness_status") != "ready":
            raise ValueError("prediction artifact promotion readiness status does not satisfy simulation spec")
        if prediction_manifest.get("benchmark_actionability_status") != "ready":
            raise ValueError("prediction artifact benchmark actionability status does not satisfy simulation spec")
        stored_fold_manifest_hash = prediction_manifest.get("walk_forward_fold_manifest_content_hash")
        if stored_fold_manifest_hash != build_rule_strategy_fold_manifest_content_hash(
            {
                "decision_clock": prediction_manifest.get("decision_clock"),
                "action_timing_policy": simulation_spec.payload["action_timing_policy"],
                "benchmark_symbol": prediction_manifest.get("benchmark_symbol"),
                "rule_strategy_variant": manifest_strategy_variant,
                "train_month_count": 36,
                "test_month_count": 12,
                "step_month_count": 1,
                "candidate_fold_count": fold_summary["candidate_fold_count"],
                "realized_fold_count": fold_summary["realized_fold_count"],
                "first_realized_fold_id": fold_summary["first_realized_fold_id"],
                "benchmark_actionability_status": fold_summary["benchmark_actionability_status"],
                "benchmark_actionability_reason": fold_summary["benchmark_actionability_reason"],
                "promotion_blockers": fold_summary["promotion_blockers"],
                "promotion_readiness_status": fold_summary["promotion_readiness_status"],
                "folds": fold_manifest,
            }
        ):
            raise ValueError("prediction artifact walk-forward fold manifest hash does not satisfy simulation spec")
    expected_regime_gate_semantics = simulation_spec.payload.get("accepted_regime_gate_semantics")
    if expected_regime_gate_semantics is not None and prediction_manifest.get("regime_gate_semantics") != expected_regime_gate_semantics:
        raise ValueError("prediction artifact regime gate semantics do not satisfy simulation spec")
    expected_gate_benchmark_symbol = simulation_spec.payload.get("accepted_gate_benchmark_symbol")
    if expected_gate_benchmark_symbol is not None and prediction_manifest.get("gate_benchmark_symbol") != expected_gate_benchmark_symbol:
        raise ValueError("prediction artifact gate benchmark symbol does not satisfy simulation spec")
    expected_gate_rule = simulation_spec.payload.get("accepted_gate_rule")
    if expected_gate_rule is not None and prediction_manifest.get("gate_rule") != expected_gate_rule:
        raise ValueError("prediction artifact gate rule does not satisfy simulation spec")
    expected_turnover_policy_family = simulation_spec.payload.get("accepted_turnover_policy_family")
    if prediction_manifest.get("turnover_policy_family") != expected_turnover_policy_family:
        raise ValueError("prediction artifact turnover policy family does not satisfy simulation spec")
    expected_entry_rank_threshold = simulation_spec.payload.get("accepted_entry_rank_threshold")
    if prediction_manifest.get("entry_rank_threshold") != expected_entry_rank_threshold:
        raise ValueError("prediction artifact entry rank threshold does not satisfy simulation spec")
    expected_exit_rank_threshold = simulation_spec.payload.get("accepted_exit_rank_threshold")
    if prediction_manifest.get("exit_rank_threshold") != expected_exit_rank_threshold:
        raise ValueError("prediction artifact exit rank threshold does not satisfy simulation spec")


def _select_prediction_rows(input_rows, selector: dict[str, object]):
    selected_fold_ids = set(selector["fold_ids"])
    selected_split_names = set(selector["split_names"])
    fold_selection_mode = str(selector.get("fold_selection_mode", "explicit"))
    selected_rows = []
    excluded: dict[str, int] = {}
    for row in input_rows:
        fold_allowed = row.fold_id in selected_fold_ids if selected_fold_ids else fold_selection_mode == "all_realized_folds"
        if not fold_allowed or row.split_name not in selected_split_names:
            excluded["selector_mismatch"] = excluded.get("selector_mismatch", 0) + 1
            continue
        if row.prediction_available_ts is None:
            raise ValueError("selected prediction row required for action replay has null prediction_available_ts")
        selected_rows.append(row)
    selected_rows.sort(key=lambda row: (row.decision_ts, row.ticker, row.observation_id))
    return selected_rows, excluded


def _count_by_fold_and_split(rows) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    for row in rows:
        counts.setdefault(row.fold_id, {})
        counts[row.fold_id][row.split_name] = counts[row.fold_id].get(row.split_name, 0) + 1
    return counts


def _build_run_payloads(*, selected_rows, replay_rows: list[dict[str, Any]], initial_capital: float) -> dict[str, object]:
    replay_by_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in replay_rows:
        replay_by_key[(row["ticker"], row["timeframe"])].append(row)
    for key in replay_by_key:
        replay_by_key[key].sort(key=lambda row: row["ts"])

    decision_payloads: list[dict[str, object]] = []
    order_payloads: list[dict[str, object]] = []
    fill_payloads: list[dict[str, object]] = []
    trade_payloads: list[dict[str, object]] = []
    position_payloads: list[dict[str, object]] = []
    portfolio_payloads: list[dict[str, object]] = []
    cash_balance = initial_capital
    active_position: dict[str, object] | None = None

    for row_index, prediction_row in enumerate(selected_rows, start=1):
        if float(prediction_row.pred__forward_return_5) <= 0.0 or active_position is not None:
            continue
        replay_partition = replay_by_key[(prediction_row.ticker, prediction_row.timeframe)]
        next_bar = _find_next_bar(replay_partition, prediction_row.prediction_available_ts)
        if next_bar is None:
            raise ValueError("missing replay bar for next-bar-open fill")
        decision_id = f"dec_{row_index:06d}"
        order_id = f"ord_{row_index:06d}"
        fill_id = f"fill_{row_index:06d}"
        trade_id = f"trade_{row_index:06d}"
        quantity = cash_balance / float(next_bar["open"])
        fill_price = float(next_bar["open"])
        quantity_text = canonicalize_simulation_float(quantity)
        fill_price_text = canonicalize_simulation_float(fill_price)
        quantity = float(quantity_text)
        fill_price = float(fill_price_text)
        fill_notional = quantity * fill_price
        fill_notional_text = canonicalize_simulation_float(fill_notional)
        decision_payloads.append(
            {
                "decision_id": decision_id,
                "origin_type": "prediction_row",
                "origin_observation_id": prediction_row.observation_id,
                "origin_fold_id": prediction_row.fold_id,
                "origin_split_name": prediction_row.split_name,
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "decision_ts": prediction_row.prediction_available_ts,
                "first_actionable_ts": next_bar["ts"],
                "intended_side": "buy",
                "intended_quantity": quantity_text,
                "suppression_reason": None,
            }
        )
        order_payloads.append(
            {
                "order_id": order_id,
                "decision_id": decision_id,
                "origin_type": "prediction_row",
                "origin_observation_id": prediction_row.observation_id,
                "origin_fold_id": prediction_row.fold_id,
                "origin_split_name": prediction_row.split_name,
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "order_ts": next_bar["ts"],
                "side": "buy",
                "order_quantity": quantity_text,
            }
        )
        fill_payloads.append(
            {
                "fill_id": fill_id,
                "order_id": order_id,
                "decision_id": decision_id,
                "origin_type": "prediction_row",
                "origin_observation_id": prediction_row.observation_id,
                "origin_fold_id": prediction_row.fold_id,
                "origin_split_name": prediction_row.split_name,
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "fill_ts": next_bar["ts"],
                "side": "buy",
                "fill_price": fill_price_text,
                "fill_quantity": quantity_text,
                "fill_notional": fill_notional_text,
            }
        )
        trade_payloads.append(
            {
                "trade_id": trade_id,
                "fill_id": fill_id,
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "trade_ts": next_bar["ts"],
                "side": "buy",
                "price": fill_price_text,
                "quantity": quantity_text,
                "notional": fill_notional_text,
            }
        )
        cash_balance = 0.0
        market_price = float(next_bar["close"])
        position_value = quantity * market_price
        equity = position_value
        position_payloads.append(
            {
                "event_ts": next_bar["ts"],
                "ticker": prediction_row.ticker,
                "timeframe": prediction_row.timeframe,
                "quantity": canonicalize_simulation_float(quantity),
                "market_price": canonicalize_simulation_float(market_price),
                "position_value": canonicalize_simulation_float(position_value),
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "equity": canonicalize_simulation_float(equity),
            }
        )
        portfolio_payloads.append(
            {
                "event_ts": next_bar["ts"],
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "position_value": canonicalize_simulation_float(position_value),
                "equity": canonicalize_simulation_float(equity),
            }
        )
        active_position = {
            "ticker": prediction_row.ticker,
            "timeframe": prediction_row.timeframe,
            "quantity": quantity,
        }

    if active_position is not None:
        replay_partition = replay_by_key[(active_position["ticker"], active_position["timeframe"])]
        last_bar = replay_partition[-1]
        row_index = len(decision_payloads) + 1
        decision_id = f"dec_{row_index:06d}"
        order_id = f"ord_{row_index:06d}"
        fill_id = f"fill_{row_index:06d}"
        trade_id = f"trade_{row_index:06d}"
        quantity = float(active_position["quantity"])
        fill_price = float(last_bar["close"])
        quantity_text = canonicalize_simulation_float(quantity)
        fill_price_text = canonicalize_simulation_float(fill_price)
        quantity = float(quantity_text)
        fill_price = float(fill_price_text)
        fill_notional = quantity * fill_price
        fill_notional_text = canonicalize_simulation_float(fill_notional)
        decision_payloads.append(
            {
                "decision_id": decision_id,
                "origin_type": "lifecycle_policy",
                "origin_observation_id": None,
                "origin_fold_id": None,
                "origin_split_name": None,
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "decision_ts": last_bar["ts"],
                "first_actionable_ts": last_bar["ts"],
                "intended_side": "sell",
                "intended_quantity": quantity_text,
                "suppression_reason": None,
            }
        )
        order_payloads.append(
            {
                "order_id": order_id,
                "decision_id": decision_id,
                "origin_type": "lifecycle_policy",
                "origin_observation_id": None,
                "origin_fold_id": None,
                "origin_split_name": None,
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "order_ts": last_bar["ts"],
                "side": "sell",
                "order_quantity": quantity_text,
            }
        )
        fill_payloads.append(
            {
                "fill_id": fill_id,
                "order_id": order_id,
                "decision_id": decision_id,
                "origin_type": "lifecycle_policy",
                "origin_observation_id": None,
                "origin_fold_id": None,
                "origin_split_name": None,
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "fill_ts": last_bar["ts"],
                "side": "sell",
                "fill_price": fill_price_text,
                "fill_quantity": quantity_text,
                "fill_notional": fill_notional_text,
            }
        )
        trade_payloads.append(
            {
                "trade_id": trade_id,
                "fill_id": fill_id,
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "trade_ts": last_bar["ts"],
                "side": "sell",
                "price": fill_price_text,
                "quantity": quantity_text,
                "notional": fill_notional_text,
            }
        )
        cash_balance = fill_notional
        position_payloads.append(
            {
                "event_ts": last_bar["ts"],
                "ticker": active_position["ticker"],
                "timeframe": active_position["timeframe"],
                "quantity": canonicalize_simulation_float(0.0),
                "market_price": canonicalize_simulation_float(fill_price),
                "position_value": canonicalize_simulation_float(0.0),
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "equity": canonicalize_simulation_float(cash_balance),
            }
        )
        portfolio_payloads.append(
            {
                "event_ts": last_bar["ts"],
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "position_value": canonicalize_simulation_float(0.0),
                "equity": canonicalize_simulation_float(cash_balance),
            }
        )

    ending_equity = float(portfolio_payloads[-1]["equity"]) if portfolio_payloads else initial_capital
    total_return = (ending_equity / initial_capital) - 1.0 if initial_capital else 0.0
    summary_metrics_payload = [
        {"metric_name": "ending_equity", "metric_value": canonicalize_simulation_float(ending_equity)},
        {"metric_name": "total_return", "metric_value": canonicalize_simulation_float(total_return)},
    ]
    return {
        "decision_payloads": decision_payloads,
        "order_payloads": order_payloads,
        "fill_payloads": fill_payloads,
        "trade_payloads": trade_payloads,
        "position_payloads": position_payloads,
        "portfolio_payloads": portfolio_payloads,
        "summary_metrics_payload": summary_metrics_payload,
        "portfolio_start_ts": "" if not portfolio_payloads else str(portfolio_payloads[0]["event_ts"]),
        "portfolio_end_ts": "" if not portfolio_payloads else str(portfolio_payloads[-1]["event_ts"]),
    }


def _build_ranked_basket_run_payloads(
    *,
    selected_rows,
    replay_rows: list[dict[str, Any]],
    initial_capital: float,
    basket_target_count: int,
    benchmark_symbol: str,
    fold_handling_mode: str,
    strategy_variant: str,
    ml_strategy_variant: str | None,
    ranking_column: str,
    regime_gate_column: str | None,
    gate_off_behavior: str | None,
    turnover_policy_family: str,
    entry_rank_threshold: int | None,
    exit_rank_threshold: int | None,
) -> dict[str, object]:
    replay_by_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    trading_ts_values = sorted({str(row["ts"]) for row in replay_rows})
    for row in replay_rows:
        replay_by_key[(str(row["ticker"]), str(row["timeframe"]))].append(row)
    for key in replay_by_key:
        replay_by_key[key].sort(key=lambda row: str(row["ts"]))

    rows_by_fold: dict[str, list[Any]] = defaultdict(list)
    for row in selected_rows:
        rows_by_fold[str(row.fold_id)].append(row)
    for fold_rows in rows_by_fold.values():
        fold_rows.sort(key=lambda row: (str(row.decision_ts), str(row.ticker), str(row.observation_id)))

    all_decisions: list[dict[str, object]] = []
    all_orders: list[dict[str, object]] = []
    all_fills: list[dict[str, object]] = []
    all_trades: list[dict[str, object]] = []
    all_positions: list[dict[str, object]] = []
    all_portfolios: list[dict[str, object]] = []
    fold_metric_rows: list[dict[str, object]] = []
    portfolio_start_ts: str | None = None
    portfolio_end_ts: str | None = None

    ordered_fold_ids = (
        sorted(rows_by_fold)
        if fold_handling_mode == "independent_by_fold"
        else ["fold_000"]
    )
    if fold_handling_mode != "independent_by_fold":
        rows_by_fold = {"fold_000": selected_rows}

    for fold_id in ordered_fold_ids:
        fold_payload = _build_single_fold_ranked_basket_payloads(
            fold_id=fold_id,
            selected_rows=rows_by_fold.get(fold_id, []),
            replay_by_key=replay_by_key,
            trading_ts_values=trading_ts_values,
            initial_capital=initial_capital,
            basket_target_count=basket_target_count,
            benchmark_symbol=benchmark_symbol,
            row_offset=len(all_decisions),
            strategy_variant=strategy_variant,
            ml_strategy_variant=ml_strategy_variant,
            ranking_column=ranking_column,
            regime_gate_column=regime_gate_column,
            gate_off_behavior=gate_off_behavior,
            turnover_policy_family=turnover_policy_family,
            entry_rank_threshold=entry_rank_threshold,
            exit_rank_threshold=exit_rank_threshold,
        )
        all_decisions.extend(fold_payload["decision_payloads"])
        all_orders.extend(fold_payload["order_payloads"])
        all_fills.extend(fold_payload["fill_payloads"])
        all_trades.extend(fold_payload["trade_payloads"])
        all_positions.extend(fold_payload["position_payloads"])
        all_portfolios.extend(fold_payload["portfolio_payloads"])
        portfolio_start_ts = fold_payload["portfolio_start_ts"] if portfolio_start_ts is None else min(portfolio_start_ts, fold_payload["portfolio_start_ts"] or portfolio_start_ts)
        portfolio_end_ts = fold_payload["portfolio_end_ts"] if portfolio_end_ts is None else max(portfolio_end_ts, fold_payload["portfolio_end_ts"] or portfolio_end_ts)
        fold_metric_rows.append(
            {
                "metric_name": f"fold:{fold_id}:ending_equity",
                "metric_value": canonicalize_simulation_float(fold_payload["ending_equity"]),
            }
        )
        fold_metric_rows.append(
            {
                "metric_name": f"fold:{fold_id}:total_return",
                "metric_value": canonicalize_simulation_float(fold_payload["total_return"]),
            }
        )
        fold_metric_rows.append(
            {
                "metric_name": f"fold:{fold_id}:benchmark_ending_equity",
                "metric_value": canonicalize_simulation_float(fold_payload["benchmark_ending_equity"]),
            }
        )
        fold_metric_rows.append(
            {
                "metric_name": f"fold:{fold_id}:benchmark_total_return",
                "metric_value": canonicalize_simulation_float(fold_payload["benchmark_total_return"]),
            }
        )
        fold_metric_rows.append(
            {
                "metric_name": f"fold:{fold_id}:excess_return_vs_benchmark",
                "metric_value": canonicalize_simulation_float(
                    fold_payload["total_return"] - fold_payload["benchmark_total_return"]
                ),
            }
        )

    if not fold_metric_rows:
        fold_count = 0
        ending_equity = initial_capital
        total_return = 0.0
        benchmark_ending_equity = initial_capital
        benchmark_total_return = 0.0
    else:
        fold_count = len({
            str(row["metric_name"]).split(":")[1]
            for row in fold_metric_rows
            if str(row["metric_name"]).startswith("fold:")
        })
        ending_equity = _mean_fold_metric(fold_metric_rows, "ending_equity")
        total_return = _mean_fold_metric(fold_metric_rows, "total_return")
        benchmark_ending_equity = _mean_fold_metric(fold_metric_rows, "benchmark_ending_equity")
        benchmark_total_return = _mean_fold_metric(fold_metric_rows, "benchmark_total_return")
    summary_metrics_payload = [
        {"metric_name": "ending_equity", "metric_value": canonicalize_simulation_float(ending_equity)},
        {"metric_name": "total_return", "metric_value": canonicalize_simulation_float(total_return)},
        {
            "metric_name": "benchmark_ending_equity",
            "metric_value": canonicalize_simulation_float(benchmark_ending_equity),
        },
        {
            "metric_name": "benchmark_total_return",
            "metric_value": canonicalize_simulation_float(benchmark_total_return),
        },
        {
            "metric_name": "excess_return_vs_benchmark",
            "metric_value": canonicalize_simulation_float(total_return - benchmark_total_return),
        },
        {
            "metric_name": "realized_fold_count",
            "metric_value": canonicalize_simulation_float(float(fold_count)),
        },
        *fold_metric_rows,
    ]
    return {
        "decision_payloads": all_decisions,
        "order_payloads": all_orders,
        "fill_payloads": all_fills,
        "trade_payloads": all_trades,
        "position_payloads": all_positions,
        "portfolio_payloads": all_portfolios,
        "summary_metrics_payload": summary_metrics_payload,
        "portfolio_start_ts": "" if portfolio_start_ts is None else portfolio_start_ts,
        "portfolio_end_ts": "" if portfolio_end_ts is None else portfolio_end_ts,
    }


def _build_single_fold_ranked_basket_payloads(
    *,
    fold_id: str,
    selected_rows,
    replay_by_key: dict[tuple[str, str], list[dict[str, Any]]],
    trading_ts_values: list[str],
    initial_capital: float,
    basket_target_count: int,
    benchmark_symbol: str,
    row_offset: int,
    strategy_variant: str,
    ml_strategy_variant: str | None,
    ranking_column: str,
    regime_gate_column: str | None,
    gate_off_behavior: str | None,
    turnover_policy_family: str,
    entry_rank_threshold: int | None,
    exit_rank_threshold: int | None,
) -> dict[str, object]:
    rows_by_decision_ts: dict[str, list[Any]] = defaultdict(list)
    for row in selected_rows:
        rows_by_decision_ts[str(row.decision_ts)].append(row)
    for decision_rows in rows_by_decision_ts.values():
        decision_rows.sort(
            key=lambda row: (
                float("-inf") if getattr(row, ranking_column, None) is None else -float(getattr(row, ranking_column)),
                row.ticker,
                row.observation_id,
            )
        )

    cash_balance = initial_capital
    holdings: dict[tuple[str, str], float] = {}
    decision_payloads: list[dict[str, object]] = []
    order_payloads: list[dict[str, object]] = []
    fill_payloads: list[dict[str, object]] = []
    trade_payloads: list[dict[str, object]] = []
    position_payloads: list[dict[str, object]] = []
    portfolio_payloads: list[dict[str, object]] = []
    row_index = row_offset

    for decision_ts in sorted(rows_by_decision_ts):
        action_ts = _find_next_ts(trading_ts_values, decision_ts)
        if action_ts is None:
            continue
        ranked_rows = rows_by_decision_ts[decision_ts]
        if regime_gate_column is not None:
            gate_values = {
                int(getattr(row, regime_gate_column))
                for row in ranked_rows
                if getattr(row, regime_gate_column) is not None
            }
            if len(gate_values) != 1:
                raise ValueError("ranked-basket simulation requires a consistent regime gate per decision_ts")
            gate_value = gate_values.pop()
        else:
            gate_value = 1
        selection = resolve_ranked_basket_selection(
            ranked_rows=ranked_rows,
            prior_selected_keys=set(holdings),
            basket_target_count=basket_target_count,
            turnover_policy_family=turnover_policy_family,
            entry_rank_threshold=entry_rank_threshold,
            exit_rank_threshold=exit_rank_threshold,
            gate_value=gate_value,
            gate_off_behavior=gate_off_behavior,
            ranking_column=ranking_column,
        )
        target_keys = {
            (row.ticker, row.timeframe): row
            for row in selection.selected_rows
        }
        action_open_by_key = {}
        action_close_by_key = {}
        for key in set(holdings) | set(target_keys):
            bar = _find_bar_at_ts(replay_by_key.get(key, []), action_ts)
            if bar is None:
                raise ValueError("missing replay bar for ranked-basket action timestamp")
            action_open_by_key[key] = float(bar["open"])
            action_close_by_key[key] = float(bar["close"])

        equity_at_open = cash_balance + sum(
            quantity * action_open_by_key[key]
            for key, quantity in holdings.items()
        )
        target_value_per_name = 0.0 if not target_keys else equity_at_open / len(target_keys)

        def _append_trade(
            *,
            key: tuple[str, str],
            decision_ts_value: str,
            action_ts_value: str,
            side: str,
            quantity_delta: float,
            origin_row,
            origin_type: str,
        ) -> None:
            nonlocal row_index, cash_balance
            row_index += 1
            decision_id = f"dec_{row_index:06d}"
            order_id = f"ord_{row_index:06d}"
            fill_id = f"fill_{row_index:06d}"
            trade_id = f"trade_{row_index:06d}"
            fill_price = action_open_by_key[key]
            quantity_text = canonicalize_simulation_float(abs(quantity_delta))
            fill_price_text = canonicalize_simulation_float(fill_price)
            fill_notional = abs(quantity_delta) * fill_price
            fill_notional_text = canonicalize_simulation_float(fill_notional)
            decision_payloads.append(
                {
                    "decision_id": decision_id,
                    "origin_type": origin_type,
                    "origin_observation_id": None if origin_row is None else origin_row.observation_id,
                    "origin_fold_id": fold_id if origin_row is None else origin_row.fold_id,
                    "origin_split_name": None if origin_row is None else origin_row.split_name,
                    "ticker": key[0],
                    "timeframe": key[1],
                    "decision_ts": decision_ts_value,
                    "first_actionable_ts": action_ts_value,
                    "intended_side": side,
                    "intended_quantity": quantity_text,
                    "suppression_reason": None,
                }
            )
            order_payloads.append(
                {
                    "order_id": order_id,
                    "decision_id": decision_id,
                    "origin_type": origin_type,
                    "origin_observation_id": None if origin_row is None else origin_row.observation_id,
                    "origin_fold_id": fold_id if origin_row is None else origin_row.fold_id,
                    "origin_split_name": None if origin_row is None else origin_row.split_name,
                    "ticker": key[0],
                    "timeframe": key[1],
                    "order_ts": action_ts_value,
                    "side": side,
                    "order_quantity": quantity_text,
                }
            )
            fill_payloads.append(
                {
                    "fill_id": fill_id,
                    "order_id": order_id,
                    "decision_id": decision_id,
                    "origin_type": origin_type,
                    "origin_observation_id": None if origin_row is None else origin_row.observation_id,
                    "origin_fold_id": fold_id if origin_row is None else origin_row.fold_id,
                    "origin_split_name": None if origin_row is None else origin_row.split_name,
                    "ticker": key[0],
                    "timeframe": key[1],
                    "fill_ts": action_ts_value,
                    "side": side,
                    "fill_price": fill_price_text,
                    "fill_quantity": quantity_text,
                    "fill_notional": fill_notional_text,
                }
            )
            trade_payloads.append(
                {
                    "trade_id": trade_id,
                    "fill_id": fill_id,
                    "ticker": key[0],
                    "timeframe": key[1],
                    "trade_ts": action_ts_value,
                    "side": side,
                    "price": fill_price_text,
                    "quantity": quantity_text,
                    "notional": fill_notional_text,
                }
            )
            if side == "sell":
                cash_balance += fill_notional
            else:
                cash_balance -= fill_notional

        pre_decision_count = len(decision_payloads)
        for key in sorted(set(holdings) - set(target_keys)):
            current_quantity = holdings.get(key, 0.0)
            if current_quantity > 0:
                _append_trade(
                    key=key,
                    decision_ts_value=decision_ts,
                    action_ts_value=action_ts,
                    side="sell",
                    quantity_delta=current_quantity,
                    origin_row=None,
                    origin_type="rebalance_policy",
                )
                holdings.pop(key, None)

        for key in sorted(set(holdings) & set(target_keys)):
            current_quantity = holdings.get(key, 0.0)
            target_quantity = target_value_per_name / action_open_by_key[key]
            delta = target_quantity - current_quantity
            origin_row = target_keys[key]
            if delta < -1e-12:
                _append_trade(
                    key=key,
                    decision_ts_value=decision_ts,
                    action_ts_value=action_ts,
                    side="sell",
                    quantity_delta=abs(delta),
                    origin_row=origin_row,
                    origin_type="prediction_row",
                )
            elif delta > 1e-12:
                _append_trade(
                    key=key,
                    decision_ts_value=decision_ts,
                    action_ts_value=action_ts,
                    side="buy",
                    quantity_delta=delta,
                    origin_row=origin_row,
                    origin_type="prediction_row",
                )
            holdings[key] = target_quantity

        for key in sorted(set(target_keys) - set(holdings)):
            target_quantity = target_value_per_name / action_open_by_key[key]
            if target_quantity <= 0:
                continue
            origin_row = target_keys[key]
            _append_trade(
                key=key,
                decision_ts_value=decision_ts,
                action_ts_value=action_ts,
                side="buy",
                quantity_delta=target_quantity,
                origin_row=origin_row,
                origin_type="prediction_row",
            )
            holdings[key] = target_quantity

        holdings = {key: quantity for key, quantity in holdings.items() if quantity > 1e-12}
        if len(decision_payloads) == pre_decision_count and regime_gate_column is not None and gate_value == 0:
            row_index += 1
            decision_payloads.append(
                {
                    "decision_id": f"dec_{row_index:06d}",
                    "origin_type": "regime_gate_policy",
                    "origin_observation_id": None,
                    "origin_fold_id": fold_id,
                    "origin_split_name": "test",
                    "ticker": benchmark_symbol,
                    "timeframe": "1d",
                    "decision_ts": decision_ts,
                    "first_actionable_ts": action_ts,
                    "intended_side": "hold_cash",
                    "intended_quantity": canonicalize_simulation_float(0.0),
                    "suppression_reason": "regime_gate_off",
                }
            )
        elif len(decision_payloads) == pre_decision_count and not target_keys:
            row_index += 1
            decision_payloads.append(
                {
                    "decision_id": f"dec_{row_index:06d}",
                    "origin_type": "selection_policy",
                    "origin_observation_id": None,
                    "origin_fold_id": fold_id,
                    "origin_split_name": "test",
                    "ticker": benchmark_symbol,
                    "timeframe": "1d",
                    "decision_ts": decision_ts,
                    "first_actionable_ts": action_ts,
                    "intended_side": "hold_cash",
                    "intended_quantity": canonicalize_simulation_float(0.0),
                    "suppression_reason": "no_selected_names",
                }
            )
        position_value = 0.0
        equity = cash_balance
        for key in sorted(holdings):
            quantity = holdings[key]
            market_price = action_close_by_key[key]
            current_position_value = quantity * market_price
            position_value += current_position_value
            equity += current_position_value
            position_payloads.append(
                {
                    "event_ts": action_ts,
                    "ticker": key[0],
                    "timeframe": key[1],
                    "quantity": canonicalize_simulation_float(quantity),
                    "market_price": canonicalize_simulation_float(market_price),
                    "position_value": canonicalize_simulation_float(current_position_value),
                    "cash_balance": canonicalize_simulation_float(cash_balance),
                    "equity": canonicalize_simulation_float(equity),
                }
            )
        portfolio_payloads.append(
            {
                "event_ts": action_ts,
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "position_value": canonicalize_simulation_float(position_value),
                "equity": canonicalize_simulation_float(equity),
            }
        )

    if holdings:
        last_ts = trading_ts_values[-1]
        for key in sorted(holdings):
            bar = _find_bar_at_ts(replay_by_key.get(key, []), last_ts)
            if bar is None:
                raise ValueError("missing final close bar for ranked-basket liquidation")
            row_index += 1
            decision_id = f"dec_{row_index:06d}"
            order_id = f"ord_{row_index:06d}"
            fill_id = f"fill_{row_index:06d}"
            trade_id = f"trade_{row_index:06d}"
            quantity = holdings[key]
            fill_price = float(bar["close"])
            quantity_text = canonicalize_simulation_float(quantity)
            fill_price_text = canonicalize_simulation_float(fill_price)
            fill_notional = quantity * fill_price
            fill_notional_text = canonicalize_simulation_float(fill_notional)
            decision_payloads.append(
                {
                    "decision_id": decision_id,
                    "origin_type": "lifecycle_policy",
                    "origin_observation_id": None,
                    "origin_fold_id": fold_id,
                    "origin_split_name": None,
                    "ticker": key[0],
                    "timeframe": key[1],
                    "decision_ts": last_ts,
                    "first_actionable_ts": last_ts,
                    "intended_side": "sell",
                    "intended_quantity": quantity_text,
                    "suppression_reason": None,
                }
            )
            order_payloads.append(
                {
                    "order_id": order_id,
                    "decision_id": decision_id,
                    "origin_type": "lifecycle_policy",
                    "origin_observation_id": None,
                    "origin_fold_id": fold_id,
                    "origin_split_name": None,
                    "ticker": key[0],
                    "timeframe": key[1],
                    "order_ts": last_ts,
                    "side": "sell",
                    "order_quantity": quantity_text,
                }
            )
            fill_payloads.append(
                {
                    "fill_id": fill_id,
                    "order_id": order_id,
                    "decision_id": decision_id,
                    "origin_type": "lifecycle_policy",
                    "origin_observation_id": None,
                    "origin_fold_id": fold_id,
                    "origin_split_name": None,
                    "ticker": key[0],
                    "timeframe": key[1],
                    "fill_ts": last_ts,
                    "side": "sell",
                    "fill_price": fill_price_text,
                    "fill_quantity": quantity_text,
                    "fill_notional": fill_notional_text,
                }
            )
            trade_payloads.append(
                {
                    "trade_id": trade_id,
                    "fill_id": fill_id,
                    "ticker": key[0],
                    "timeframe": key[1],
                    "trade_ts": last_ts,
                    "side": "sell",
                    "price": fill_price_text,
                    "quantity": quantity_text,
                    "notional": fill_notional_text,
                }
            )
            cash_balance += fill_notional
        holdings = {}
        portfolio_payloads.append(
            {
                "event_ts": last_ts,
                "cash_balance": canonicalize_simulation_float(cash_balance),
                "position_value": canonicalize_simulation_float(0.0),
                "equity": canonicalize_simulation_float(cash_balance),
            }
        )

    ending_equity = initial_capital if not portfolio_payloads else float(portfolio_payloads[-1]["equity"])
    total_return = (ending_equity / initial_capital) - 1.0 if initial_capital else 0.0
    benchmark_ending_equity, benchmark_total_return = _compute_benchmark_performance(
        replay_by_key=replay_by_key,
        benchmark_symbol=benchmark_symbol,
        initial_capital=initial_capital,
        portfolio_payloads=portfolio_payloads,
    )
    return {
        "decision_payloads": decision_payloads,
        "order_payloads": order_payloads,
        "fill_payloads": fill_payloads,
        "trade_payloads": trade_payloads,
        "position_payloads": position_payloads,
        "portfolio_payloads": portfolio_payloads,
        "portfolio_start_ts": "" if not portfolio_payloads else str(portfolio_payloads[0]["event_ts"]),
        "portfolio_end_ts": "" if not portfolio_payloads else str(portfolio_payloads[-1]["event_ts"]),
        "ending_equity": ending_equity,
        "total_return": total_return,
        "benchmark_ending_equity": benchmark_ending_equity,
        "benchmark_total_return": benchmark_total_return,
    }


def _find_next_bar(replay_partition: list[dict[str, Any]], decision_ts: str) -> dict[str, Any] | None:
    for row in replay_partition:
        if row["ts"] > decision_ts:
            return row
    return None


def _find_next_ts(trading_ts_values: list[str], decision_ts: str) -> str | None:
    index = bisect_right(trading_ts_values, decision_ts)
    if index >= len(trading_ts_values):
        return None
    return trading_ts_values[index]


def _find_bar_at_ts(replay_partition: list[dict[str, Any]], ts: str) -> dict[str, Any] | None:
    for row in replay_partition:
        if row["ts"] == ts:
            return row
    return None


def _mean_fold_metric(rows: list[dict[str, object]], metric_name: str) -> float:
    values = [
        float(row["metric_value"])
        for row in rows
        if str(row["metric_name"]).endswith(f":{metric_name}")
    ]
    return 0.0 if not values else sum(values) / len(values)


def _compute_benchmark_performance(
    *,
    replay_by_key: dict[tuple[str, str], list[dict[str, Any]]],
    benchmark_symbol: str,
    initial_capital: float,
    portfolio_payloads: list[dict[str, object]],
) -> tuple[float, float]:
    if not portfolio_payloads:
        return initial_capital, 0.0
    benchmark_key = (benchmark_symbol, "1d")
    replay_partition = replay_by_key.get(benchmark_key)
    if not replay_partition:
        raise ValueError("benchmark_missing_decision_bar")
    start_ts = str(portfolio_payloads[0]["event_ts"])
    end_ts = str(portfolio_payloads[-1]["event_ts"])
    start_bar = _find_bar_at_ts(replay_partition, start_ts)
    end_bar = _find_bar_at_ts(replay_partition, end_ts)
    if start_bar is None or end_bar is None:
        raise ValueError("benchmark_missing_next_action_bar")
    entry_price = float(start_bar["open"])
    end_price = float(end_bar["close"])
    if entry_price <= 0:
        raise ValueError("benchmark entry price must be positive")
    quantity = initial_capital / entry_price
    ending_equity = quantity * end_price
    total_return = (ending_equity / initial_capital) - 1.0 if initial_capital else 0.0
    return ending_equity, total_return


def _persist_simulation_run(conn, manifest: dict[str, object]) -> None:
    conn.execute(
        """
        INSERT INTO simulation_runs (
            simulation_run_id, prediction_artifact_id, prediction_run_id, model_artifact_id, training_run_id,
            dataset_build_id, simulation_spec_id, simulation_spec_version, canonical_bar_set_id, market_data_parent_id,
            input_row_selector_json, fold_handling_mode, capital_reset_policy, prediction_column_list_json,
            prediction_source_family, score_semantics, action_timing_policy, decision_rule_family, sizing_policy_json, order_model, fill_model, fee_model,
            slippage_model, mark_price_policy, missing_market_data_policy, determinism_mode,
            portfolio_base_currency, initial_capital, leverage_policy, shorting_policy, row_count_input,
            row_count_selected, row_count_selected_by_fold_and_split_json, excluded_row_count_total,
            excluded_row_count_by_reason_json, decision_count_total, order_count_total, rejected_order_count_total,
            fill_count_total, trade_count_total, benchmark_symbol, basket_target_count, price_basis_truth,
            temporal_evaluation_mode, portfolio_start_ts, portfolio_end_ts, content_hash, code_version,
            environment_reference, run_started_at, run_completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            manifest["simulation_run_id"],
            manifest["prediction_artifact_id"],
            manifest["prediction_run_id"],
            manifest["model_artifact_id"],
            manifest["training_run_id"],
            manifest["dataset_build_id"],
            manifest["simulation_spec_id"],
            manifest["simulation_spec_version"],
            manifest["canonical_bar_set_id"],
            manifest["market_data_parent_id"],
            json.dumps(manifest["input_row_selector"], sort_keys=True),
            manifest["fold_handling_mode"],
            manifest["capital_reset_policy"],
            json.dumps(manifest["prediction_column_list"], sort_keys=True),
            manifest["prediction_source_family"],
            manifest["score_semantics"],
            manifest["action_timing_policy"],
            manifest["decision_rule_family"],
            json.dumps(manifest["sizing_policy"], sort_keys=True),
            manifest["order_model"],
            manifest["fill_model"],
            manifest["fee_model"],
            manifest["slippage_model"],
            manifest["mark_price_policy"],
            manifest["missing_market_data_policy"],
            manifest["determinism_mode"],
            manifest["portfolio_base_currency"],
            float(manifest["initial_capital"]),
            manifest["leverage_policy"],
            manifest["shorting_policy"],
            manifest["row_count_input"],
            manifest["row_count_selected"],
            json.dumps(manifest["row_count_selected_by_fold_and_split"], sort_keys=True),
            manifest["excluded_row_count_total"],
            json.dumps(manifest["excluded_row_count_by_reason"], sort_keys=True),
            manifest["decision_count_total"],
            manifest["order_count_total"],
            manifest["rejected_order_count_total"],
            manifest["fill_count_total"],
            manifest["trade_count_total"],
            manifest["benchmark_symbol"],
            manifest["basket_target_count"],
            manifest["price_basis_truth"],
            manifest["temporal_evaluation_mode"],
            manifest["portfolio_start_ts"],
            manifest["portfolio_end_ts"],
            manifest["content_hash"],
            manifest["code_version"],
            manifest["environment_reference"],
            manifest["run_started_at"],
            manifest["run_completed_at"],
        ),
    )


def _persist_summary_metrics(conn, simulation_run_id: str, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            "INSERT INTO simulation_summary_metrics (simulation_run_id, metric_name, metric_value) VALUES (?, ?, ?)",
            (simulation_run_id, row["metric_name"], float(row["metric_value"])),
        )


def _persist_decision_rows(conn, simulation_run_id: str, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            """
            INSERT INTO simulation_decision_rows (
                simulation_run_id, decision_id, origin_type, origin_observation_id, origin_fold_id,
                origin_split_name, ticker, timeframe, decision_ts, first_actionable_ts,
                intended_side, intended_quantity, suppression_reason
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                simulation_run_id,
                row["decision_id"],
                row["origin_type"],
                row["origin_observation_id"],
                row["origin_fold_id"],
                row["origin_split_name"],
                row["ticker"],
                row["timeframe"],
                row["decision_ts"],
                row["first_actionable_ts"],
                row["intended_side"],
                float(row["intended_quantity"]),
                row["suppression_reason"],
            ),
        )


def _persist_fill_rows(conn, simulation_run_id: str, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            """
            INSERT INTO simulation_fill_rows (
                simulation_run_id, fill_id, order_id, decision_id, origin_type, origin_observation_id,
                origin_fold_id, origin_split_name, ticker, timeframe, fill_ts, side, fill_price,
                fill_quantity, fill_notional
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                simulation_run_id,
                row["fill_id"],
                row["order_id"],
                row["decision_id"],
                row["origin_type"],
                row["origin_observation_id"],
                row["origin_fold_id"],
                row["origin_split_name"],
                row["ticker"],
                row["timeframe"],
                row["fill_ts"],
                row["side"],
                float(row["fill_price"]),
                float(row["fill_quantity"]),
                float(row["fill_notional"]),
            ),
        )


def _persist_position_rows(conn, simulation_run_id: str, rows: list[dict[str, object]]) -> None:
    for row in rows:
        conn.execute(
            """
            INSERT INTO simulation_position_rows (
                simulation_run_id, event_ts, ticker, timeframe, quantity, market_price,
                position_value, cash_balance, equity
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                simulation_run_id,
                row["event_ts"],
                row["ticker"],
                row["timeframe"],
                float(row["quantity"]),
                float(row["market_price"]),
                float(row["position_value"]),
                float(row["cash_balance"]),
                float(row["equity"]),
            ),
        )


__all__ = ["run_simulation"]
