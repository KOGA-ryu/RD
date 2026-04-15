from __future__ import annotations

import argparse

import app.cli.commands as commands
from app.duckdb_support import list_duckdb_reports
from app.ml_strategy_registry import (
    ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
    ML_STRATEGY_OLS_MONTHLY_VARIANT,
    list_promotion_candidate_ml_strategy_variants,
)
from app.predictions.prediction_spec import (
    RULE_STRATEGY_BASELINE_VARIANT,
)
from app.rule_strategy_registry import list_rule_strategy_variants


COMMAND_NAMES = (
    "import",
    "backtest",
    "materialize-feature-set",
    "materialize-label-set",
    "inspect-cleaned-parents",
    "assemble-market-history",
    "ml-readiness-report",
    "materialize-dataset-build",
    "inspect-dataset-build",
    "run-training",
    "run-prediction",
    "run-simulation",
    "run-rule-strategy",
    "run-rule-baseline",
    "run-ml-strategy",
    "run-ml-strategy-promotion-eval",
    "ml-pipeline",
    "stage-ticks",
    "backtest-ticks",
    "nightly-massive",
    "nightly-massive-precheck",
    "nightly-massive-status",
    "bootstrap-massive-backfill",
    "market-snapshot-export",
    "market-snapshot-sync",
    "ml-workspace-refresh",
    "duckdb-sql",
    "duckdb-report",
    "library-search",
    "library-explain",
    "library-build-brief",
    "execute",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")

    import_parser = subparsers.add_parser("import")
    import_parser.add_argument("input_dir", nargs="?", default=commands.DEFAULT_INPUT_DIR)
    import_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    import_parser.add_argument("--schema-path", default=commands.DEFAULT_SCHEMA_PATH)
    import_parser.add_argument("--import-batch-id")
    import_parser.add_argument("--timeframe", default="1d")
    import_parser.add_argument("--source", default="massive_csv")

    backtest_parser = subparsers.add_parser("backtest")
    backtest_parser.add_argument("input_dir")
    backtest_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    backtest_parser.add_argument("--schema-path", default=commands.DEFAULT_SCHEMA_PATH)
    backtest_parser.add_argument("--import-batch-id")
    backtest_parser.add_argument("--timeframe", default="1d")
    backtest_parser.add_argument("--source", default="massive_csv")

    feature_parser = subparsers.add_parser("materialize-feature-set")
    feature_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    feature_parent_group = feature_parser.add_mutually_exclusive_group(required=True)
    feature_parent_group.add_argument("--market-data-parent-id")
    feature_parent_group.add_argument("--canonical-bar-set-id")
    feature_parent_group.add_argument("--import-batch-id")
    feature_parser.add_argument("--feature-spec-id")

    label_parser = subparsers.add_parser("materialize-label-set")
    label_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    label_parent_group = label_parser.add_mutually_exclusive_group(required=True)
    label_parent_group.add_argument("--market-data-parent-id")
    label_parent_group.add_argument("--canonical-bar-set-id")
    label_parent_group.add_argument("--import-batch-id")
    label_parser.add_argument("--label-spec-id")

    inspect_parents_parser = subparsers.add_parser("inspect-cleaned-parents")
    inspect_parents_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)

    history_parser = subparsers.add_parser("assemble-market-history")
    history_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    history_parser.add_argument("--market-data-parent-id", action="append")
    history_parser.add_argument("--canonical-bar-set-id", action="append")
    history_parser.add_argument("--import-batch-id", action="append")

    readiness_parser = subparsers.add_parser("ml-readiness-report")
    readiness_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    readiness_parent_group = readiness_parser.add_mutually_exclusive_group(required=True)
    readiness_parent_group.add_argument("--market-data-parent-id")
    readiness_parent_group.add_argument("--canonical-bar-set-id")
    readiness_parent_group.add_argument("--import-batch-id")
    readiness_parser.add_argument("--feature-spec-id")
    readiness_parser.add_argument("--label-spec-id")

    dataset_parser = subparsers.add_parser("materialize-dataset-build")
    dataset_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    dataset_parser.add_argument("--feature-set-id", required=True)
    dataset_parser.add_argument("--label-set-id", required=True)
    dataset_parser.add_argument("--dataset-spec-id")
    dataset_parser.add_argument("--split-config-id")
    dataset_parser.add_argument("--split-strategy", choices=("latest_holdout",))

    inspect_dataset_parser = subparsers.add_parser("inspect-dataset-build")
    inspect_dataset_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    inspect_dataset_parser.add_argument("--dataset-build-id", required=True)

    training_parser = subparsers.add_parser("run-training")
    training_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    training_parser.add_argument("--dataset-build-id", required=True)
    training_parser.add_argument("--training-spec-id")

    prediction_parser = subparsers.add_parser("run-prediction")
    prediction_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    prediction_parser.add_argument("--model-artifact-id", required=True)
    prediction_parser.add_argument("--dataset-build-id", required=True)
    prediction_parser.add_argument("--prediction-spec-id")

    simulation_parser = subparsers.add_parser("run-simulation")
    simulation_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    simulation_parser.add_argument("--prediction-artifact-id", required=True)
    simulation_parser.add_argument("--simulation-spec-id")

    rule_strategy_parser = subparsers.add_parser("run-rule-strategy")
    rule_strategy_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    rule_strategy_parser.add_argument("--market-data-parent-id", required=True)
    rule_strategy_parser.add_argument(
        "--strategy-variant",
        choices=list_rule_strategy_variants(),
        default=RULE_STRATEGY_BASELINE_VARIANT,
    )
    rule_strategy_parser.add_argument(
        "--evaluation-mode",
        choices=("provisional_full_history", "promotion_walk_forward"),
        default="provisional_full_history",
    )
    rule_strategy_parser.add_argument("--classification-registry-path")
    rule_strategy_parser.add_argument("--classification-overrides-path")
    rule_strategy_parser.add_argument("--prediction-spec-id")
    rule_strategy_parser.add_argument("--simulation-spec-id")

    rule_baseline_parser = subparsers.add_parser("run-rule-baseline")
    rule_baseline_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    rule_baseline_parser.add_argument("--market-data-parent-id", required=True)
    rule_baseline_parser.add_argument(
        "--evaluation-mode",
        choices=("provisional_full_history", "promotion_walk_forward"),
        default="provisional_full_history",
    )
    rule_baseline_parser.add_argument("--classification-registry-path")
    rule_baseline_parser.add_argument("--classification-overrides-path")
    rule_baseline_parser.add_argument("--prediction-spec-id")
    rule_baseline_parser.add_argument("--simulation-spec-id")

    ml_strategy_parser = subparsers.add_parser("run-ml-strategy")
    ml_strategy_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    ml_strategy_parent_group = ml_strategy_parser.add_mutually_exclusive_group(required=True)
    ml_strategy_parent_group.add_argument("--market-data-parent-id")
    ml_strategy_parent_group.add_argument("--canonical-bar-set-id")
    ml_strategy_parent_group.add_argument("--import-batch-id")
    ml_strategy_parser.add_argument("--classification-registry-path")
    ml_strategy_parser.add_argument("--classification-overrides-path")
    ml_strategy_parser.add_argument("--feature-spec-id")
    ml_strategy_parser.add_argument("--label-spec-id")
    ml_strategy_parser.add_argument("--dataset-spec-id")
    ml_strategy_parser.add_argument("--training-spec-id")
    ml_strategy_parser.add_argument("--prediction-spec-id")
    ml_strategy_parser.add_argument("--simulation-spec-id")
    ml_strategy_parser.add_argument(
        "--ml-strategy-variant",
        choices=(
            ML_STRATEGY_OLS_MONTHLY_VARIANT,
            ML_STRATEGY_OLS_MONTHLY_PROXY_VARIANT,
            ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
        ),
        default=ML_STRATEGY_OLS_MONTHLY_VARIANT,
    )

    ml_strategy_promotion_parser = subparsers.add_parser("run-ml-strategy-promotion-eval")
    ml_strategy_promotion_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    ml_strategy_promotion_parent_group = ml_strategy_promotion_parser.add_mutually_exclusive_group(required=True)
    ml_strategy_promotion_parent_group.add_argument("--market-data-parent-id")
    ml_strategy_promotion_parent_group.add_argument("--canonical-bar-set-id")
    ml_strategy_promotion_parent_group.add_argument("--import-batch-id")
    ml_strategy_promotion_parser.add_argument("--classification-registry-path")
    ml_strategy_promotion_parser.add_argument("--classification-overrides-path")
    ml_strategy_promotion_parser.add_argument("--feature-spec-id")
    ml_strategy_promotion_parser.add_argument("--label-spec-id")
    ml_strategy_promotion_parser.add_argument("--dataset-spec-id")
    ml_strategy_promotion_parser.add_argument("--training-spec-id")
    ml_strategy_promotion_parser.add_argument("--prediction-spec-id")
    ml_strategy_promotion_parser.add_argument("--projection-prediction-spec-id")
    ml_strategy_promotion_parser.add_argument("--simulation-spec-id")
    ml_strategy_promotion_parser.add_argument(
        "--ml-strategy-variant",
        choices=list_promotion_candidate_ml_strategy_variants(),
        default=ML_STRATEGY_OLS_ACTION_ALIGNED_MONTHLY_VARIANT,
    )

    ml_pipeline_parser = subparsers.add_parser("ml-pipeline")
    ml_pipeline_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    ml_parent_group = ml_pipeline_parser.add_mutually_exclusive_group(required=True)
    ml_parent_group.add_argument("--canonical-bar-set-id")
    ml_parent_group.add_argument("--import-batch-id")
    ml_pipeline_parser.add_argument("--feature-spec-id")
    ml_pipeline_parser.add_argument("--label-spec-id")
    ml_pipeline_parser.add_argument("--dataset-spec-id")
    ml_pipeline_parser.add_argument("--split-config-id")
    ml_pipeline_parser.add_argument("--training-spec-id")
    ml_pipeline_parser.add_argument("--prediction-spec-id")
    ml_pipeline_parser.add_argument("--simulation-spec-id")

    stage_ticks_parser = subparsers.add_parser("stage-ticks")
    stage_ticks_parser.add_argument("input_path")
    stage_ticks_parser.add_argument("output_dir")
    stage_ticks_parser.add_argument("--ticker-file")
    stage_ticks_parser.add_argument("--semantic-lane", default="marketdate")
    stage_ticks_parser.add_argument("--market-hours-only", action="store_true")
    stage_ticks_parser.add_argument("--engine", choices=("python", "duckdb"), default="python")
    stage_ticks_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    stage_ticks_parser.add_argument("--schema-path", default=commands.DEFAULT_SCHEMA_PATH)
    stage_ticks_parser.add_argument("--import-batch-id")
    stage_ticks_parser.add_argument("--timeframe", default="1d")
    stage_ticks_parser.add_argument("--source", default="massive_tick_bars")

    backtest_ticks_parser = subparsers.add_parser("backtest-ticks")
    backtest_ticks_parser.add_argument("input_path")
    backtest_ticks_parser.add_argument("output_dir")
    backtest_ticks_parser.add_argument("--ticker-file")
    backtest_ticks_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    backtest_ticks_parser.add_argument("--schema-path", default=commands.DEFAULT_SCHEMA_PATH)
    backtest_ticks_parser.add_argument("--import-batch-id")
    backtest_ticks_parser.add_argument("--timeframe", default="1d")
    backtest_ticks_parser.add_argument("--source", default="massive_tick_bars")

    nightly_massive_parser = subparsers.add_parser("nightly-massive")
    nightly_massive_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    nightly_massive_parser.add_argument("--schema-path", default=commands.DEFAULT_SCHEMA_PATH)
    nightly_massive_parser.add_argument("--raw-root", default=commands.DEFAULT_RAW_ROOT)
    nightly_massive_parser.add_argument("--staged-root", default=commands.DEFAULT_STAGED_ROOT)
    nightly_massive_parser.add_argument("--log-root", default=commands.DEFAULT_LOG_ROOT)
    nightly_massive_parser.add_argument("--state-root", default=commands.DEFAULT_STATE_ROOT)
    nightly_massive_parser.add_argument("--remote-root", default=commands.DEFAULT_REMOTE_ROOT)
    nightly_massive_parser.add_argument("--semantic-lane", default=commands.DEFAULT_SEMANTIC_LANE)
    nightly_massive_parser.add_argument("--market-hours-only", action="store_true", default=commands.DEFAULT_MARKET_HOURS_ONLY)
    nightly_massive_parser.add_argument("--import-batch-prefix")
    nightly_massive_parser.add_argument("--retention-days", type=int, default=commands.DEFAULT_RETENTION_DAYS)
    nightly_massive_parser.add_argument("--backlog-trading-days", type=int, default=commands.DEFAULT_BACKLOG_TRADING_DAYS)
    nightly_massive_parser.add_argument("--min-free-gb", type=float, default=commands.DEFAULT_MIN_FREE_GB)

    nightly_precheck_parser = subparsers.add_parser("nightly-massive-precheck")
    nightly_precheck_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    nightly_precheck_parser.add_argument("--raw-root", default=commands.DEFAULT_RAW_ROOT)
    nightly_precheck_parser.add_argument("--staged-root", default=commands.DEFAULT_STAGED_ROOT)
    nightly_precheck_parser.add_argument("--log-root", default=commands.DEFAULT_LOG_ROOT)
    nightly_precheck_parser.add_argument("--semantic-lane", default=commands.DEFAULT_SEMANTIC_LANE)
    nightly_precheck_parser.add_argument("--import-batch-prefix")
    nightly_precheck_parser.add_argument("--backlog-trading-days", type=int, default=commands.DEFAULT_BACKLOG_TRADING_DAYS)
    nightly_precheck_parser.add_argument("--target-trading-days", type=int, default=commands.DEFAULT_READINESS_TRADING_DAYS)
    nightly_precheck_parser.add_argument("--mode", choices=("nightly", "bootstrap"), default="nightly")

    nightly_status_parser = subparsers.add_parser("nightly-massive-status")
    nightly_status_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    nightly_status_parser.add_argument("--raw-root", default=commands.DEFAULT_RAW_ROOT)
    nightly_status_parser.add_argument("--staged-root", default=commands.DEFAULT_STAGED_ROOT)
    nightly_status_parser.add_argument("--log-root", default=commands.DEFAULT_LOG_ROOT)
    nightly_status_parser.add_argument("--state-root", default=commands.DEFAULT_STATE_ROOT)
    nightly_status_parser.add_argument("--semantic-lane", default=commands.DEFAULT_SEMANTIC_LANE)
    nightly_status_parser.add_argument("--import-batch-prefix")
    nightly_status_parser.add_argument("--target-trading-days", type=int, default=commands.DEFAULT_READINESS_TRADING_DAYS)
    nightly_status_parser.add_argument("--min-free-gb", type=float, default=commands.DEFAULT_MIN_FREE_GB)

    bootstrap_parser = subparsers.add_parser("bootstrap-massive-backfill")
    bootstrap_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    bootstrap_parser.add_argument("--schema-path", default=commands.DEFAULT_SCHEMA_PATH)
    bootstrap_parser.add_argument("--raw-root", default=commands.DEFAULT_RAW_ROOT)
    bootstrap_parser.add_argument("--staged-root", default=commands.DEFAULT_STAGED_ROOT)
    bootstrap_parser.add_argument("--log-root", default=commands.DEFAULT_LOG_ROOT)
    bootstrap_parser.add_argument("--state-root", default=commands.DEFAULT_STATE_ROOT)
    bootstrap_parser.add_argument("--remote-root", default=commands.DEFAULT_REMOTE_ROOT)
    bootstrap_parser.add_argument("--semantic-lane", default=commands.DEFAULT_SEMANTIC_LANE)
    bootstrap_parser.add_argument("--market-hours-only", action="store_true", default=commands.DEFAULT_MARKET_HOURS_ONLY)
    bootstrap_parser.add_argument("--import-batch-prefix")
    bootstrap_parser.add_argument("--retention-days", type=int, default=commands.DEFAULT_RETENTION_DAYS)
    bootstrap_parser.add_argument("--target-trading-days", type=int, default=commands.DEFAULT_READINESS_TRADING_DAYS)
    bootstrap_parser.add_argument("--min-free-gb", type=float, default=commands.DEFAULT_MIN_FREE_GB)

    snapshot_export_parser = subparsers.add_parser("market-snapshot-export")
    snapshot_export_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    snapshot_export_parser.add_argument("--snapshot-root", default=commands.DEFAULT_MARKET_SNAPSHOT_ROOT)
    snapshot_export_parser.add_argument("--log-root", default=commands.DEFAULT_LOG_ROOT)
    snapshot_export_parser.add_argument("--source-report-path")
    snapshot_export_parser.add_argument("--skip-if-no-change", action="store_true")

    snapshot_sync_parser = subparsers.add_parser("market-snapshot-sync")
    snapshot_sync_parser.add_argument("--source-snapshot-root", required=True)
    snapshot_sync_parser.add_argument("--cache-root", default=commands.DEFAULT_MARKET_SNAPSHOT_CACHE_ROOT)
    snapshot_sync_parser.add_argument("--snapshot-id")

    workspace_refresh_parser = subparsers.add_parser("ml-workspace-refresh")
    workspace_refresh_parser.add_argument("--cache-root", default=commands.DEFAULT_MARKET_SNAPSHOT_CACHE_ROOT)
    workspace_refresh_parser.add_argument("--workspace-root", default=commands.DEFAULT_ML_WORKSPACE_ROOT)
    workspace_refresh_parser.add_argument("--snapshot-id")

    duckdb_parser = subparsers.add_parser("duckdb-sql")
    duckdb_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    duckdb_parser.add_argument("--catalog-path", default=":memory:")
    duckdb_parser.add_argument("--sql", required=True)

    duckdb_report_parser = subparsers.add_parser("duckdb-report")
    duckdb_report_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    duckdb_report_parser.add_argument("--catalog-path", default=":memory:")
    duckdb_report_parser.add_argument("--report-name", required=True, choices=list_duckdb_reports())

    library_search_parser = subparsers.add_parser("library-search")
    library_search_parser.add_argument("--query", required=True)
    library_search_parser.add_argument("--mode", choices=("lexical", "vector", "hybrid"), default="hybrid")
    library_search_parser.add_argument("--limit", type=int, default=8)
    library_search_parser.add_argument("--chapter-id")
    library_search_parser.add_argument("--concept")
    library_search_parser.add_argument("--library-root")

    library_explain_parser = subparsers.add_parser("library-explain")
    library_explain_parser.add_argument("--query", required=True)
    library_explain_parser.add_argument("--mode", choices=("lexical", "vector", "hybrid"), default="hybrid")
    library_explain_parser.add_argument("--limit", type=int, default=5)
    library_explain_parser.add_argument("--chapter-id")
    library_explain_parser.add_argument("--concept")
    library_explain_parser.add_argument("--library-root")
    library_explain_parser.add_argument("--review-hub-root")

    library_build_brief_parser = subparsers.add_parser("library-build-brief")
    library_build_brief_parser.add_argument("--query", required=True)
    library_build_brief_parser.add_argument("--path")
    library_build_brief_parser.add_argument("--mode", choices=("lexical", "vector", "hybrid"), default="hybrid")
    library_build_brief_parser.add_argument("--limit", type=int, default=5)
    library_build_brief_parser.add_argument("--chapter-id")
    library_build_brief_parser.add_argument("--concept")
    library_build_brief_parser.add_argument("--library-root")
    library_build_brief_parser.add_argument("--review-hub-root")

    execute_parser = subparsers.add_parser("execute")
    execute_subparsers = execute_parser.add_subparsers(dest="execute_command")

    execute_plan_parser = execute_subparsers.add_parser("plan")
    execute_plan_parser.add_argument("--prediction-artifact-id", required=True)
    execute_plan_parser.add_argument("--account-alias", required=True)
    execute_plan_parser.add_argument("--broker", default="fake_paper", choices=("fake_paper", "alpaca", "ibkr"))
    execute_plan_parser.add_argument("--simulation-run-id")
    execute_plan_parser.add_argument("--initial-cash", type=float)
    execute_plan_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)

    execute_validate_parser = execute_subparsers.add_parser("validate")
    execute_validate_parser.add_argument("--execution-run-id", required=True)
    execute_validate_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)

    execute_submit_parser = execute_subparsers.add_parser("submit")
    execute_submit_parser.add_argument("--execution-run-id", required=True)
    execute_submit_parser.add_argument("--broker", required=True, choices=("fake_paper", "alpaca", "ibkr"))
    execute_submit_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)
    execute_submit_parser.add_argument("--force", action="store_true")

    execute_status_parser = execute_subparsers.add_parser("status")
    execute_status_parser.add_argument("--execution-run-id", required=True)
    execute_status_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)

    execute_reconcile_parser = execute_subparsers.add_parser("reconcile")
    execute_reconcile_parser.add_argument("--execution-run-id", required=True)
    execute_reconcile_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)

    execute_cancel_parser = execute_subparsers.add_parser("cancel")
    execute_cancel_parser.add_argument("--execution-run-id", required=True)
    execute_cancel_parser.add_argument("--db-path", default=commands.DEFAULT_DB_PATH)

    execute_readiness_parser = execute_subparsers.add_parser("smoke-readiness")
    execute_readiness_parser.add_argument("--source-db", default=commands.DEFAULT_DB_PATH)
    execute_readiness_parser.add_argument("--parent-id")
    execute_readiness_parser.add_argument(
        "--min-month-end-anchors",
        type=int,
        default=commands.DEFAULT_EXECUTION_SMOKE_MIN_MONTH_END_ANCHORS,
    )
    execute_readiness_parser.add_argument(
        "--min-parent-rows",
        type=int,
        default=commands.DEFAULT_EXECUTION_SMOKE_MIN_PARENT_ROWS,
    )
    execute_readiness_parser.add_argument("--classification-registry-path")

    execute_assembly_plan_parser = execute_subparsers.add_parser("smoke-assembly-plan")
    execute_assembly_plan_parser.add_argument("--source-db", default=commands.DEFAULT_EXECUTION_SMOKE_SIDECAR_DB_PATH)
    execute_assembly_plan_parser.add_argument(
        "--import-batch-prefix",
        default=commands.DEFAULT_EXECUTION_SMOKE_MARKETDATE_IMPORT_BATCH_PREFIX,
    )

    execute_smoke_parser = execute_subparsers.add_parser("smoke-local")
    execute_smoke_parser.add_argument("--source-db", default=commands.DEFAULT_DB_PATH)
    execute_smoke_parser.add_argument("--smoke-root", default=commands.DEFAULT_EXECUTION_SMOKE_ROOT)
    execute_smoke_parser.add_argument("--parent-id")
    execute_smoke_parser.add_argument("--account-alias", default=commands.DEFAULT_EXECUTION_SMOKE_ACCOUNT_ALIAS)
    execute_smoke_parser.add_argument("--initial-cash", type=float, default=commands.DEFAULT_EXECUTION_SMOKE_INITIAL_CASH)
    execute_smoke_parser.add_argument(
        "--min-month-end-anchors",
        type=int,
        default=commands.DEFAULT_EXECUTION_SMOKE_MIN_MONTH_END_ANCHORS,
    )
    execute_smoke_parser.add_argument(
        "--min-parent-rows",
        type=int,
        default=commands.DEFAULT_EXECUTION_SMOKE_MIN_PARENT_ROWS,
    )
    execute_smoke_parser.add_argument("--classification-registry-path")

    return parser


def parse_args(argv: list[str]) -> argparse.Namespace:
    if not argv:
        argv = ["import"]
    elif argv[0] not in COMMAND_NAMES:
        argv = ["import", *argv]
    return build_parser().parse_args(argv)


__all__ = ["COMMAND_NAMES", "build_parser", "parse_args"]
