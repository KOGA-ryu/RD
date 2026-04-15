from __future__ import annotations

from dataclasses import asdict

from app.market_data.artifacts import get_market_data_parent_manifest_by_id
from app.predictions.artifacts import get_prediction_artifact_summary
from app.predictions.materialize import run_rule_baseline_prediction, run_rule_strategy_prediction
from app.predictions.prediction_spec import (
    RULE_STRATEGY_BASELINE_VARIANT,
    RULE_STRATEGY_REGIME_GATED_VARIANT,
    get_default_rule_baseline_prediction_spec,
    get_default_rule_strategy_prediction_spec,
)
from app.simulation.materialize import run_simulation
from app.simulation.retrieval.simulation_runs import get_simulation_run, get_simulation_summary_metrics
from app.simulation.simulation_spec import (
    get_default_rule_baseline_simulation_spec,
    get_default_rule_strategy_simulation_spec,
)


RULE_BASELINE_REPORT_NAMES = (
    "rule_baseline_rebalance_summary",
    "rule_baseline_turnover_summary",
    "rule_baseline_benchmark_comparison",
    "rule_baseline_cost_sensitivity",
    "rule_baseline_walk_forward_summary",
    "rule_baseline_fold_metrics",
    "rule_baseline_promotion_summary",
)
RULE_STRATEGY_REPORT_NAMES = (
    "rule_strategy_rebalance_summary",
    "rule_strategy_turnover_summary",
    "rule_strategy_benchmark_comparison",
    "rule_strategy_cost_sensitivity",
    "rule_strategy_walk_forward_summary",
    "rule_strategy_fold_metrics",
    "rule_strategy_promotion_summary",
    "rule_strategy_regime_summary",
    "rule_strategy_turnover_policy_summary",
)


def run_rule_strategy_pipeline(
    *,
    db_path: str,
    market_data_parent_id: str,
    strategy_variant: str = RULE_STRATEGY_BASELINE_VARIANT,
    evaluation_mode: str = "provisional_full_history",
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
    prediction_spec_id: str | None = None,
    simulation_spec_id: str | None = None,
) -> dict[str, object]:
    parent_manifest = get_market_data_parent_manifest_by_id(db_path, market_data_parent_id)
    parent_price_basis_truth = (
        "split_adjusted_verified"
        if parent_manifest.get("adjusted_verification_status") == "verified"
        else "raw_only_provisional"
    )
    resolved_prediction_spec = (
        (
            get_default_rule_baseline_prediction_spec(
                evaluation_mode=evaluation_mode,
                price_basis_truth=parent_price_basis_truth,
            )
            if strategy_variant == RULE_STRATEGY_BASELINE_VARIANT
            else get_default_rule_strategy_prediction_spec(
                strategy_variant=strategy_variant,
                evaluation_mode=evaluation_mode,
                price_basis_truth=parent_price_basis_truth,
            )
        )
        if prediction_spec_id is None
        else None
    )
    resolved_simulation_spec = (
        (
            get_default_rule_baseline_simulation_spec(
                evaluation_mode=evaluation_mode,
                price_basis_truth=parent_price_basis_truth,
            )
            if strategy_variant == RULE_STRATEGY_BASELINE_VARIANT
            else get_default_rule_strategy_simulation_spec(
                strategy_variant=strategy_variant,
                evaluation_mode=evaluation_mode,
                price_basis_truth=parent_price_basis_truth,
            )
        )
        if simulation_spec_id is None
        else None
    )
    prediction_result = run_rule_strategy_prediction(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        strategy_variant=strategy_variant,
        evaluation_mode=evaluation_mode,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
        prediction_spec_id=(
            prediction_spec_id if prediction_spec_id is not None else resolved_prediction_spec.prediction_spec_id
        ),
    )
    simulation_result = run_simulation(
        db_path=db_path,
        prediction_artifact_id=str(prediction_result["prediction_artifact_id"]),
        simulation_spec_id=(
            simulation_spec_id if simulation_spec_id is not None else resolved_simulation_spec.simulation_spec_id
        ),
    )

    prediction_summary = get_prediction_artifact_summary(
        db_path,
        str(prediction_result["prediction_artifact_id"]),
    )
    simulation_summary = get_simulation_run(
        db_path,
        str(simulation_result["simulation_run_id"]),
    )
    if simulation_summary is None:
        raise ValueError("simulation run summary not found after rule strategy materialization")
    simulation_metrics = {
        metric.metric_name: metric.metric_value
        for metric in get_simulation_summary_metrics(db_path, simulation_summary.simulation_run_id)
    }

    return {
        "market_data_parent_id": market_data_parent_id,
        "strategy_variant": strategy_variant,
        "evaluation_mode": evaluation_mode,
        "classification_registry_path": classification_registry_path,
        "classification_override_count": 0 if classification_overrides is None else len(classification_overrides),
        "prediction_spec_id": (
            resolved_prediction_spec.prediction_spec_id
            if resolved_prediction_spec is not None
            else prediction_result["prediction_spec_id"]
        ),
        "simulation_spec_id": (
            resolved_simulation_spec.simulation_spec_id
            if resolved_simulation_spec is not None
            else simulation_result["simulation_spec_id"]
        ),
        "prediction_artifact": asdict(prediction_summary),
        "prediction_schema_compat": prediction_result.get("schema_compat"),
        "simulation_run": asdict(simulation_summary),
        "simulation_metrics": simulation_metrics,
        "report_names": list(RULE_STRATEGY_REPORT_NAMES),
    }


def run_rule_baseline_pipeline(
    *,
    db_path: str,
    market_data_parent_id: str,
    evaluation_mode: str = "provisional_full_history",
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
    prediction_spec_id: str | None = None,
    simulation_spec_id: str | None = None,
) -> dict[str, object]:
    result = run_rule_strategy_pipeline(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        strategy_variant=RULE_STRATEGY_BASELINE_VARIANT,
        evaluation_mode=evaluation_mode,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
        prediction_spec_id=prediction_spec_id,
        simulation_spec_id=simulation_spec_id,
    )
    result["report_names"] = list(RULE_BASELINE_REPORT_NAMES)
    return result


__all__ = [
    "RULE_BASELINE_REPORT_NAMES",
    "RULE_STRATEGY_REPORT_NAMES",
    "run_rule_baseline_pipeline",
    "run_rule_strategy_pipeline",
]
