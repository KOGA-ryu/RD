from __future__ import annotations

import json
import os
from pathlib import Path

from app.backtesting import run_backtest_pipeline, run_tick_file_backtest_pipeline
from app.backtesting import run_rule_baseline_pipeline, run_rule_strategy_pipeline
from app.dataset_builder import inspect_dataset_build, materialize_dataset_build
from app.duckdb_support import (
    render_query_rows,
    run_duckdb_report,
    run_duckdb_sql,
)
from app.execution import (
    build_execution_status,
    build_execution_smoke_assembly_plan,
    build_execution_smoke_readiness_report,
    cancel_execution_run,
    plan_execution_run,
    reconcile_execution_run,
    run_local_execution_smoke,
    submit_execution_run,
    validate_execution_run,
)
from app.execution.smoke import (
    DEFAULT_MARKETDATE_IMPORT_BATCH_PREFIX as DEFAULT_EXECUTION_SMOKE_MARKETDATE_IMPORT_BATCH_PREFIX,
    DEFAULT_MIN_MONTH_END_ANCHORS as DEFAULT_EXECUTION_SMOKE_MIN_MONTH_END_ANCHORS,
    DEFAULT_MIN_PARENT_ROWS as DEFAULT_EXECUTION_SMOKE_MIN_PARENT_ROWS,
    DEFAULT_SIDECAR_SMOKE_DB_PATH as DEFAULT_EXECUTION_SMOKE_SIDECAR_DB_PATH,
    DEFAULT_SMOKE_ACCOUNT_ALIAS as DEFAULT_EXECUTION_SMOKE_ACCOUNT_ALIAS,
    DEFAULT_SMOKE_INITIAL_CASH as DEFAULT_EXECUTION_SMOKE_INITIAL_CASH,
    DEFAULT_SMOKE_ROOT as DEFAULT_EXECUTION_SMOKE_ROOT,
)
from app.feature_store import materialize_feature_set
from app.label_store import materialize_label_set
from app.library_assistant import build_brief, explain_topic, search_library
from app.market_data import (
    assemble_market_history_slice,
    build_ml_readiness_report,
    inspect_cleaned_canonical_parents,
    resolve_market_data_parent_id,
    run_import,
)
from app.market_data.nightly_massive import (
    DEFAULT_BACKLOG_TRADING_DAYS,
    DEFAULT_LOG_ROOT,
    DEFAULT_MARKET_HOURS_ONLY,
    DEFAULT_MIN_FREE_GB,
    DEFAULT_RAW_ROOT,
    DEFAULT_READINESS_TRADING_DAYS,
    DEFAULT_REMOTE_ROOT,
    DEFAULT_RETENTION_DAYS,
    DEFAULT_SEMANTIC_LANE,
    DEFAULT_STAGED_ROOT,
    DEFAULT_STATE_ROOT,
    run_bootstrap_massive_backfill,
    run_nightly_massive,
    run_nightly_massive_precheck,
    write_nightly_massive_status,
)
from app.market_data.snapshots import (
    DEFAULT_MARKET_SNAPSHOT_CACHE_ROOT,
    DEFAULT_MARKET_SNAPSHOT_ROOT,
    DEFAULT_ML_WORKSPACE_ROOT,
    export_market_snapshot,
    refresh_ml_workspace,
    sync_market_snapshot,
)
from app.market_data.tick_staging import load_ticker_allowlist, stream_ticks_to_daily_bars
from app.ml_pipeline import run_ml_pipeline, run_ml_strategy, run_ml_strategy_promotion_eval
from app.predictions import run_prediction
from app.simulation import run_simulation
from app.training import run_training

DEFAULT_INPUT_DIR = "tests/fixtures"
DEFAULT_DB_PATH = os.environ.get("DB_PATH", "data/db/stock_data.sqlite3")
DEFAULT_SCHEMA_PATH = "app/db/schema.sql"


def handle_import(args) -> None:
    run_import(
        input_dir=args.input_dir,
        db_path=args.db_path,
        schema_path=args.schema_path,
        import_batch_id=args.import_batch_id,
        timeframe=args.timeframe,
        source=args.source,
    )


def handle_backtest(args) -> None:
    result = run_backtest_pipeline(
        input_dir=args.input_dir,
        db_path=args.db_path,
        schema_path=args.schema_path,
        import_batch_id=args.import_batch_id,
        timeframe=args.timeframe,
        source=args.source,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_materialize_feature_set(args) -> None:
    market_data_parent_id = resolve_market_data_parent_id(
        db_path=args.db_path,
        market_data_parent_id=args.market_data_parent_id,
        canonical_bar_set_id=args.canonical_bar_set_id,
        import_batch_id=args.import_batch_id,
    )
    result = materialize_feature_set(
        db_path=args.db_path,
        market_data_parent_id=market_data_parent_id,
        feature_spec_id=args.feature_spec_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_materialize_label_set(args) -> None:
    market_data_parent_id = resolve_market_data_parent_id(
        db_path=args.db_path,
        market_data_parent_id=args.market_data_parent_id,
        canonical_bar_set_id=args.canonical_bar_set_id,
        import_batch_id=args.import_batch_id,
    )
    result = materialize_label_set(
        db_path=args.db_path,
        market_data_parent_id=market_data_parent_id,
        label_spec_id=args.label_spec_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_inspect_cleaned_parents(args) -> None:
    result = inspect_cleaned_canonical_parents(db_path=args.db_path)
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_assemble_market_history(args) -> None:
    result = assemble_market_history_slice(
        db_path=args.db_path,
        market_data_parent_ids=args.market_data_parent_id,
        canonical_bar_set_ids=args.canonical_bar_set_id,
        import_batch_ids=args.import_batch_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_ml_readiness_report(args) -> None:
    market_data_parent_id = resolve_market_data_parent_id(
        db_path=args.db_path,
        market_data_parent_id=args.market_data_parent_id,
        canonical_bar_set_id=args.canonical_bar_set_id,
        import_batch_id=args.import_batch_id,
    )
    result = build_ml_readiness_report(
        db_path=args.db_path,
        market_data_parent_id=market_data_parent_id,
        feature_spec_id=args.feature_spec_id,
        label_spec_id=args.label_spec_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_materialize_dataset_build(args) -> None:
    result = materialize_dataset_build(
        db_path=args.db_path,
        feature_set_id=args.feature_set_id,
        label_set_id=args.label_set_id,
        dataset_spec_id=args.dataset_spec_id,
        split_config_id=args.split_config_id,
        split_strategy=args.split_strategy,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_inspect_dataset_build(args) -> None:
    result = inspect_dataset_build(
        db_path=args.db_path,
        dataset_build_id=args.dataset_build_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_run_training(args) -> None:
    result = run_training(
        db_path=args.db_path,
        dataset_build_id=args.dataset_build_id,
        training_spec_id=args.training_spec_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_run_prediction(args) -> None:
    result = run_prediction(
        db_path=args.db_path,
        model_artifact_id=args.model_artifact_id,
        dataset_build_id=args.dataset_build_id,
        prediction_spec_id=args.prediction_spec_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_run_simulation(args) -> None:
    result = run_simulation(
        db_path=args.db_path,
        prediction_artifact_id=args.prediction_artifact_id,
        simulation_spec_id=args.simulation_spec_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_run_rule_baseline(args) -> None:
    classification_overrides = _load_classification_overrides(args.classification_overrides_path)
    result = run_rule_baseline_pipeline(
        db_path=args.db_path,
        market_data_parent_id=args.market_data_parent_id,
        evaluation_mode=args.evaluation_mode,
        classification_registry_path=args.classification_registry_path,
        classification_overrides=classification_overrides,
        prediction_spec_id=args.prediction_spec_id,
        simulation_spec_id=args.simulation_spec_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_run_rule_strategy(args) -> None:
    classification_overrides = _load_classification_overrides(args.classification_overrides_path)
    result = run_rule_strategy_pipeline(
        db_path=args.db_path,
        market_data_parent_id=args.market_data_parent_id,
        strategy_variant=args.strategy_variant,
        evaluation_mode=args.evaluation_mode,
        classification_registry_path=args.classification_registry_path,
        classification_overrides=classification_overrides,
        prediction_spec_id=args.prediction_spec_id,
        simulation_spec_id=args.simulation_spec_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_ml_pipeline(args) -> None:
    result = run_ml_pipeline(
        db_path=args.db_path,
        canonical_bar_set_id=args.canonical_bar_set_id,
        import_batch_id=args.import_batch_id,
        feature_spec_id=args.feature_spec_id,
        label_spec_id=args.label_spec_id,
        dataset_spec_id=args.dataset_spec_id,
        split_config_id=args.split_config_id,
        training_spec_id=args.training_spec_id,
        prediction_spec_id=args.prediction_spec_id,
        simulation_spec_id=args.simulation_spec_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_run_ml_strategy(args) -> None:
    classification_overrides = _load_classification_overrides(args.classification_overrides_path)
    result = run_ml_strategy(
        db_path=args.db_path,
        market_data_parent_id=args.market_data_parent_id,
        canonical_bar_set_id=args.canonical_bar_set_id,
        import_batch_id=args.import_batch_id,
        classification_registry_path=args.classification_registry_path,
        classification_overrides=classification_overrides,
        feature_spec_id=args.feature_spec_id,
        label_spec_id=args.label_spec_id,
        dataset_spec_id=args.dataset_spec_id,
        training_spec_id=args.training_spec_id,
        prediction_spec_id=args.prediction_spec_id,
        simulation_spec_id=args.simulation_spec_id,
        ml_strategy_variant=args.ml_strategy_variant,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_run_ml_strategy_promotion_eval(args) -> None:
    classification_overrides = _load_classification_overrides(args.classification_overrides_path)
    result = run_ml_strategy_promotion_eval(
        db_path=args.db_path,
        market_data_parent_id=args.market_data_parent_id,
        canonical_bar_set_id=args.canonical_bar_set_id,
        import_batch_id=args.import_batch_id,
        classification_registry_path=args.classification_registry_path,
        classification_overrides=classification_overrides,
        feature_spec_id=args.feature_spec_id,
        label_spec_id=args.label_spec_id,
        dataset_spec_id=args.dataset_spec_id,
        training_spec_id=args.training_spec_id,
        prediction_spec_id=args.prediction_spec_id,
        projection_prediction_spec_id=args.projection_prediction_spec_id,
        simulation_spec_id=args.simulation_spec_id,
        ml_strategy_variant=args.ml_strategy_variant,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_stage_ticks(args) -> None:
    result = stream_ticks_to_daily_bars(
        input_path=args.input_path,
        output_dir=args.output_dir,
        ticker_allowlist=load_ticker_allowlist(args.ticker_file),
        semantic_lane=getattr(args, "semantic_lane", "marketdate"),
        market_hours_only=getattr(args, "market_hours_only", False),
        engine=getattr(args, "engine", "python"),
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_backtest_ticks(args) -> None:
    result = run_tick_file_backtest_pipeline(
        tick_file_path=args.input_path,
        staging_dir=args.output_dir,
        db_path=args.db_path,
        schema_path=args.schema_path,
        import_batch_id=args.import_batch_id,
        timeframe=args.timeframe,
        ticker_allowlist=load_ticker_allowlist(args.ticker_file),
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_nightly_massive(args) -> None:
    result = run_nightly_massive(
        db_path=args.db_path,
        schema_path=args.schema_path,
        raw_root=args.raw_root,
        staged_root=args.staged_root,
        log_root=args.log_root,
        remote_root=args.remote_root,
        semantic_lane=args.semantic_lane,
        market_hours_only=args.market_hours_only,
        import_batch_prefix=args.import_batch_prefix,
        retention_days=args.retention_days,
        backlog_trading_days=args.backlog_trading_days,
        min_free_gb=args.min_free_gb,
        state_root=args.state_root,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] not in {"completed", "no_work"}:
        raise SystemExit(1)


def handle_nightly_massive_precheck(args) -> None:
    result = run_nightly_massive_precheck(
        db_path=args.db_path,
        raw_root=args.raw_root,
        staged_root=args.staged_root,
        log_root=args.log_root,
        semantic_lane=args.semantic_lane,
        import_batch_prefix=args.import_batch_prefix,
        backlog_trading_days=args.backlog_trading_days,
        target_trading_days=args.target_trading_days,
        mode=args.mode,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] != "ok":
        raise SystemExit(1)


def handle_nightly_massive_status(args) -> None:
    result = write_nightly_massive_status(
        db_path=args.db_path,
        raw_root=args.raw_root,
        staged_root=args.staged_root,
        log_root=args.log_root,
        state_root=args.state_root,
        semantic_lane=args.semantic_lane,
        import_batch_prefix=args.import_batch_prefix,
        min_free_gb=args.min_free_gb,
        target_trading_days=args.target_trading_days,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_bootstrap_massive_backfill(args) -> None:
    result = run_bootstrap_massive_backfill(
        db_path=args.db_path,
        schema_path=args.schema_path,
        raw_root=args.raw_root,
        staged_root=args.staged_root,
        log_root=args.log_root,
        state_root=args.state_root,
        remote_root=args.remote_root,
        semantic_lane=args.semantic_lane,
        market_hours_only=args.market_hours_only,
        import_batch_prefix=args.import_batch_prefix,
        retention_days=args.retention_days,
        readiness_trading_days=args.target_trading_days,
        min_free_gb=args.min_free_gb,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] not in {"completed", "no_work"}:
        raise SystemExit(1)


def handle_market_snapshot_export(args) -> None:
    result = export_market_snapshot(
        db_path=args.db_path,
        snapshot_root=args.snapshot_root,
        log_root=args.log_root,
        source_report_path=args.source_report_path,
        skip_if_no_change=args.skip_if_no_change,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] not in {"exported", "no_change"}:
        raise SystemExit(1)


def handle_market_snapshot_sync(args) -> None:
    result = sync_market_snapshot(
        source_snapshot_root=args.source_snapshot_root,
        cache_root=args.cache_root,
        snapshot_id=args.snapshot_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] not in {"synced", "no_change"}:
        raise SystemExit(1)


def handle_ml_workspace_refresh(args) -> None:
    result = refresh_ml_workspace(
        cache_root=args.cache_root,
        workspace_root=args.workspace_root,
        snapshot_id=args.snapshot_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] not in {"refreshed", "existing"}:
        raise SystemExit(1)


def handle_duckdb_sql(args) -> None:
    rows = run_duckdb_sql(
        db_path=args.db_path,
        sql=args.sql,
        catalog_path=args.catalog_path,
    )
    print(render_query_rows(rows))


def handle_duckdb_report(args) -> None:
    rows = run_duckdb_report(
        db_path=args.db_path,
        report_name=args.report_name,
        catalog_path=args.catalog_path,
    )
    print(render_query_rows(rows))


def handle_library_search(args) -> None:
    result = search_library(
        query=args.query,
        mode=args.mode,
        limit=args.limit,
        chapter_id=args.chapter_id,
        concept=args.concept,
        library_root=args.library_root,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_library_explain(args) -> None:
    result = explain_topic(
        query=args.query,
        mode=args.mode,
        limit=args.limit,
        chapter_id=args.chapter_id,
        concept=args.concept,
        library_root=args.library_root,
        review_hub_root=args.review_hub_root,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_library_build_brief(args) -> None:
    result = build_brief(
        query=args.query,
        file_path=args.path,
        mode=args.mode,
        limit=args.limit,
        chapter_id=args.chapter_id,
        concept=args.concept,
        library_root=args.library_root,
        review_hub_root=args.review_hub_root,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_execute_plan(args) -> None:
    result = plan_execution_run(
        db_path=args.db_path,
        prediction_artifact_id=args.prediction_artifact_id,
        account_alias=args.account_alias,
        broker=args.broker,
        simulation_run_id=args.simulation_run_id,
        initial_cash=args.initial_cash,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_execute_validate(args) -> None:
    result = validate_execution_run(
        db_path=args.db_path,
        execution_run_id=args.execution_run_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_execute_submit(args) -> None:
    result = submit_execution_run(
        db_path=args.db_path,
        execution_run_id=args.execution_run_id,
        broker=args.broker,
        force=args.force,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_execute_status(args) -> None:
    result = build_execution_status(
        db_path=args.db_path,
        execution_run_id=args.execution_run_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_execute_reconcile(args) -> None:
    result = reconcile_execution_run(
        db_path=args.db_path,
        execution_run_id=args.execution_run_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_execute_cancel(args) -> None:
    result = cancel_execution_run(
        db_path=args.db_path,
        execution_run_id=args.execution_run_id,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_execute_smoke_readiness(args) -> None:
    result = build_execution_smoke_readiness_report(
        source_db_path=args.source_db,
        parent_id=args.parent_id,
        min_month_end_anchors=args.min_month_end_anchors,
        min_parent_rows=args.min_parent_rows,
        classification_registry_path=args.classification_registry_path,
    )
    print(json.dumps(result, indent=2, sort_keys=True))


def handle_execute_smoke_assembly_plan(args) -> None:
    result = build_execution_smoke_assembly_plan(
        source_db_path=args.source_db,
        import_batch_prefix=args.import_batch_prefix,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] != "ready_to_assemble":
        raise SystemExit(1)


def handle_execute_smoke_local(args) -> None:
    result = run_local_execution_smoke(
        source_db_path=args.source_db,
        smoke_root=args.smoke_root,
        parent_id=args.parent_id,
        account_alias=args.account_alias,
        initial_cash=args.initial_cash,
        min_month_end_anchors=args.min_month_end_anchors,
        min_parent_rows=args.min_parent_rows,
        classification_registry_path=args.classification_registry_path,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if result["status"] != "completed":
        raise SystemExit(1)


def ensure_command_paths(args) -> None:
    db_path = getattr(args, "db_path", None)
    if db_path:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    smoke_root = getattr(args, "smoke_root", None)
    if smoke_root:
        Path(smoke_root).mkdir(parents=True, exist_ok=True)


def _load_classification_overrides(path: str | None) -> dict[str, str] | None:
    if path is None:
        return None
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("classification overrides must be a JSON object")
    return {
        str(key).upper(): str(value)
        for key, value in payload.items()
    }


__all__ = [
    "DEFAULT_BACKLOG_TRADING_DAYS",
    "DEFAULT_DB_PATH",
    "DEFAULT_EXECUTION_SMOKE_ACCOUNT_ALIAS",
    "DEFAULT_EXECUTION_SMOKE_INITIAL_CASH",
    "DEFAULT_EXECUTION_SMOKE_MARKETDATE_IMPORT_BATCH_PREFIX",
    "DEFAULT_EXECUTION_SMOKE_MIN_MONTH_END_ANCHORS",
    "DEFAULT_EXECUTION_SMOKE_MIN_PARENT_ROWS",
    "DEFAULT_EXECUTION_SMOKE_ROOT",
    "DEFAULT_EXECUTION_SMOKE_SIDECAR_DB_PATH",
    "DEFAULT_INPUT_DIR",
    "DEFAULT_LOG_ROOT",
    "DEFAULT_MARKET_HOURS_ONLY",
    "DEFAULT_MIN_FREE_GB",
    "DEFAULT_MARKET_SNAPSHOT_CACHE_ROOT",
    "DEFAULT_MARKET_SNAPSHOT_ROOT",
    "DEFAULT_ML_WORKSPACE_ROOT",
    "DEFAULT_RAW_ROOT",
    "DEFAULT_READINESS_TRADING_DAYS",
    "DEFAULT_REMOTE_ROOT",
    "DEFAULT_RETENTION_DAYS",
    "DEFAULT_SCHEMA_PATH",
    "DEFAULT_SEMANTIC_LANE",
    "DEFAULT_STAGED_ROOT",
    "DEFAULT_STATE_ROOT",
    "ensure_command_paths",
    "handle_assemble_market_history",
    "handle_backtest",
    "handle_backtest_ticks",
    "handle_execute_cancel",
    "handle_execute_plan",
    "handle_execute_reconcile",
    "handle_execute_smoke_readiness",
    "handle_execute_smoke_assembly_plan",
    "handle_execute_smoke_local",
    "handle_execute_status",
    "handle_execute_submit",
    "handle_execute_validate",
    "handle_duckdb_report",
    "handle_duckdb_sql",
    "handle_import",
    "handle_inspect_cleaned_parents",
    "handle_inspect_dataset_build",
    "handle_library_build_brief",
    "handle_library_explain",
    "handle_library_search",
    "handle_materialize_dataset_build",
    "handle_materialize_feature_set",
    "handle_materialize_label_set",
    "handle_market_snapshot_export",
    "handle_market_snapshot_sync",
    "handle_ml_pipeline",
    "handle_ml_readiness_report",
    "handle_ml_workspace_refresh",
    "handle_bootstrap_massive_backfill",
    "handle_nightly_massive",
    "handle_nightly_massive_precheck",
    "handle_nightly_massive_status",
    "handle_run_prediction",
    "handle_run_rule_baseline",
    "handle_run_simulation",
    "handle_run_training",
    "handle_stage_ticks",
]
