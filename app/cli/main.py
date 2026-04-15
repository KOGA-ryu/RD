from __future__ import annotations

import sys

from app.cli.commands import (
    ensure_command_paths,
    handle_assemble_market_history,
    handle_backtest,
    handle_backtest_ticks,
    handle_bootstrap_massive_backfill,
    handle_duckdb_report,
    handle_duckdb_sql,
    handle_execute_cancel,
    handle_execute_plan,
    handle_execute_reconcile,
    handle_execute_smoke_assembly_plan,
    handle_execute_smoke_local,
    handle_execute_smoke_readiness,
    handle_execute_status,
    handle_execute_submit,
    handle_execute_validate,
    handle_import,
    handle_materialize_dataset_build,
    handle_materialize_feature_set,
    handle_materialize_label_set,
    handle_inspect_cleaned_parents,
    handle_inspect_dataset_build,
    handle_library_build_brief,
    handle_library_explain,
    handle_library_search,
    handle_market_snapshot_export,
    handle_market_snapshot_sync,
    handle_ml_pipeline,
    handle_run_ml_strategy,
    handle_run_ml_strategy_promotion_eval,
    handle_ml_readiness_report,
    handle_ml_workspace_refresh,
    handle_nightly_massive,
    handle_nightly_massive_precheck,
    handle_nightly_massive_status,
    handle_run_prediction,
    handle_run_rule_baseline,
    handle_run_rule_strategy,
    handle_run_simulation,
    handle_run_training,
    handle_stage_ticks,
)
from app.cli.parser import parse_args


def main(argv: list[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    ensure_command_paths(args)

    if args.command == "backtest":
        handle_backtest(args)
        return
    if args.command == "materialize-feature-set":
        handle_materialize_feature_set(args)
        return
    if args.command == "materialize-label-set":
        handle_materialize_label_set(args)
        return
    if args.command == "inspect-cleaned-parents":
        handle_inspect_cleaned_parents(args)
        return
    if args.command == "assemble-market-history":
        handle_assemble_market_history(args)
        return
    if args.command == "ml-readiness-report":
        handle_ml_readiness_report(args)
        return
    if args.command == "materialize-dataset-build":
        handle_materialize_dataset_build(args)
        return
    if args.command == "inspect-dataset-build":
        handle_inspect_dataset_build(args)
        return
    if args.command == "run-training":
        handle_run_training(args)
        return
    if args.command == "run-prediction":
        handle_run_prediction(args)
        return
    if args.command == "run-simulation":
        handle_run_simulation(args)
        return
    if args.command == "run-rule-strategy":
        handle_run_rule_strategy(args)
        return
    if args.command == "run-rule-baseline":
        handle_run_rule_baseline(args)
        return
    if args.command == "ml-pipeline":
        handle_ml_pipeline(args)
        return
    if args.command == "run-ml-strategy":
        handle_run_ml_strategy(args)
        return
    if args.command == "run-ml-strategy-promotion-eval":
        handle_run_ml_strategy_promotion_eval(args)
        return
    if args.command == "backtest-ticks":
        handle_backtest_ticks(args)
        return
    if args.command == "stage-ticks":
        handle_stage_ticks(args)
        return
    if args.command == "nightly-massive":
        handle_nightly_massive(args)
        return
    if args.command == "nightly-massive-precheck":
        handle_nightly_massive_precheck(args)
        return
    if args.command == "nightly-massive-status":
        handle_nightly_massive_status(args)
        return
    if args.command == "bootstrap-massive-backfill":
        handle_bootstrap_massive_backfill(args)
        return
    if args.command == "market-snapshot-export":
        handle_market_snapshot_export(args)
        return
    if args.command == "market-snapshot-sync":
        handle_market_snapshot_sync(args)
        return
    if args.command == "ml-workspace-refresh":
        handle_ml_workspace_refresh(args)
        return
    if args.command == "duckdb-sql":
        handle_duckdb_sql(args)
        return
    if args.command == "duckdb-report":
        handle_duckdb_report(args)
        return
    if args.command == "library-search":
        handle_library_search(args)
        return
    if args.command == "library-explain":
        handle_library_explain(args)
        return
    if args.command == "library-build-brief":
        handle_library_build_brief(args)
        return
    if args.command == "execute":
        if args.execute_command == "plan":
            handle_execute_plan(args)
            return
        if args.execute_command == "validate":
            handle_execute_validate(args)
            return
        if args.execute_command == "submit":
            handle_execute_submit(args)
            return
        if args.execute_command == "status":
            handle_execute_status(args)
            return
        if args.execute_command == "reconcile":
            handle_execute_reconcile(args)
            return
        if args.execute_command == "cancel":
            handle_execute_cancel(args)
            return
        if args.execute_command == "smoke-readiness":
            handle_execute_smoke_readiness(args)
            return
        if args.execute_command == "smoke-assembly-plan":
            handle_execute_smoke_assembly_plan(args)
            return
        if args.execute_command == "smoke-local":
            handle_execute_smoke_local(args)
            return
        raise SystemExit("execute subcommand is required")

    handle_import(args)


__all__ = ["main"]
