from __future__ import annotations

from dataclasses import asdict

from app.dataset_builder import get_dataset_build_summary, get_default_dataset_spec, get_default_ml_strategy_dataset_spec, materialize_dataset_build
from app.dataset_builder.split_config import build_rolling_walk_forward_split_config
from app.feature_store import get_default_ml_strategy_feature_spec, get_feature_set_summary, materialize_feature_set
from app.label_store import get_default_label_spec, get_default_ml_strategy_label_spec, get_label_set_summary, materialize_label_set
from app.market_data import list_market_data_parent_rows_by_id, resolve_market_data_parent_id
from app.ml_strategy_registry import (
    ML_EVALUATION_FAMILY_WALK_FORWARD,
    ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_VARIANT,
    get_ml_strategy_profile,
    ml_strategy_variant_is_promotion_candidate,
)
from app.ml_strategy_walk_forward import (
    build_ml_walk_forward_fold_manifest,
    build_ml_walk_forward_fold_manifest_content_hash,
)
from app.predictions import (
    get_default_ml_strategy_prediction_spec,
    get_default_ml_strategy_model_prediction_spec,
    get_default_model_prediction_spec,
    get_default_prediction_spec,
    get_prediction_artifact_summary,
    run_ml_strategy_prediction,
    run_ml_strategy_walk_forward_projection,
    run_prediction,
)
from app.simulation import (
    get_default_ml_strategy_simulation_spec,
    get_simulation_run,
    get_simulation_summary_metrics,
    run_simulation,
)
from app.training import (
    get_default_ml_strategy_training_spec,
    get_default_training_spec,
    get_model_artifact_summary,
    get_training_run_diagnostics_summary,
    get_training_run_summary,
    run_training,
)


def resolve_canonical_bar_set_id(
    *,
    db_path: str,
    canonical_bar_set_id: str | None = None,
    import_batch_id: str | None = None,
) -> str:
    return resolve_market_data_parent_id(
        db_path=db_path,
        canonical_bar_set_id=canonical_bar_set_id,
        import_batch_id=import_batch_id,
    )


def run_ml_pipeline(
    *,
    db_path: str,
    canonical_bar_set_id: str | None = None,
    import_batch_id: str | None = None,
    feature_spec_id: str | None = None,
    label_spec_id: str | None = None,
    dataset_spec_id: str | None = None,
    split_config_id: str | None = None,
    training_spec_id: str | None = None,
    prediction_spec_id: str | None = None,
    simulation_spec_id: str | None = None,
) -> dict[str, object]:
    resolved_canonical_bar_set_id = resolve_canonical_bar_set_id(
        db_path=db_path,
        canonical_bar_set_id=canonical_bar_set_id,
        import_batch_id=import_batch_id,
    )

    feature_artifact = materialize_feature_set(
        db_path=db_path,
        market_data_parent_id=resolved_canonical_bar_set_id,
        feature_spec_id=feature_spec_id,
    )
    label_artifact = materialize_label_set(
        db_path=db_path,
        market_data_parent_id=resolved_canonical_bar_set_id,
        label_spec_id=label_spec_id,
    )
    dataset_artifact = materialize_dataset_build(
        db_path=db_path,
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
        dataset_spec_id=dataset_spec_id,
        split_config_id=split_config_id,
    )
    training_artifact = run_training(
        db_path=db_path,
        dataset_build_id=dataset_artifact["dataset_build_id"],
        training_spec_id=training_spec_id,
    )
    prediction_artifact = run_prediction(
        db_path=db_path,
        model_artifact_id=training_artifact["model_artifact_id"],
        dataset_build_id=dataset_artifact["dataset_build_id"],
        prediction_spec_id=prediction_spec_id,
    )
    simulation_artifact = run_simulation(
        db_path=db_path,
        prediction_artifact_id=prediction_artifact["prediction_artifact_id"],
        simulation_spec_id=simulation_spec_id,
    )

    feature_summary = get_feature_set_summary(db_path, feature_artifact["feature_set_id"])
    label_summary = get_label_set_summary(db_path, label_artifact["label_set_id"])
    dataset_summary = get_dataset_build_summary(db_path, dataset_artifact["dataset_build_id"])
    training_summary = get_training_run_summary(db_path, training_artifact["training_run_id"])
    training_diagnostics = get_training_run_diagnostics_summary(db_path, training_artifact["training_run_id"])
    model_summary = get_model_artifact_summary(db_path, training_artifact["model_artifact_id"])
    prediction_summary = get_prediction_artifact_summary(db_path, prediction_artifact["prediction_artifact_id"])
    simulation_summary = get_simulation_run(db_path, simulation_artifact["simulation_run_id"])
    if simulation_summary is None:
        raise ValueError("simulation run summary not found after materialization")

    simulation_metrics = {
        metric.metric_name: metric.metric_value
        for metric in get_simulation_summary_metrics(db_path, simulation_artifact["simulation_run_id"])
    }

    return {
        "db_path": db_path,
        "import_batch_id": import_batch_id,
        "canonical_bar_set_id": resolved_canonical_bar_set_id,
        "feature_set": asdict(feature_summary),
        "label_set": asdict(label_summary),
        "dataset_build": asdict(dataset_summary),
        "training_run": asdict(training_summary),
        "training_diagnostics": None if training_diagnostics is None else asdict(training_diagnostics),
        "model_artifact": asdict(model_summary),
        "prediction_artifact": asdict(prediction_summary),
        "prediction_schema_compat": prediction_artifact.get("schema_compat"),
        "simulation_run": asdict(simulation_summary),
        "simulation_metrics": simulation_metrics,
    }


def run_ml_strategy(
    *,
    db_path: str,
    market_data_parent_id: str | None = None,
    canonical_bar_set_id: str | None = None,
    import_batch_id: str | None = None,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
    feature_spec_id: str | None = None,
    label_spec_id: str | None = None,
    dataset_spec_id: str | None = None,
    training_spec_id: str | None = None,
    prediction_spec_id: str | None = None,
    simulation_spec_id: str | None = None,
    ml_strategy_variant: str = ML_STRATEGY_OLS_MONTHLY_VARIANT,
) -> dict[str, object]:
    ml_profile = get_ml_strategy_profile(ml_strategy_variant)
    resolved_market_data_parent_id = resolve_market_data_parent_id(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        canonical_bar_set_id=canonical_bar_set_id,
        import_batch_id=import_batch_id,
    )
    feature_artifact = materialize_feature_set(
        db_path=db_path,
        market_data_parent_id=resolved_market_data_parent_id,
        feature_spec_id=(
            get_default_ml_strategy_feature_spec(ml_strategy_variant=ml_strategy_variant).feature_spec_id
            if feature_spec_id is None
            else feature_spec_id
        ),
    )
    label_artifact = materialize_label_set(
        db_path=db_path,
        market_data_parent_id=resolved_market_data_parent_id,
        label_spec_id=(
            get_default_ml_strategy_label_spec(ml_strategy_variant=ml_strategy_variant).label_spec_id
            if label_spec_id is None
            else label_spec_id
        ),
    )
    dataset_artifact = materialize_dataset_build(
        db_path=db_path,
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
        dataset_spec_id=(
            get_default_ml_strategy_dataset_spec(ml_strategy_variant=ml_strategy_variant).dataset_spec_id
            if dataset_spec_id is None
            else dataset_spec_id
        ),
        split_strategy="latest_holdout",
    )
    training_artifact = run_training(
        db_path=db_path,
        dataset_build_id=dataset_artifact["dataset_build_id"],
        training_spec_id=(
            get_default_ml_strategy_training_spec(ml_strategy_variant=ml_strategy_variant).training_spec_id
            if training_spec_id is None
            else training_spec_id
        ),
    )
    prediction_artifact = run_ml_strategy_prediction(
        db_path=db_path,
        model_artifact_id=training_artifact["model_artifact_id"],
        dataset_build_id=dataset_artifact["dataset_build_id"],
        market_data_parent_id=resolved_market_data_parent_id,
        prediction_spec_id=(
            get_default_ml_strategy_prediction_spec(ml_strategy_variant=ml_strategy_variant).prediction_spec_id
            if prediction_spec_id is None
            else prediction_spec_id
        ),
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    resolved_simulation_spec_id = (
        get_default_ml_strategy_simulation_spec(ml_strategy_variant=ml_strategy_variant).simulation_spec_id
        if simulation_spec_id is None
        else simulation_spec_id
    )
    simulation_artifact = run_simulation(
        db_path=db_path,
        prediction_artifact_id=prediction_artifact["prediction_artifact_id"],
        simulation_spec_id=resolved_simulation_spec_id,
    )

    feature_summary = get_feature_set_summary(db_path, feature_artifact["feature_set_id"])
    label_summary = get_label_set_summary(db_path, label_artifact["label_set_id"])
    dataset_summary = get_dataset_build_summary(db_path, dataset_artifact["dataset_build_id"])
    training_summary = get_training_run_summary(db_path, training_artifact["training_run_id"])
    training_diagnostics = get_training_run_diagnostics_summary(db_path, training_artifact["training_run_id"])
    model_summary = get_model_artifact_summary(db_path, training_artifact["model_artifact_id"])
    model_prediction_summary = get_prediction_artifact_summary(db_path, prediction_artifact["model_prediction_artifact_id"])
    prediction_summary = get_prediction_artifact_summary(db_path, prediction_artifact["prediction_artifact_id"])
    simulation_summary = get_simulation_run(db_path, simulation_artifact["simulation_run_id"])
    if simulation_summary is None:
        raise ValueError("simulation run summary not found after materialization")
    simulation_metrics = {
        metric.metric_name: metric.metric_value
        for metric in get_simulation_summary_metrics(db_path, simulation_artifact["simulation_run_id"])
    }

    return {
        "db_path": db_path,
        "import_batch_id": import_batch_id,
        "market_data_parent_id": resolved_market_data_parent_id,
        "feature_set": asdict(feature_summary),
        "label_set": asdict(label_summary),
        "dataset_build": asdict(dataset_summary),
        "training_run": asdict(training_summary),
        "training_diagnostics": None if training_diagnostics is None else asdict(training_diagnostics),
        "model_artifact": asdict(model_summary),
        "model_prediction_artifact": asdict(model_prediction_summary),
        "prediction_artifact": asdict(prediction_summary),
        "prediction_schema_compat": prediction_artifact.get("schema_compat"),
        "simulation_run": asdict(simulation_summary),
        "simulation_metrics": simulation_metrics,
        "ml_strategy_variant": ml_strategy_variant,
        "classification_registry_path": classification_registry_path,
        "classification_overrides": (
            None
            if not classification_overrides
            else dict(sorted({key.upper(): value for key, value in classification_overrides.items()}.items()))
        ),
    }


def run_ml_strategy_promotion_eval(
    *,
    db_path: str,
    market_data_parent_id: str | None = None,
    canonical_bar_set_id: str | None = None,
    import_batch_id: str | None = None,
    classification_registry_path: str | None = None,
    classification_overrides: dict[str, str] | None = None,
    feature_spec_id: str | None = None,
    label_spec_id: str | None = None,
    dataset_spec_id: str | None = None,
    training_spec_id: str | None = None,
    prediction_spec_id: str | None = None,
    projection_prediction_spec_id: str | None = None,
    simulation_spec_id: str | None = None,
    ml_strategy_variant: str = ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
) -> dict[str, object]:
    if not ml_strategy_variant_is_promotion_candidate(ml_strategy_variant):
        raise ValueError("ml strategy promotion eval requires a promotion_candidate_in_principle variant")
    ml_profile = get_ml_strategy_profile(ml_strategy_variant)
    resolved_market_data_parent_id = resolve_market_data_parent_id(
        db_path=db_path,
        market_data_parent_id=market_data_parent_id,
        canonical_bar_set_id=canonical_bar_set_id,
        import_batch_id=import_batch_id,
    )
    feature_artifact = materialize_feature_set(
        db_path=db_path,
        market_data_parent_id=resolved_market_data_parent_id,
        feature_spec_id=(
            get_default_ml_strategy_feature_spec(ml_strategy_variant=ml_strategy_variant).feature_spec_id
            if feature_spec_id is None
            else feature_spec_id
        ),
    )
    label_artifact = materialize_label_set(
        db_path=db_path,
        market_data_parent_id=resolved_market_data_parent_id,
        label_spec_id=(
            get_default_ml_strategy_label_spec(ml_strategy_variant=ml_strategy_variant).label_spec_id
            if label_spec_id is None
            else label_spec_id
        ),
    )
    fold_manifest = build_ml_walk_forward_fold_manifest(
        parent_rows=list_market_data_parent_rows_by_id(db_path, resolved_market_data_parent_id),
        ml_strategy_variant=ml_strategy_variant,
        benchmark_symbol=ml_profile.benchmark_symbol,
        decision_clock=ml_profile.decision_clock,
        action_timing_policy=ml_profile.action_timing_policy,
        valuation_convention=ml_profile.valuation_convention,
    )
    split_config = build_rolling_walk_forward_split_config(
        fold_windows=[
            {
                "fold_id": str(fold["fold_id"]),
                "splits": {
                    "train": [
                        {
                            "start_ts": str(fold["train_start_ts"]),
                            "end_ts": str(fold["train_end_ts_exclusive"]),
                        }
                    ],
                    "test": [
                        {
                            "start_ts": str(fold["test_start_ts"]),
                            "end_ts": str(fold["test_end_ts_exclusive"]),
                        }
                    ],
                },
            }
            for fold in fold_manifest["folds"]
        ]
    )
    dataset_artifact = materialize_dataset_build(
        db_path=db_path,
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
        dataset_spec_id=(
            get_default_ml_strategy_dataset_spec(ml_strategy_variant=ml_strategy_variant).dataset_spec_id
            if dataset_spec_id is None
            else dataset_spec_id
        ),
        split_config=split_config,
    )
    dataset_summary = get_dataset_build_summary(db_path, dataset_artifact["dataset_build_id"])

    realized_folds: list[dict[str, object]] = []
    training_run_ids: list[str] = []
    fold_local_prediction_artifact_ids: list[str] = []
    fold_local_prediction_run_ids: list[str] = []
    ordinary_prediction_spec_id = (
        get_default_ml_strategy_model_prediction_spec(ml_strategy_variant=ml_strategy_variant).prediction_spec_id
        if prediction_spec_id is None
        else prediction_spec_id
    )
    resolved_training_spec_id = (
        get_default_ml_strategy_training_spec(ml_strategy_variant=ml_strategy_variant).training_spec_id
        if training_spec_id is None
        else training_spec_id
    )
    for fold in fold_manifest["folds"]:
        fold_id = str(fold["fold_id"])
        train_count = int(dataset_summary.membership_count_by_fold_and_split.get(fold_id, {}).get("train", 0))
        test_count = int(dataset_summary.membership_count_by_fold_and_split.get(fold_id, {}).get("test", 0))
        fold_blockers = list(fold.get("fold_blockers", []))
        if train_count == 0:
            fold_blockers.append("no_train_rows")
        if test_count == 0:
            fold_blockers.append("no_test_rows")
        if fold_blockers:
            fold["fold_status"] = "blocked"
            fold["fold_blockers"] = sorted(set(str(blocker) for blocker in fold_blockers))
            continue
        training_artifact = run_training(
            db_path=db_path,
            dataset_build_id=dataset_artifact["dataset_build_id"],
            training_spec_id=resolved_training_spec_id,
            fold_id=fold_id,
        )
        prediction_artifact = run_prediction(
            db_path=db_path,
            model_artifact_id=training_artifact["model_artifact_id"],
            dataset_build_id=dataset_artifact["dataset_build_id"],
            prediction_spec_id=ordinary_prediction_spec_id,
            selected_fold_list=[fold_id],
            selected_split_list=["test"],
        )
        fold["fold_status"] = "realized"
        fold["fold_blockers"] = []
        realized_folds.append(fold)
        training_run_ids.append(training_artifact["training_run_id"])
        fold_local_prediction_artifact_ids.append(prediction_artifact["prediction_artifact_id"])
        fold_local_prediction_run_ids.append(prediction_artifact["prediction_run_id"])

    fold_manifest["realized_fold_count"] = len(realized_folds)
    fold_manifest["first_realized_fold_id"] = None if not realized_folds else str(realized_folds[0]["fold_id"])
    fold_manifest["walk_forward_fold_manifest_content_hash"] = build_ml_walk_forward_fold_manifest_content_hash(fold_manifest)
    if not fold_local_prediction_artifact_ids:
        raise ValueError("ml strategy promotion eval could not realize any walk-forward folds")

    projection_prediction_spec = (
        get_default_ml_strategy_prediction_spec(
            ml_strategy_variant=ml_strategy_variant,
            evaluation_mode=ML_EVALUATION_FAMILY_WALK_FORWARD,
        )
        if projection_prediction_spec_id is None
        else None
    )
    projection_artifact = run_ml_strategy_walk_forward_projection(
        db_path=db_path,
        source_prediction_artifact_ids=fold_local_prediction_artifact_ids,
        market_data_parent_id=resolved_market_data_parent_id,
        fold_manifest=fold_manifest,
        prediction_spec_id=projection_prediction_spec_id,
        prediction_spec=projection_prediction_spec,
        classification_registry_path=classification_registry_path,
        classification_overrides=classification_overrides,
    )
    resolved_simulation_spec_id = (
        get_default_ml_strategy_simulation_spec(
            ml_strategy_variant=ml_strategy_variant,
            evaluation_mode=ML_EVALUATION_FAMILY_WALK_FORWARD,
        ).simulation_spec_id
        if simulation_spec_id is None
        else simulation_spec_id
    )
    simulation_artifact = run_simulation(
        db_path=db_path,
        prediction_artifact_id=projection_artifact["prediction_artifact_id"],
        simulation_spec_id=resolved_simulation_spec_id,
    )
    simulation_summary = get_simulation_run(db_path, simulation_artifact["simulation_run_id"])
    if simulation_summary is None:
        raise ValueError("simulation run summary not found after walk-forward materialization")
    simulation_metrics = {
        metric.metric_name: metric.metric_value
        for metric in get_simulation_summary_metrics(db_path, simulation_artifact["simulation_run_id"])
    }

    return {
        "db_path": db_path,
        "market_data_parent_id": resolved_market_data_parent_id,
        "ml_strategy_variant": ml_strategy_variant,
        "feature_set": asdict(get_feature_set_summary(db_path, feature_artifact["feature_set_id"])),
        "label_set": asdict(get_label_set_summary(db_path, label_artifact["label_set_id"])),
        "dataset_build": asdict(dataset_summary),
        "walk_forward_fold_manifest": fold_manifest["folds"],
        "walk_forward_fold_manifest_content_hash": projection_artifact.get("walk_forward_fold_manifest_content_hash"),
        "candidate_fold_count": fold_manifest["candidate_fold_count"],
        "realized_fold_count": fold_manifest["realized_fold_count"],
        "training_run_ids": training_run_ids,
        "source_prediction_artifact_ids": fold_local_prediction_artifact_ids,
        "source_prediction_run_ids": fold_local_prediction_run_ids,
        "prediction_artifact": asdict(get_prediction_artifact_summary(db_path, projection_artifact["prediction_artifact_id"])),
        "prediction_schema_compat": projection_artifact.get("schema_compat"),
        "simulation_run": asdict(simulation_summary),
        "simulation_metrics": simulation_metrics,
        "classification_registry_path": classification_registry_path,
        "classification_overrides": (
            None
            if not classification_overrides
            else dict(sorted({key.upper(): value for key, value in classification_overrides.items()}.items()))
        ),
    }


__all__ = [
    "resolve_canonical_bar_set_id",
    "run_ml_pipeline",
    "run_ml_strategy",
    "run_ml_strategy_promotion_eval",
]
