from __future__ import annotations

import importlib
from pathlib import Path

import app.cli.commands as command_module
import app.main as main_module

cli_main_module = importlib.import_module("app.cli.main")


def test_root_main_delegates_to_cli_entrypoint(monkeypatch) -> None:
    observed: dict[str, bool] = {}

    def fake_cli_main() -> None:
        observed["called"] = True

    monkeypatch.setattr(main_module, "cli_main", fake_cli_main)

    main_module.main()

    assert observed == {"called": True}


def test_cli_main_uses_canonical_market_data_runner_and_default_paths(
    tmp_path: Path,
    monkeypatch,
) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, str] = {}

    def fake_handle_import(args) -> None:
        observed["input_dir"] = args.input_dir
        observed["db_path"] = args.db_path
        observed["schema_path"] = args.schema_path

    monkeypatch.setattr(command_module, "DEFAULT_DB_PATH", str(db_path))
    monkeypatch.setattr(command_module, "DEFAULT_SCHEMA_PATH", "app/db/schema.sql")
    monkeypatch.setattr(cli_main_module, "handle_import", fake_handle_import)

    cli_main_module.main([str(input_dir)])

    assert observed == {
        "input_dir": str(input_dir),
        "db_path": str(db_path),
        "schema_path": "app/db/schema.sql",
    }
    assert db_path.parent.exists()


def test_cli_main_backtest_ticks_routes_through_tick_file_pipeline(
    tmp_path: Path,
    monkeypatch,
) -> None:
    tick_file = tmp_path / "ticks.csv.gz"
    tick_file.write_bytes(b"")
    staging_dir = tmp_path / "staged"
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_backtest_ticks(args) -> None:
        observed["tick_file_path"] = args.input_path
        observed["staging_dir"] = args.output_dir
        observed["db_path"] = args.db_path
        observed["schema_path"] = args.schema_path
        observed["import_batch_id"] = args.import_batch_id
        observed["timeframe"] = args.timeframe
        observed["ticker_file"] = args.ticker_file

    monkeypatch.setattr(cli_main_module, "handle_backtest_ticks", fake_handle_backtest_ticks)

    cli_main_module.main(
        [
            "backtest-ticks",
            str(tick_file),
            str(staging_dir),
            "--db-path",
            str(db_path),
            "--schema-path",
            "app/db/schema.sql",
            "--import-batch-id",
            "main-tick-backtest-001",
        ]
    )

    assert observed == {
        "tick_file_path": str(tick_file),
        "staging_dir": str(staging_dir),
        "db_path": str(db_path),
        "schema_path": "app/db/schema.sql",
        "import_batch_id": "main-tick-backtest-001",
        "timeframe": "1d",
        "ticker_file": None,
    }


def test_cli_main_materialize_feature_set_routes_through_feature_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_materialize_feature_set(args) -> None:
        observed["db_path"] = args.db_path
        observed["import_batch_id"] = args.import_batch_id
        observed["canonical_bar_set_id"] = args.canonical_bar_set_id
        observed["feature_spec_id"] = args.feature_spec_id

    monkeypatch.setattr(cli_main_module, "handle_materialize_feature_set", fake_handle_materialize_feature_set)

    cli_main_module.main(
        [
            "materialize-feature-set",
            "--db-path",
            str(db_path),
            "--import-batch-id",
            "import-001",
            "--feature-spec-id",
            "fspec_default_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "import_batch_id": "import-001",
        "canonical_bar_set_id": None,
        "feature_spec_id": "fspec_default_v1",
    }


def test_cli_main_materialize_label_set_routes_through_label_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_materialize_label_set(args) -> None:
        observed["db_path"] = args.db_path
        observed["canonical_bar_set_id"] = args.canonical_bar_set_id
        observed["import_batch_id"] = args.import_batch_id
        observed["label_spec_id"] = args.label_spec_id

    monkeypatch.setattr(cli_main_module, "handle_materialize_label_set", fake_handle_materialize_label_set)

    cli_main_module.main(
        [
            "materialize-label-set",
            "--db-path",
            str(db_path),
            "--canonical-bar-set-id",
            "cbs_abc123",
            "--label-spec-id",
            "lspec_default_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "canonical_bar_set_id": "cbs_abc123",
        "import_batch_id": None,
        "label_spec_id": "lspec_default_v1",
    }


def test_cli_main_run_rule_baseline_routes_through_baseline_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_run_rule_baseline(args) -> None:
        observed["db_path"] = args.db_path
        observed["market_data_parent_id"] = args.market_data_parent_id
        observed["evaluation_mode"] = args.evaluation_mode
        observed["classification_registry_path"] = args.classification_registry_path
        observed["classification_overrides_path"] = args.classification_overrides_path
        observed["prediction_spec_id"] = args.prediction_spec_id
        observed["simulation_spec_id"] = args.simulation_spec_id

    monkeypatch.setattr(cli_main_module, "handle_run_rule_baseline", fake_handle_run_rule_baseline)

    cli_main_module.main(
        [
            "run-rule-baseline",
            "--db-path",
            str(db_path),
            "--market-data-parent-id",
            "cbs_rule_parent",
            "--evaluation-mode",
            "promotion_walk_forward",
            "--classification-registry-path",
            "/tmp/classification_registry.json",
            "--classification-overrides-path",
            "/tmp/classifications.json",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "market_data_parent_id": "cbs_rule_parent",
        "evaluation_mode": "promotion_walk_forward",
        "classification_registry_path": "/tmp/classification_registry.json",
        "classification_overrides_path": "/tmp/classifications.json",
        "prediction_spec_id": None,
        "simulation_spec_id": None,
    }


def test_cli_main_run_rule_strategy_routes_through_strategy_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_run_rule_strategy(args) -> None:
        observed["db_path"] = args.db_path
        observed["market_data_parent_id"] = args.market_data_parent_id
        observed["strategy_variant"] = args.strategy_variant
        observed["evaluation_mode"] = args.evaluation_mode
        observed["classification_registry_path"] = args.classification_registry_path
        observed["classification_overrides_path"] = args.classification_overrides_path
        observed["prediction_spec_id"] = args.prediction_spec_id
        observed["simulation_spec_id"] = args.simulation_spec_id

    monkeypatch.setattr(cli_main_module, "handle_run_rule_strategy", fake_handle_run_rule_strategy)

    cli_main_module.main(
        [
            "run-rule-strategy",
            "--db-path",
            str(db_path),
            "--market-data-parent-id",
            "cbs_rule_parent",
            "--strategy-variant",
            "momentum_regime_gated_spy_10m_sma_cash_v1",
            "--evaluation-mode",
            "promotion_walk_forward",
            "--classification-registry-path",
            "/tmp/classification_registry.json",
            "--classification-overrides-path",
            "/tmp/classifications.json",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "market_data_parent_id": "cbs_rule_parent",
        "strategy_variant": "momentum_regime_gated_spy_10m_sma_cash_v1",
        "evaluation_mode": "promotion_walk_forward",
        "classification_registry_path": "/tmp/classification_registry.json",
        "classification_overrides_path": "/tmp/classifications.json",
        "prediction_spec_id": None,
        "simulation_spec_id": None,
    }


def test_cli_main_run_rule_strategy_accepts_hysteresis_variant(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_run_rule_strategy(args) -> None:
        observed["strategy_variant"] = args.strategy_variant

    monkeypatch.setattr(cli_main_module, "handle_run_rule_strategy", fake_handle_run_rule_strategy)

    cli_main_module.main(
        [
            "run-rule-strategy",
            "--db-path",
            str(db_path),
            "--market-data-parent-id",
            "cbs_rule_parent",
            "--strategy-variant",
            "momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1",
        ]
    )

    assert observed == {
        "strategy_variant": "momentum_regime_gated_spy_10m_sma_cash_hysteresis_20_30_v1",
    }


def test_cli_main_run_ml_strategy_routes_through_ml_strategy_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_run_ml_strategy(args) -> None:
        observed["db_path"] = args.db_path
        observed["market_data_parent_id"] = args.market_data_parent_id
        observed["canonical_bar_set_id"] = args.canonical_bar_set_id
        observed["import_batch_id"] = args.import_batch_id
        observed["classification_registry_path"] = args.classification_registry_path
        observed["classification_overrides_path"] = args.classification_overrides_path
        observed["feature_spec_id"] = args.feature_spec_id
        observed["label_spec_id"] = args.label_spec_id
        observed["dataset_spec_id"] = args.dataset_spec_id
        observed["training_spec_id"] = args.training_spec_id
        observed["prediction_spec_id"] = args.prediction_spec_id
        observed["simulation_spec_id"] = args.simulation_spec_id
        observed["ml_strategy_variant"] = args.ml_strategy_variant

    monkeypatch.setattr(cli_main_module, "handle_run_ml_strategy", fake_handle_run_ml_strategy)

    cli_main_module.main(
        [
            "run-ml-strategy",
            "--db-path",
            str(db_path),
            "--market-data-parent-id",
            "cbs_ml_parent",
            "--classification-registry-path",
            "/tmp/classification_registry.json",
            "--classification-overrides-path",
            "/tmp/classifications.json",
            "--feature-spec-id",
            "fspec_default_v1",
            "--label-spec-id",
            "lspec_default_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "market_data_parent_id": "cbs_ml_parent",
        "canonical_bar_set_id": None,
        "import_batch_id": None,
        "classification_registry_path": "/tmp/classification_registry.json",
        "classification_overrides_path": "/tmp/classifications.json",
        "feature_spec_id": "fspec_default_v1",
        "label_spec_id": "lspec_default_v1",
        "dataset_spec_id": None,
        "training_spec_id": None,
        "prediction_spec_id": None,
        "simulation_spec_id": None,
        "ml_strategy_variant": "ml_ols_forward_return_5_monthly_top20_long_only_equal_weight_v1",
    }


def test_cli_main_run_ml_strategy_promotion_eval_routes_through_promotion_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_run_ml_strategy_promotion_eval(args) -> None:
        observed["db_path"] = args.db_path
        observed["market_data_parent_id"] = args.market_data_parent_id
        observed["classification_registry_path"] = args.classification_registry_path
        observed["projection_prediction_spec_id"] = args.projection_prediction_spec_id
        observed["simulation_spec_id"] = args.simulation_spec_id
        observed["ml_strategy_variant"] = args.ml_strategy_variant

    monkeypatch.setattr(
        cli_main_module,
        "handle_run_ml_strategy_promotion_eval",
        fake_handle_run_ml_strategy_promotion_eval,
    )

    cli_main_module.main(
        [
            "run-ml-strategy-promotion-eval",
            "--db-path",
            str(db_path),
            "--market-data-parent-id",
            "cbs_ml_parent",
            "--classification-registry-path",
            "/tmp/classification_registry.json",
            "--projection-prediction-spec-id",
            "pspec_projection_v1",
            "--simulation-spec-id",
            "sspec_walk_forward_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "market_data_parent_id": "cbs_ml_parent",
        "classification_registry_path": "/tmp/classification_registry.json",
        "projection_prediction_spec_id": "pspec_projection_v1",
        "simulation_spec_id": "sspec_walk_forward_v1",
        "ml_strategy_variant": "ml_ols_action_hold_monthly_top20_long_only_equal_weight_v1",
    }


def test_cli_main_assemble_market_history_routes_through_history_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_assemble_market_history(args) -> None:
        observed["db_path"] = args.db_path
        observed["canonical_bar_set_id"] = args.canonical_bar_set_id
        observed["import_batch_id"] = args.import_batch_id

    monkeypatch.setattr(cli_main_module, "handle_assemble_market_history", fake_handle_assemble_market_history)

    cli_main_module.main(
        [
            "assemble-market-history",
            "--db-path",
            str(db_path),
            "--canonical-bar-set-id",
            "cbs_first",
            "--canonical-bar-set-id",
            "cbs_second",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "canonical_bar_set_id": ["cbs_first", "cbs_second"],
        "import_batch_id": None,
    }


def test_cli_main_execute_smoke_assembly_plan_routes_through_execution_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "sidecar.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_execute_smoke_assembly_plan(args) -> None:
        observed["source_db"] = args.source_db
        observed["import_batch_prefix"] = args.import_batch_prefix

    monkeypatch.setattr(
        cli_main_module,
        "handle_execute_smoke_assembly_plan",
        fake_handle_execute_smoke_assembly_plan,
    )

    cli_main_module.main(
        [
            "execute",
            "smoke-assembly-plan",
            "--source-db",
            str(db_path),
            "--import-batch-prefix",
            "massive-flatfile-marketdate",
        ]
    )

    assert observed == {
        "source_db": str(db_path),
        "import_batch_prefix": "massive-flatfile-marketdate",
    }


def test_cli_main_library_search_routes_through_library_stage(monkeypatch) -> None:
    observed: dict[str, object] = {}

    def fake_handle_library_search(args) -> None:
        observed["query"] = args.query
        observed["mode"] = args.mode
        observed["chapter_id"] = args.chapter_id
        observed["concept"] = args.concept
        observed["library_root"] = args.library_root

    monkeypatch.setattr(cli_main_module, "handle_library_search", fake_handle_library_search)

    cli_main_module.main(
        [
            "library-search",
            "--query",
            "rayleigh quotient",
            "--mode",
            "lexical",
            "--chapter-id",
            "ch_16",
            "--concept",
            "rayleigh_quotient",
            "--library-root",
            "/tmp/rudedude_library",
        ]
    )

    assert observed == {
        "query": "rayleigh quotient",
        "mode": "lexical",
        "chapter_id": "ch_16",
        "concept": "rayleigh_quotient",
        "library_root": "/tmp/rudedude_library",
    }


def test_cli_main_library_build_brief_routes_through_library_stage(monkeypatch) -> None:
    observed: dict[str, object] = {}

    def fake_handle_library_build_brief(args) -> None:
        observed["query"] = args.query
        observed["path"] = args.path
        observed["review_hub_root"] = args.review_hub_root

    monkeypatch.setattr(cli_main_module, "handle_library_build_brief", fake_handle_library_build_brief)

    cli_main_module.main(
        [
            "library-build-brief",
            "--query",
            "svd",
            "--path",
            "app/math_engine/low_rank.py",
            "--review-hub-root",
            "/tmp/review_hub",
        ]
    )

    assert observed == {
        "query": "svd",
        "path": "app/math_engine/low_rank.py",
        "review_hub_root": "/tmp/review_hub",
    }


def test_cli_main_ml_readiness_report_routes_through_readiness_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_ml_readiness_report(args) -> None:
        observed["db_path"] = args.db_path
        observed["market_data_parent_id"] = args.market_data_parent_id
        observed["feature_spec_id"] = args.feature_spec_id
        observed["label_spec_id"] = args.label_spec_id

    monkeypatch.setattr(cli_main_module, "handle_ml_readiness_report", fake_handle_ml_readiness_report)

    cli_main_module.main(
        [
            "ml-readiness-report",
            "--db-path",
            str(db_path),
            "--market-data-parent-id",
            "mhs_abc123",
            "--feature-spec-id",
            "fspec_default_v1",
            "--label-spec-id",
            "lspec_default_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "market_data_parent_id": "mhs_abc123",
        "feature_spec_id": "fspec_default_v1",
        "label_spec_id": "lspec_default_v1",
    }


def test_cli_main_inspect_cleaned_parents_routes_through_parent_inspection(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_inspect_cleaned_parents(args) -> None:
        observed["db_path"] = args.db_path

    monkeypatch.setattr(cli_main_module, "handle_inspect_cleaned_parents", fake_handle_inspect_cleaned_parents)

    cli_main_module.main(
        [
            "inspect-cleaned-parents",
            "--db-path",
            str(db_path),
        ]
    )

    assert observed == {"db_path": str(db_path)}


def test_cli_main_materialize_dataset_build_routes_through_dataset_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_materialize_dataset_build(args) -> None:
        observed["db_path"] = args.db_path
        observed["feature_set_id"] = args.feature_set_id
        observed["label_set_id"] = args.label_set_id
        observed["dataset_spec_id"] = args.dataset_spec_id
        observed["split_config_id"] = args.split_config_id
        observed["split_strategy"] = args.split_strategy

    monkeypatch.setattr(cli_main_module, "handle_materialize_dataset_build", fake_handle_materialize_dataset_build)

    cli_main_module.main(
        [
            "materialize-dataset-build",
            "--db-path",
            str(db_path),
            "--feature-set-id",
            "fset_abc123",
            "--label-set-id",
            "lset_def456",
            "--dataset-spec-id",
            "dspec_default_v1",
            "--split-config-id",
            "splitcfg_default_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "feature_set_id": "fset_abc123",
        "label_set_id": "lset_def456",
        "dataset_spec_id": "dspec_default_v1",
        "split_config_id": "splitcfg_default_v1",
        "split_strategy": None,
    }


def test_cli_main_inspect_dataset_build_routes_through_dataset_inspection(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_inspect_dataset_build(args) -> None:
        observed["db_path"] = args.db_path
        observed["dataset_build_id"] = args.dataset_build_id

    monkeypatch.setattr(cli_main_module, "handle_inspect_dataset_build", fake_handle_inspect_dataset_build)

    cli_main_module.main(
        [
            "inspect-dataset-build",
            "--db-path",
            str(db_path),
            "--dataset-build-id",
            "dbld_abc123",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "dataset_build_id": "dbld_abc123",
    }


def test_cli_main_run_training_routes_through_training_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_run_training(args) -> None:
        observed["db_path"] = args.db_path
        observed["dataset_build_id"] = args.dataset_build_id
        observed["training_spec_id"] = args.training_spec_id

    monkeypatch.setattr(cli_main_module, "handle_run_training", fake_handle_run_training)

    cli_main_module.main(
        [
            "run-training",
            "--db-path",
            str(db_path),
            "--dataset-build-id",
            "dbld_abc123",
            "--training-spec-id",
            "tspec_default_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "dataset_build_id": "dbld_abc123",
        "training_spec_id": "tspec_default_v1",
    }


def test_cli_main_run_prediction_routes_through_prediction_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_run_prediction(args) -> None:
        observed["db_path"] = args.db_path
        observed["model_artifact_id"] = args.model_artifact_id
        observed["dataset_build_id"] = args.dataset_build_id
        observed["prediction_spec_id"] = args.prediction_spec_id

    monkeypatch.setattr(cli_main_module, "handle_run_prediction", fake_handle_run_prediction)

    cli_main_module.main(
        [
            "run-prediction",
            "--db-path",
            str(db_path),
            "--model-artifact-id",
            "mart_abc123",
            "--dataset-build-id",
            "dbld_abc123",
            "--prediction-spec-id",
            "pspec_default_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "model_artifact_id": "mart_abc123",
        "dataset_build_id": "dbld_abc123",
        "prediction_spec_id": "pspec_default_v1",
    }


def test_cli_main_run_simulation_routes_through_simulation_stage(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_run_simulation(args) -> None:
        observed["db_path"] = args.db_path
        observed["prediction_artifact_id"] = args.prediction_artifact_id
        observed["simulation_spec_id"] = args.simulation_spec_id

    monkeypatch.setattr(cli_main_module, "handle_run_simulation", fake_handle_run_simulation)

    cli_main_module.main(
        [
            "run-simulation",
            "--db-path",
            str(db_path),
            "--prediction-artifact-id",
            "part_abc123",
            "--simulation-spec-id",
            "sspec_default_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "prediction_artifact_id": "part_abc123",
        "simulation_spec_id": "sspec_default_v1",
    }


def test_cli_main_ml_pipeline_routes_through_local_ml_pipeline(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_ml_pipeline(args) -> None:
        observed["db_path"] = args.db_path
        observed["import_batch_id"] = args.import_batch_id
        observed["canonical_bar_set_id"] = args.canonical_bar_set_id
        observed["feature_spec_id"] = args.feature_spec_id
        observed["simulation_spec_id"] = args.simulation_spec_id

    monkeypatch.setattr(cli_main_module, "handle_ml_pipeline", fake_handle_ml_pipeline)

    cli_main_module.main(
        [
            "ml-pipeline",
            "--db-path",
            str(db_path),
            "--import-batch-id",
            "import-ml-001",
            "--feature-spec-id",
            "fspec_default_v1",
            "--simulation-spec-id",
            "sspec_default_v1",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "import_batch_id": "import-ml-001",
        "canonical_bar_set_id": None,
        "feature_spec_id": "fspec_default_v1",
        "simulation_spec_id": "sspec_default_v1",
    }


def test_cli_main_stage_ticks_routes_staging_filters_and_lane(
    tmp_path: Path,
    monkeypatch,
) -> None:
    tick_file = tmp_path / "ticks.csv.gz"
    tick_file.write_bytes(b"")
    staging_dir = tmp_path / "staged"
    ticker_file = tmp_path / "tickers.txt"
    ticker_file.write_text("A\n", encoding="utf-8")
    observed: dict[str, object] = {}

    def fake_handle_stage_ticks(args) -> None:
        observed["input_path"] = args.input_path
        observed["output_dir"] = args.output_dir
        observed["ticker_file"] = args.ticker_file
        observed["semantic_lane"] = args.semantic_lane
        observed["market_hours_only"] = args.market_hours_only
        observed["engine"] = args.engine

    monkeypatch.setattr(cli_main_module, "handle_stage_ticks", fake_handle_stage_ticks)

    cli_main_module.main(
        [
            "stage-ticks",
            str(tick_file),
            str(staging_dir),
            "--ticker-file",
            str(ticker_file),
            "--semantic-lane",
            "marketdate",
            "--market-hours-only",
            "--engine",
            "duckdb",
        ]
    )

    assert observed == {
        "input_path": str(tick_file),
        "output_dir": str(staging_dir),
        "ticker_file": str(ticker_file),
        "semantic_lane": "marketdate",
        "market_hours_only": True,
        "engine": "duckdb",
    }


def test_cli_main_duckdb_sql_routes_through_duckdb_query_layer(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, str] = {}

    def fake_handle_duckdb_sql(args) -> None:
        observed["db_path"] = args.db_path
        observed["sql"] = args.sql
        observed["catalog_path"] = args.catalog_path

    monkeypatch.setattr(cli_main_module, "handle_duckdb_sql", fake_handle_duckdb_sql)

    cli_main_module.main(
        [
            "duckdb-sql",
            "--db-path",
            str(db_path),
            "--sql",
            "SELECT COUNT(*) AS row_count FROM rudedude_sqlite.price_bars",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "sql": "SELECT COUNT(*) AS row_count FROM rudedude_sqlite.price_bars",
        "catalog_path": ":memory:",
    }


def test_cli_main_nightly_massive_routes_through_runner(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_nightly_massive(args) -> None:
        observed["db_path"] = args.db_path
        observed["retention_days"] = args.retention_days
        observed["backlog_trading_days"] = args.backlog_trading_days
        observed["min_free_gb"] = args.min_free_gb

    monkeypatch.setattr(cli_main_module, "handle_nightly_massive", fake_handle_nightly_massive)

    cli_main_module.main(
        [
            "nightly-massive",
            "--db-path",
            str(db_path),
            "--retention-days",
            "7",
            "--backlog-trading-days",
            "10",
            "--min-free-gb",
            "100",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "retention_days": 7,
        "backlog_trading_days": 10,
        "min_free_gb": 100.0,
    }


def test_cli_main_nightly_massive_status_routes_through_status_builder(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_nightly_massive_status(args) -> None:
        observed["db_path"] = args.db_path
        observed["target_trading_days"] = args.target_trading_days
        observed["min_free_gb"] = args.min_free_gb

    monkeypatch.setattr(cli_main_module, "handle_nightly_massive_status", fake_handle_nightly_massive_status)

    cli_main_module.main(
        [
            "nightly-massive-status",
            "--db-path",
            str(db_path),
            "--target-trading-days",
            "60",
            "--min-free-gb",
            "100",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "target_trading_days": 60,
        "min_free_gb": 100.0,
    }


def test_cli_main_nightly_massive_precheck_routes_through_precheck_builder(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_nightly_massive_precheck(args) -> None:
        observed["db_path"] = args.db_path
        observed["backlog_trading_days"] = args.backlog_trading_days
        observed["target_trading_days"] = args.target_trading_days
        observed["mode"] = args.mode

    monkeypatch.setattr(cli_main_module, "handle_nightly_massive_precheck", fake_handle_nightly_massive_precheck)

    cli_main_module.main(
        [
            "nightly-massive-precheck",
            "--db-path",
            str(db_path),
            "--backlog-trading-days",
            "10",
            "--target-trading-days",
            "60",
            "--mode",
            "bootstrap",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "backlog_trading_days": 10,
        "target_trading_days": 60,
        "mode": "bootstrap",
    }


def test_cli_main_market_snapshot_export_routes_through_snapshot_export(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_market_snapshot_export(args) -> None:
        observed["db_path"] = args.db_path
        observed["snapshot_root"] = args.snapshot_root
        observed["skip_if_no_change"] = args.skip_if_no_change

    monkeypatch.setattr(cli_main_module, "handle_market_snapshot_export", fake_handle_market_snapshot_export)

    cli_main_module.main(
        [
            "market-snapshot-export",
            "--db-path",
            str(db_path),
            "--snapshot-root",
            str(tmp_path / "snapshots"),
            "--skip-if-no-change",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "snapshot_root": str(tmp_path / "snapshots"),
        "skip_if_no_change": True,
    }


def test_cli_main_market_snapshot_sync_routes_through_snapshot_sync(
    tmp_path: Path,
    monkeypatch,
) -> None:
    observed: dict[str, object] = {}

    def fake_handle_market_snapshot_sync(args) -> None:
        observed["source_snapshot_root"] = args.source_snapshot_root
        observed["cache_root"] = args.cache_root
        observed["snapshot_id"] = args.snapshot_id

    monkeypatch.setattr(cli_main_module, "handle_market_snapshot_sync", fake_handle_market_snapshot_sync)

    cli_main_module.main(
        [
            "market-snapshot-sync",
            "--source-snapshot-root",
            "ingest:/srv/rudedude/market_snapshots",
            "--cache-root",
            str(tmp_path / "cache"),
            "--snapshot-id",
            "msnap_20260405T000000Z",
        ]
    )

    assert observed == {
        "source_snapshot_root": "ingest:/srv/rudedude/market_snapshots",
        "cache_root": str(tmp_path / "cache"),
        "snapshot_id": "msnap_20260405T000000Z",
    }


def test_cli_main_ml_workspace_refresh_routes_through_workspace_refresh(
    tmp_path: Path,
    monkeypatch,
) -> None:
    observed: dict[str, object] = {}

    def fake_handle_ml_workspace_refresh(args) -> None:
        observed["cache_root"] = args.cache_root
        observed["workspace_root"] = args.workspace_root
        observed["snapshot_id"] = args.snapshot_id

    monkeypatch.setattr(cli_main_module, "handle_ml_workspace_refresh", fake_handle_ml_workspace_refresh)

    cli_main_module.main(
        [
            "ml-workspace-refresh",
            "--cache-root",
            str(tmp_path / "cache"),
            "--workspace-root",
            str(tmp_path / "workspaces"),
            "--snapshot-id",
            "msnap_20260405T000000Z",
        ]
    )

    assert observed == {
        "cache_root": str(tmp_path / "cache"),
        "workspace_root": str(tmp_path / "workspaces"),
        "snapshot_id": "msnap_20260405T000000Z",
    }


def test_cli_main_bootstrap_massive_backfill_routes_through_runner(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, object] = {}

    def fake_handle_bootstrap_massive_backfill(args) -> None:
        observed["db_path"] = args.db_path
        observed["retention_days"] = args.retention_days
        observed["target_trading_days"] = args.target_trading_days
        observed["min_free_gb"] = args.min_free_gb

    monkeypatch.setattr(cli_main_module, "handle_bootstrap_massive_backfill", fake_handle_bootstrap_massive_backfill)

    cli_main_module.main(
        [
            "bootstrap-massive-backfill",
            "--db-path",
            str(db_path),
            "--retention-days",
            "7",
            "--target-trading-days",
            "60",
            "--min-free-gb",
            "100",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "retention_days": 7,
        "target_trading_days": 60,
        "min_free_gb": 100.0,
    }


def test_cli_main_duckdb_report_routes_through_duckdb_report_layer(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, str] = {}

    def fake_handle_duckdb_report(args) -> None:
        observed["db_path"] = args.db_path
        observed["report_name"] = args.report_name
        observed["catalog_path"] = args.catalog_path

    monkeypatch.setattr(cli_main_module, "handle_duckdb_report", fake_handle_duckdb_report)

    cli_main_module.main(
        [
            "duckdb-report",
            "--db-path",
            str(db_path),
            "--report-name",
            "import_quality",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "report_name": "import_quality",
        "catalog_path": ":memory:",
    }


def test_cli_main_duckdb_report_accepts_market_data_daily_universe_eligibility(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, str] = {}

    def fake_handle_duckdb_report(args) -> None:
        observed["db_path"] = args.db_path
        observed["report_name"] = args.report_name
        observed["catalog_path"] = args.catalog_path

    monkeypatch.setattr(cli_main_module, "handle_duckdb_report", fake_handle_duckdb_report)

    cli_main_module.main(
        [
            "duckdb-report",
            "--db-path",
            str(db_path),
            "--report-name",
            "market_data_daily_universe_eligibility",
        ]
    )

    assert observed == {
        "db_path": str(db_path),
        "report_name": "market_data_daily_universe_eligibility",
        "catalog_path": ":memory:",
    }
