from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.dataset_builder import get_dataset_build_summary, materialize_dataset_build
from app.feature_store import get_feature_set_summary, materialize_feature_set
from app.label_store import get_label_set_summary, materialize_label_set
from app.market_data import get_import_run_summary, run_import
from app.market_data.tick_staging import stream_ticks_to_daily_bars
from app.predictions import get_prediction_artifact_summary, run_prediction
from app.simulation import (
    get_simulation_run,
    get_simulation_summary_metrics,
    run_simulation,
)
from app.training import get_model_artifact_summary, get_training_run_summary, run_training


def run_backtest_pipeline(
    *,
    input_dir: str,
    db_path: str,
    schema_path: str,
    import_batch_id: str | None = None,
    timeframe: str = "1d",
    source: str = "massive_csv",
) -> dict[str, object]:
    resolved_import_batch_id = import_batch_id or _build_import_batch_id()

    import_counts = run_import(
        input_dir=input_dir,
        db_path=db_path,
        schema_path=schema_path,
        import_batch_id=resolved_import_batch_id,
        timeframe=timeframe,
        source=source,
    )
    import_run_summary = get_import_run_summary(db_path, resolved_import_batch_id)
    if import_run_summary.canonical_bar_set_id is None:
        raise ValueError("completed import run did not produce canonical_bar_set_id")

    feature_artifact = materialize_feature_set(
        db_path=db_path,
        canonical_bar_set_id=import_run_summary.canonical_bar_set_id,
    )
    label_artifact = materialize_label_set(
        db_path=db_path,
        canonical_bar_set_id=import_run_summary.canonical_bar_set_id,
    )
    dataset_artifact = materialize_dataset_build(
        db_path=db_path,
        feature_set_id=feature_artifact["feature_set_id"],
        label_set_id=label_artifact["label_set_id"],
    )
    training_artifact = run_training(
        db_path=db_path,
        dataset_build_id=dataset_artifact["dataset_build_id"],
    )
    prediction_artifact = run_prediction(
        db_path=db_path,
        model_artifact_id=training_artifact["model_artifact_id"],
        dataset_build_id=dataset_artifact["dataset_build_id"],
    )
    simulation_artifact = run_simulation(
        db_path=db_path,
        prediction_artifact_id=prediction_artifact["prediction_artifact_id"],
    )

    feature_summary = get_feature_set_summary(db_path, feature_artifact["feature_set_id"])
    label_summary = get_label_set_summary(db_path, label_artifact["label_set_id"])
    dataset_summary = get_dataset_build_summary(db_path, dataset_artifact["dataset_build_id"])
    training_summary = get_training_run_summary(db_path, training_artifact["training_run_id"])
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
        "import_batch_id": resolved_import_batch_id,
        "import_counts": import_counts,
        "import_run": asdict(import_run_summary),
        "feature_set": asdict(feature_summary),
        "label_set": asdict(label_summary),
        "dataset_build": asdict(dataset_summary),
        "training_run": asdict(training_summary),
        "model_artifact": asdict(model_summary),
        "prediction_artifact": asdict(prediction_summary),
        "prediction_schema_compat": prediction_artifact.get("schema_compat"),
        "simulation_run": asdict(simulation_summary),
        "simulation_metrics": simulation_metrics,
    }


def run_tick_file_backtest_pipeline(
    *,
    tick_file_path: str,
    staging_dir: str,
    db_path: str,
    schema_path: str,
    import_batch_id: str | None = None,
    timeframe: str = "1d",
    ticker_allowlist: set[str] | None = None,
    source: str = "massive_tick_bars",
) -> dict[str, object]:
    staging_summary = stream_ticks_to_daily_bars(
        input_path=tick_file_path,
        output_dir=staging_dir,
        ticker_allowlist=ticker_allowlist,
    )
    pipeline_result = run_backtest_pipeline(
        input_dir=staging_dir,
        db_path=db_path,
        schema_path=schema_path,
        import_batch_id=import_batch_id,
        timeframe=timeframe,
        source=source,
    )
    return {
        "tick_file_path": str(Path(tick_file_path)),
        "staging": staging_summary,
        "pipeline": pipeline_result,
    }


def _build_import_batch_id() -> str:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"backtest-{timestamp}-{uuid4().hex[:8]}"


__all__ = ["run_backtest_pipeline", "run_tick_file_backtest_pipeline"]
