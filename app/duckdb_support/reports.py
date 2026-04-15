from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from app.artifact_paths import get_artifact_glob
from app.duckdb_support.query import run_duckdb_sql
from app.market_data.backtesting_policy import DEFAULT_COST_SCENARIOS
from app.market_data import (
    build_all_market_data_parent_promotion_readiness,
    build_all_market_data_parent_ml_strategy_promotion_readiness,
    build_all_market_data_parent_coverage_incidents,
    build_all_market_data_parent_daily_universe_eligibility,
    build_all_market_data_parent_window_manifests,
    build_all_market_data_parent_cost_scaffolds,
    inspect_market_data_classification_registry_summary,
    inspect_market_snapshot_status,
    inspect_all_market_data_parent_truth,
    list_market_data_parent_rows_by_id,
)
from app.market_data.classification_registry import list_classification_registry_provenance_issues
from app.ml_strategy_registry import (
    get_ml_strategy_profile,
    resolve_ml_promotion_lane_fields,
    resolve_ml_simulation_provenance,
    resolve_ml_strategy_variant,
)
from app.predictions.artifacts import get_prediction_artifact_manifest, list_prediction_artifact_rows
from app.rule_strategy_registry import (
    resolve_rule_promotion_lane_fields,
    resolve_rule_strategy_variant,
    resolve_simulation_research_provenance,
)
from app.rule_strategy_promotion import resolve_promotion_status
from app.rule_selection import resolve_ranked_basket_selection
from app.simulation.artifacts import (
    get_simulation_artifact_root,
    get_simulation_run_manifest,
    list_simulation_decision_payloads,
    get_simulation_summary_metrics_payload,
    list_simulation_fill_payloads,
    list_simulation_portfolio_payloads,
)


REPORT_SQL: dict[str, str] = {
    "import_quality": """
        SELECT
            import_batch_id,
            source,
            timeframe,
            status,
            files_discovered,
            rows_parsed,
            rows_valid,
            rows_invalid,
            rows_inserted,
            rows_duplicates_skipped,
            completed_at
        FROM rudedude_sqlite.import_runs
        ORDER BY completed_at DESC, import_batch_id DESC
    """,
    "feature_label_coverage": """
        WITH feature_counts AS (
            SELECT
                feature_set_id,
                COUNT(*) AS feature_row_count,
                MIN(as_of_ts) AS feature_min_as_of_ts,
                MAX(as_of_ts) AS feature_max_as_of_ts
            FROM rudedude_sqlite.feature_rows
            GROUP BY feature_set_id
        ),
        label_counts AS (
            SELECT
                label_set_id,
                COUNT(*) AS label_row_count,
                MIN(as_of_ts) AS label_min_as_of_ts,
                MAX(as_of_ts) AS label_max_as_of_ts
            FROM rudedude_sqlite.label_rows
            GROUP BY label_set_id
        ),
        dataset_counts AS (
            SELECT
                dataset_build_id,
                COUNT(*) AS dataset_row_count,
                MIN(as_of_ts) AS dataset_min_as_of_ts,
                MAX(as_of_ts) AS dataset_max_as_of_ts
            FROM rudedude_sqlite.dataset_primary_rows
            GROUP BY dataset_build_id
        )
        SELECT
            ma_feature.summary_json::JSON->>'canonical_bar_set_id' AS canonical_bar_set_id,
            ma_feature.typed_id AS feature_set_id,
            ma_label.typed_id AS label_set_id,
            ma_dataset.typed_id AS dataset_build_id,
            feature_counts.feature_row_count,
            label_counts.label_row_count,
            dataset_counts.dataset_row_count,
            feature_counts.feature_min_as_of_ts,
            feature_counts.feature_max_as_of_ts,
            label_counts.label_min_as_of_ts,
            label_counts.label_max_as_of_ts,
            dataset_counts.dataset_min_as_of_ts,
            dataset_counts.dataset_max_as_of_ts
        FROM rudedude_sqlite.registry_entries AS ma_dataset
        LEFT JOIN rudedude_sqlite.parent_edges AS pe_feature
            ON pe_feature.child_typed_id = ma_dataset.typed_id
           AND pe_feature.parent_role = 'feature_set_id'
        LEFT JOIN rudedude_sqlite.parent_edges AS pe_label
            ON pe_label.child_typed_id = ma_dataset.typed_id
           AND pe_label.parent_role = 'label_set_id'
        LEFT JOIN rudedude_sqlite.registry_entries AS ma_feature
            ON ma_feature.typed_id = pe_feature.parent_typed_id
        LEFT JOIN rudedude_sqlite.registry_entries AS ma_label
            ON ma_label.typed_id = pe_label.parent_typed_id
        LEFT JOIN feature_counts
            ON feature_counts.feature_set_id = ma_feature.typed_id
        LEFT JOIN label_counts
            ON label_counts.label_set_id = ma_label.typed_id
        LEFT JOIN dataset_counts
            ON dataset_counts.dataset_build_id = ma_dataset.typed_id
        WHERE ma_dataset.object_class = 'dataset_build'
        ORDER BY dataset_build_id DESC
    """,
    "prediction_coverage": """
        SELECT
            pa.prediction_artifact_id,
            pa.dataset_build_id,
            pa.model_artifact_id,
            pa.row_count_total,
            pa.excluded_membership_count_total,
            pr.fold_id,
            pr.split_name,
            COUNT(*) AS row_count_for_fold_split,
            MIN(pr.as_of_ts) AS min_as_of_ts,
            MAX(pr.as_of_ts) AS max_as_of_ts
        FROM rudedude_sqlite.prediction_artifacts AS pa
        JOIN rudedude_sqlite.prediction_rows AS pr
            ON pr.prediction_artifact_id = pa.prediction_artifact_id
        GROUP BY
            pa.prediction_artifact_id,
            pa.dataset_build_id,
            pa.model_artifact_id,
            pa.row_count_total,
            pa.excluded_membership_count_total,
            pa.created_at,
            pr.fold_id,
            pr.split_name
        ORDER BY pa.created_at DESC, pa.prediction_artifact_id DESC, pr.fold_id, pr.split_name
    """,
    "simulation_summary": """
        SELECT
            sr.simulation_run_id,
            sr.prediction_artifact_id,
            sr.row_count_input,
            sr.row_count_selected,
            sr.decision_count_total,
            sr.fill_count_total,
            sr.trade_count_total,
            MAX(CASE WHEN ssm.metric_name = 'ending_equity' THEN ssm.metric_value END) AS ending_equity,
            MAX(CASE WHEN ssm.metric_name = 'total_return' THEN ssm.metric_value END) AS total_return,
            sr.run_completed_at
        FROM rudedude_sqlite.simulation_runs AS sr
        LEFT JOIN rudedude_sqlite.simulation_summary_metrics AS ssm
            ON ssm.simulation_run_id = sr.simulation_run_id
        GROUP BY
            sr.simulation_run_id,
            sr.prediction_artifact_id,
            sr.row_count_input,
            sr.row_count_selected,
            sr.decision_count_total,
            sr.fill_count_total,
            sr.trade_count_total,
            sr.run_completed_at
        ORDER BY sr.run_completed_at DESC, sr.simulation_run_id DESC
    """,
}

ARTIFACT_REPORT_BUILDERS: dict[str, callable[[str], str]] = {
    "artifact_feature_manifests": lambda db_path: f"""
        SELECT
            feature_set_id,
            canonical_bar_set_id,
            timeframe,
            source_observation_count,
            emitted_row_count,
            excluded_row_count_total,
            build_completed_at
        FROM read_json_auto('{_escape_path_for_sql(_artifact_glob(db_path, "feature_store_artifacts/feature_sets/*/manifest.json"))}')
        ORDER BY build_completed_at DESC, feature_set_id DESC
    """,
    "artifact_prediction_rows": lambda db_path: f"""
        SELECT
            prediction_artifact_id,
            fold_id,
            split_name,
            COUNT(*) AS row_count,
            strftime(MIN(as_of_ts), '%Y-%m-%dT%H:%M:%SZ') AS min_as_of_ts,
            strftime(MAX(as_of_ts), '%Y-%m-%dT%H:%M:%SZ') AS max_as_of_ts,
            strftime(MIN(prediction_available_ts), '%Y-%m-%dT%H:%M:%SZ') AS min_prediction_available_ts,
            strftime(MAX(prediction_available_ts), '%Y-%m-%dT%H:%M:%SZ') AS max_prediction_available_ts
        FROM read_json_auto(
            '{_escape_path_for_sql(_artifact_glob(db_path, "prediction_artifacts/prediction_artifacts/*/rows.jsonl"))}',
            format='newline_delimited'
        )
        GROUP BY prediction_artifact_id, fold_id, split_name
        ORDER BY prediction_artifact_id DESC, fold_id, split_name
    """,
    "artifact_simulation_fills": lambda db_path: f"""
        SELECT
            ticker,
            timeframe,
            COUNT(*) AS fill_count,
            strftime(MIN(fill_ts), '%Y-%m-%dT%H:%M:%SZ') AS first_fill_ts,
            strftime(MAX(fill_ts), '%Y-%m-%dT%H:%M:%SZ') AS last_fill_ts,
            SUM(fill_notional::DOUBLE) AS total_fill_notional
        FROM read_json_auto(
            '{_escape_path_for_sql(_artifact_glob(db_path, "simulation_artifacts/simulation_runs/*/fill_log.jsonl"))}',
            format='newline_delimited'
        )
        GROUP BY ticker, timeframe
        ORDER BY ticker, timeframe
    """,
}

PYTHON_REPORT_BUILDERS: dict[str, Callable[[str], list[dict[str, Any]]]] = {
    "market_data_classification_registry_summary": lambda db_path: [inspect_market_data_classification_registry_summary()],
    "market_data_cost_scaffold": lambda db_path: build_all_market_data_parent_cost_scaffolds(db_path=db_path),
    "market_data_coverage_incidents": lambda db_path: build_all_market_data_parent_coverage_incidents(db_path=db_path),
    "market_data_daily_universe_eligibility": lambda db_path: build_all_market_data_parent_daily_universe_eligibility(db_path=db_path),
    "market_data_parent_ml_strategy_promotion_readiness": lambda db_path: build_all_market_data_parent_ml_strategy_promotion_readiness(db_path=db_path),
    "market_data_parent_promotion_readiness": lambda db_path: build_all_market_data_parent_promotion_readiness(db_path=db_path),
    "market_data_parent_truth": lambda db_path: inspect_all_market_data_parent_truth(db_path=db_path),
    "market_data_parent_window_manifests": lambda db_path: build_all_market_data_parent_window_manifests(db_path=db_path),
    "market_data_snapshot_status": lambda db_path: [inspect_market_snapshot_status(db_path=db_path)],
    "rule_strategy_benchmark_comparison": lambda db_path: _build_rule_strategy_benchmark_comparison_rows(db_path),
    "rule_strategy_cost_sensitivity": lambda db_path: _build_rule_strategy_cost_sensitivity_rows(db_path),
    "rule_strategy_fold_metrics": lambda db_path: _build_rule_strategy_fold_metric_rows(db_path),
    "rule_strategy_promotion_summary": lambda db_path: _build_rule_strategy_promotion_summary_rows(db_path),
    "rule_strategy_rebalance_summary": lambda db_path: _build_rule_strategy_rebalance_summary_rows(db_path),
    "rule_strategy_regime_summary": lambda db_path: _build_rule_strategy_regime_summary_rows(db_path),
    "rule_strategy_turnover_policy_summary": lambda db_path: _build_rule_strategy_turnover_policy_summary_rows(db_path),
    "rule_strategy_turnover_summary": lambda db_path: _build_rule_strategy_turnover_summary_rows(db_path),
    "rule_strategy_walk_forward_summary": lambda db_path: _build_rule_strategy_walk_forward_summary_rows(db_path),
    "rule_baseline_benchmark_comparison": lambda db_path: _build_rule_strategy_benchmark_comparison_rows(db_path, strategy_variant="momentum_baseline_v1"),
    "rule_baseline_cost_sensitivity": lambda db_path: _build_rule_strategy_cost_sensitivity_rows(db_path, strategy_variant="momentum_baseline_v1"),
    "rule_baseline_fold_metrics": lambda db_path: _build_rule_strategy_fold_metric_rows(db_path, strategy_variant="momentum_baseline_v1"),
    "rule_baseline_promotion_summary": lambda db_path: _build_rule_strategy_promotion_summary_rows(db_path, strategy_variant="momentum_baseline_v1"),
    "rule_baseline_rebalance_summary": lambda db_path: _build_rule_strategy_rebalance_summary_rows(db_path, strategy_variant="momentum_baseline_v1"),
    "rule_baseline_turnover_summary": lambda db_path: _build_rule_strategy_turnover_summary_rows(db_path, strategy_variant="momentum_baseline_v1"),
    "rule_baseline_walk_forward_summary": lambda db_path: _build_rule_strategy_walk_forward_summary_rows(db_path, strategy_variant="momentum_baseline_v1"),
    "ml_strategy_rebalance_summary": lambda db_path: _build_ml_strategy_rebalance_summary_rows(db_path),
    "ml_strategy_turnover_summary": lambda db_path: _build_ml_strategy_turnover_summary_rows(db_path),
    "ml_strategy_benchmark_comparison": lambda db_path: _build_ml_strategy_benchmark_comparison_rows(db_path),
    "ml_strategy_cost_sensitivity": lambda db_path: _build_ml_strategy_cost_sensitivity_rows(db_path),
    "ml_strategy_latest_holdout_summary": lambda db_path: _build_ml_strategy_latest_holdout_summary_rows(db_path),
    "ml_strategy_promotion_summary": lambda db_path: _build_ml_strategy_promotion_summary_rows(db_path),
    "ml_strategy_walk_forward_summary": lambda db_path: _build_ml_strategy_walk_forward_summary_rows(db_path),
}


def list_duckdb_reports() -> tuple[str, ...]:
    return tuple(sorted((*REPORT_SQL.keys(), *ARTIFACT_REPORT_BUILDERS.keys(), *PYTHON_REPORT_BUILDERS.keys())))


def run_duckdb_report(
    *,
    db_path: str,
    report_name: str,
    catalog_path: str = ":memory:",
) -> list[dict[str, Any]]:
    if report_name in REPORT_SQL:
        sql = REPORT_SQL[report_name]
        return run_duckdb_sql(
            db_path=db_path,
            sql=sql,
            catalog_path=catalog_path,
        )
    if report_name in PYTHON_REPORT_BUILDERS:
        return PYTHON_REPORT_BUILDERS[report_name](db_path)
    if report_name in ARTIFACT_REPORT_BUILDERS:
        sql = ARTIFACT_REPORT_BUILDERS[report_name](db_path)
        return run_duckdb_sql(
            db_path=db_path,
            sql=sql,
            catalog_path=catalog_path,
        )
    raise KeyError(f"unknown DuckDB report: {report_name}")


def _artifact_glob(db_path: str, relative_pattern: str) -> str:
    return get_artifact_glob(db_path, relative_pattern)


def _escape_path_for_sql(value: str) -> str:
    return value.replace("'", "''")


def _iter_rule_strategy_simulation_run_ids(db_path: str, strategy_variant: str | None = None) -> list[str]:
    root = get_simulation_artifact_root(db_path) / "simulation_runs"
    run_ids: list[str] = []
    for manifest_path in sorted(root.glob("*/manifest.json")):
        manifest = get_simulation_run_manifest(db_path, manifest_path.parent.name)
        if manifest.get("prediction_source_family") not in {"rule_strategy", "rule_baseline"}:
            continue
        if strategy_variant is not None and resolve_rule_strategy_variant(manifest) != strategy_variant:
            continue
        run_ids.append(manifest["simulation_run_id"])
    return run_ids


def _rule_strategy_provenance_fields(manifest: dict[str, Any]) -> dict[str, Any]:
    resolved = resolve_simulation_research_provenance(manifest)
    lane_fields = resolve_rule_promotion_lane_fields(manifest)
    return {
        "promotion_lane_role": lane_fields["promotion_lane_role"],
        "promotion_lane_role_resolution": lane_fields["promotion_lane_role_resolution"],
        "promotion_endpoint_selectable": lane_fields["promotion_endpoint_selectable"],
        "momentum_formula_family": resolved.get("momentum_formula_family"),
        "gate_formula_family": resolved.get("gate_formula_family"),
        "cost_application_truth": resolved.get("cost_application_truth"),
        "provenance_resolution": resolved["provenance_resolution"],
        "classification_registry_version": manifest.get("classification_registry_version"),
        "classification_registry_mode": manifest.get("classification_registry_mode"),
        "classification_registry_hash": manifest.get("classification_registry_hash"),
        "classification_truth_status": manifest.get("classification_truth_status"),
        "adjusted_verification_status": manifest.get("adjusted_verification_status"),
        "adjusted_verification_reason": manifest.get("adjusted_verification_reason"),
        "promotion_readiness_status": manifest.get("promotion_readiness_status"),
        "promotion_blockers": manifest.get("promotion_blockers"),
        "benchmark_actionability_status": manifest.get("benchmark_actionability_status"),
        "benchmark_actionability_reason": manifest.get("benchmark_actionability_reason"),
        "walk_forward_fold_manifest_content_hash": manifest.get("walk_forward_fold_manifest_content_hash"),
    }


def _build_rule_strategy_rebalance_summary_rows(db_path: str, strategy_variant: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_rule_strategy_simulation_run_ids(db_path, strategy_variant):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        run_strategy_variant = resolve_rule_strategy_variant(manifest)
        provenance_fields = _rule_strategy_provenance_fields(manifest)
        turnover_policy_family = manifest.get("turnover_policy_family", "none")
        entry_rank_threshold = manifest.get("entry_rank_threshold")
        exit_rank_threshold = manifest.get("exit_rank_threshold")
        prediction_rows = list_prediction_artifact_rows(db_path, manifest["prediction_artifact_id"])
        prediction_rows = [
            row
            for row in prediction_rows
            if row.rank__momentum_score is not None
        ]
        prediction_rows = _select_prediction_rows_for_report(
            prediction_rows,
            manifest.get("input_row_selector", {}),
        )
        by_fold_and_decision_ts: dict[tuple[str, str], list[Any]] = {}
        for row in prediction_rows:
            by_fold_and_decision_ts.setdefault((row.fold_id, row.decision_ts), []).append(row)
        decision_rows_by_key: dict[tuple[str | None, str], list[dict[str, object]]] = {}
        for payload in list_simulation_decision_payloads(db_path, simulation_run_id):
            decision_rows_by_key.setdefault((payload.get("origin_fold_id"), str(payload["decision_ts"])), []).append(payload)
        prior_selected_keys_by_fold: dict[str, set[tuple[str, str]]] = {}
        for fold_id, decision_ts in sorted(by_fold_and_decision_ts):
            ranked_rows = sorted(
                by_fold_and_decision_ts[(fold_id, decision_ts)],
                key=lambda row: (-float(row.rank__momentum_score), row.ticker, row.observation_id),
            )
            gate_value = _resolve_regime_gate_value(ranked_rows)
            selection = resolve_ranked_basket_selection(
                ranked_rows=ranked_rows,
                prior_selected_keys=prior_selected_keys_by_fold.get(fold_id, set()),
                basket_target_count=int(manifest.get("basket_target_count") or len(ranked_rows)),
                turnover_policy_family=str(turnover_policy_family),
                entry_rank_threshold=None if entry_rank_threshold is None else int(entry_rank_threshold),
                exit_rank_threshold=None if exit_rank_threshold is None else int(exit_rank_threshold),
                gate_value=1 if gate_value is None else gate_value,
                gate_off_behavior=manifest.get("gate_rule") and "hold_cash",
            )
            prior_selected_keys_by_fold[fold_id] = set(selection.selected_keys)
            decision_payloads = decision_rows_by_key.get((fold_id, decision_ts), [])
            action_ts = (
                None
                if not decision_payloads
                else str(sorted({str(payload["first_actionable_ts"]) for payload in decision_payloads})[0])
            )
            rows.append(
                {
                    "simulation_run_id": simulation_run_id,
                    "prediction_artifact_id": manifest["prediction_artifact_id"],
                    "strategy_variant": run_strategy_variant,
                    "market_data_parent_id": manifest.get("market_data_parent_id"),
                    "fold_id": fold_id,
                    "decision_ts": decision_ts,
                    "action_ts": action_ts,
                    "scored_symbol_count": len(ranked_rows),
                    "selected_symbol_count": selection.selected_name_count,
                    "selected_tickers": sorted(row.ticker for row in selection.selected_rows),
                    "selected_name_shortfall_count": selection.selected_name_shortfall_count,
                    "benchmark_symbol": manifest.get("benchmark_symbol"),
                    "basket_target_count": manifest.get("basket_target_count"),
                    "turnover_policy_family": turnover_policy_family,
                    "entry_rank_threshold": entry_rank_threshold,
                    "exit_rank_threshold": exit_rank_threshold,
                    "price_basis_truth": manifest.get("price_basis_truth"),
                    "benchmark_price_basis_truth": manifest.get("benchmark_price_basis_truth", manifest.get("price_basis_truth")),
                    "temporal_evaluation_mode": manifest.get("temporal_evaluation_mode"),
                    "decision_clock": manifest.get("decision_clock"),
                    **provenance_fields,
                }
            )
    return rows


def _build_rule_baseline_rebalance_summary_rows(db_path: str) -> list[dict[str, Any]]:
    return _build_rule_strategy_rebalance_summary_rows(db_path, strategy_variant="momentum_baseline_v1")


def _resolve_regime_gate_value(ranked_rows: list[Any]) -> int | None:
    gate_values = {
        int(row.regime__benchmark_trend_gate)
        for row in ranked_rows
        if getattr(row, "regime__benchmark_trend_gate", None) is not None
    }
    if not gate_values:
        return None
    if len(gate_values) != 1:
        raise ValueError("regime summary requires a single gate value per decision_ts")
    return gate_values.pop()


def _build_rule_strategy_turnover_summary_rows(db_path: str, strategy_variant: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_rule_strategy_simulation_run_ids(db_path, strategy_variant):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        run_strategy_variant = resolve_rule_strategy_variant(manifest)
        provenance_fields = _rule_strategy_provenance_fields(manifest)
        rebalance_rows = {
            (row["fold_id"], row["action_ts"]): row
            for row in _build_rule_strategy_rebalance_summary_rows(db_path, strategy_variant=run_strategy_variant)
            if row["simulation_run_id"] == simulation_run_id
        }
        fills_by_key: dict[tuple[str | None, str], list[dict[str, object]]] = {}
        for payload in list_simulation_fill_payloads(db_path, simulation_run_id):
            fills_by_key.setdefault((payload.get("origin_fold_id"), str(payload["fill_ts"])), []).append(payload)
        portfolio_by_ts = {
            str(payload["event_ts"]): payload
            for payload in list_simulation_portfolio_payloads(db_path, simulation_run_id)
        }
        for fold_id, action_ts in sorted(
            fills_by_key,
            key=lambda value: ("" if value[0] is None else str(value[0]), value[1]),
        ):
            payloads = fills_by_key[(fold_id, action_ts)]
            rebalance_row = rebalance_rows.get((fold_id, action_ts), {})
            gross_trade_notional = sum(float(payload["fill_notional"]) for payload in payloads)
            buy_notional = sum(float(payload["fill_notional"]) for payload in payloads if payload["side"] == "buy")
            sell_notional = sum(float(payload["fill_notional"]) for payload in payloads if payload["side"] == "sell")
            equity = None
            if fold_id is not None:
                equity = float(manifest["initial_capital"])
            elif action_ts in portfolio_by_ts:
                equity = float(portfolio_by_ts[action_ts]["equity"])
            rows.append(
                {
                    "simulation_run_id": simulation_run_id,
                    "strategy_variant": run_strategy_variant,
                    "fold_id": fold_id,
                    "action_ts": action_ts,
                    "fill_count": len(payloads),
                    "buy_notional": buy_notional,
                    "sell_notional": sell_notional,
                    "gross_trade_notional": gross_trade_notional,
                    "turnover_ratio": None if not equity else gross_trade_notional / equity,
                    "benchmark_symbol": manifest.get("benchmark_symbol"),
                    "turnover_policy_family": manifest.get("turnover_policy_family", "none"),
                    "entry_rank_threshold": manifest.get("entry_rank_threshold"),
                    "exit_rank_threshold": manifest.get("exit_rank_threshold"),
                    "selected_name_shortfall_count": rebalance_row.get("selected_name_shortfall_count"),
                    "price_basis_truth": manifest.get("price_basis_truth"),
                    "benchmark_price_basis_truth": manifest.get("benchmark_price_basis_truth", manifest.get("price_basis_truth")),
                    "temporal_evaluation_mode": manifest.get("temporal_evaluation_mode"),
                    "decision_clock": manifest.get("decision_clock"),
                    **provenance_fields,
                }
            )
    return rows


def _build_rule_baseline_turnover_summary_rows(db_path: str) -> list[dict[str, Any]]:
    return _build_rule_strategy_turnover_summary_rows(db_path, strategy_variant="momentum_baseline_v1")


def _build_rule_strategy_benchmark_comparison_rows(db_path: str, strategy_variant: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_rule_strategy_simulation_run_ids(db_path, strategy_variant):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        run_strategy_variant = resolve_rule_strategy_variant(manifest)
        provenance_fields = _rule_strategy_provenance_fields(manifest)
        metrics_payload = {
            payload["metric_name"]: float(payload["metric_value"])
            for payload in get_simulation_summary_metrics_payload(db_path, simulation_run_id)
        }
        rows.append(
            {
                "simulation_run_id": simulation_run_id,
                "prediction_artifact_id": manifest["prediction_artifact_id"],
                "strategy_variant": run_strategy_variant,
                "benchmark_symbol": manifest.get("benchmark_symbol"),
                "ending_equity": metrics_payload.get("ending_equity"),
                "total_return": metrics_payload.get("total_return"),
                "benchmark_ending_equity": metrics_payload.get("benchmark_ending_equity"),
                "benchmark_total_return": metrics_payload.get("benchmark_total_return"),
                "excess_return_vs_benchmark": metrics_payload.get("excess_return_vs_benchmark"),
                "price_basis_truth": manifest.get("price_basis_truth"),
                "benchmark_price_basis_truth": manifest.get("benchmark_price_basis_truth", manifest.get("price_basis_truth")),
                "temporal_evaluation_mode": manifest.get("temporal_evaluation_mode"),
                "decision_clock": manifest.get("decision_clock"),
                **provenance_fields,
            }
        )
    return rows


def _build_rule_baseline_benchmark_comparison_rows(db_path: str) -> list[dict[str, Any]]:
    return _build_rule_strategy_benchmark_comparison_rows(db_path, strategy_variant="momentum_baseline_v1")


def _build_rule_strategy_cost_sensitivity_rows(db_path: str, strategy_variant: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_rule_strategy_simulation_run_ids(db_path, strategy_variant):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        run_strategy_variant = resolve_rule_strategy_variant(manifest)
        provenance_fields = _rule_strategy_provenance_fields(manifest)
        metrics_payload = {
            payload["metric_name"]: float(payload["metric_value"])
            for payload in get_simulation_summary_metrics_payload(db_path, simulation_run_id)
        }
        fills_by_fold: dict[str | None, float] = {}
        for payload in list_simulation_fill_payloads(db_path, simulation_run_id):
            fold_id = payload.get("origin_fold_id")
            fills_by_fold[fold_id] = fills_by_fold.get(fold_id, 0.0) + float(payload["fill_notional"])
        initial_capital = float(manifest["initial_capital"])
        if not fills_by_fold:
            fills_by_fold[None] = 0.0
        for fold_id, gross_trade_notional in sorted(fills_by_fold.items(), key=lambda item: ("" if item[0] is None else str(item[0]))):
            ending_equity = float(metrics_payload.get("ending_equity", initial_capital))
            fold_total_return = metrics_payload.get(
                f"fold:{fold_id}:total_return" if fold_id is not None else "total_return",
                metrics_payload.get("total_return", 0.0),
            )
            if fold_id is not None:
                ending_equity = float(
                    metrics_payload.get(f"fold:{fold_id}:ending_equity", ending_equity)
                )
            for scenario in DEFAULT_COST_SCENARIOS:
                estimated_cost = gross_trade_notional * (scenario.half_spread_floor_bps / 10_000.0) * scenario.volatility_impact_multiplier
                ending_equity_after_cost = ending_equity - estimated_cost
                rows.append(
                    {
                        "simulation_run_id": simulation_run_id,
                        "strategy_variant": run_strategy_variant,
                        "fold_id": fold_id,
                        "scenario_name": scenario.scenario_name,
                        "half_spread_floor_bps": scenario.half_spread_floor_bps,
                        "adv_participation_reference": scenario.adv_participation_reference,
                        "volatility_impact_multiplier": scenario.volatility_impact_multiplier,
                        "gross_trade_notional": gross_trade_notional,
                        "estimated_cost_notional": estimated_cost,
                        "ending_equity_after_cost": ending_equity_after_cost,
                        "total_return_after_cost": (
                            fold_total_return - (estimated_cost / initial_capital)
                        ),
                        "cost_sensitivity_status": "diagnostic_post_simulation_overlay",
                        "benchmark_symbol": manifest.get("benchmark_symbol"),
                        "price_basis_truth": manifest.get("price_basis_truth"),
                        "benchmark_price_basis_truth": manifest.get("benchmark_price_basis_truth", manifest.get("price_basis_truth")),
                        "temporal_evaluation_mode": manifest.get("temporal_evaluation_mode"),
                        "decision_clock": manifest.get("decision_clock"),
                        **provenance_fields,
                    }
                )
    return rows


def _build_rule_baseline_cost_sensitivity_rows(db_path: str) -> list[dict[str, Any]]:
    return _build_rule_strategy_cost_sensitivity_rows(db_path, strategy_variant="momentum_baseline_v1")


def _build_rule_strategy_fold_metric_rows(db_path: str, strategy_variant: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_rule_strategy_simulation_run_ids(db_path, strategy_variant):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        run_strategy_variant = resolve_rule_strategy_variant(manifest)
        provenance_fields = _rule_strategy_provenance_fields(manifest)
        for payload in get_simulation_summary_metrics_payload(db_path, simulation_run_id):
            metric_name = str(payload["metric_name"])
            if not metric_name.startswith("fold:"):
                continue
            _, fold_id, fold_metric = metric_name.split(":", 2)
            rows.append(
                {
                    "simulation_run_id": simulation_run_id,
                    "strategy_variant": run_strategy_variant,
                    "fold_id": fold_id,
                    "metric_name": fold_metric,
                    "metric_value": float(payload["metric_value"]),
                    "benchmark_symbol": manifest.get("benchmark_symbol"),
                    "price_basis_truth": manifest.get("price_basis_truth"),
                    "benchmark_price_basis_truth": manifest.get("benchmark_price_basis_truth", manifest.get("price_basis_truth")),
                    "temporal_evaluation_mode": manifest.get("temporal_evaluation_mode"),
                    "decision_clock": manifest.get("decision_clock"),
                    **provenance_fields,
                }
            )
    return rows


def _build_rule_baseline_fold_metric_rows(db_path: str) -> list[dict[str, Any]]:
    return _build_rule_strategy_fold_metric_rows(db_path, strategy_variant="momentum_baseline_v1")


def _build_rule_strategy_walk_forward_summary_rows(db_path: str, strategy_variant: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_rule_strategy_simulation_run_ids(db_path, strategy_variant):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        if manifest.get("temporal_evaluation_mode") != "rolling_walk_forward_36m_train_12m_test_1m":
            continue
        run_strategy_variant = resolve_rule_strategy_variant(manifest)
        provenance_fields = _rule_strategy_provenance_fields(manifest)
        metrics_payload = {
            payload["metric_name"]: float(payload["metric_value"])
            for payload in get_simulation_summary_metrics_payload(db_path, simulation_run_id)
        }
        rows.append(
            {
                "simulation_run_id": simulation_run_id,
                "strategy_variant": run_strategy_variant,
                "realized_fold_count": metrics_payload.get("realized_fold_count", 0.0),
                "mean_total_return": metrics_payload.get("total_return"),
                "mean_benchmark_total_return": metrics_payload.get("benchmark_total_return"),
                "mean_excess_return_vs_benchmark": metrics_payload.get("excess_return_vs_benchmark"),
                "benchmark_symbol": manifest.get("benchmark_symbol"),
                "price_basis_truth": manifest.get("price_basis_truth"),
                "benchmark_price_basis_truth": manifest.get("benchmark_price_basis_truth", manifest.get("price_basis_truth")),
                "temporal_evaluation_mode": manifest.get("temporal_evaluation_mode"),
                "decision_clock": manifest.get("decision_clock"),
                **provenance_fields,
            }
        )
    return rows


def _build_rule_baseline_walk_forward_summary_rows(db_path: str) -> list[dict[str, Any]]:
    return _build_rule_strategy_walk_forward_summary_rows(db_path, strategy_variant="momentum_baseline_v1")


def _build_rule_strategy_promotion_summary_rows(db_path: str, strategy_variant: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for row in _build_rule_strategy_walk_forward_summary_rows(db_path, strategy_variant):
        classification_issues = list_classification_registry_provenance_issues(
            {
                "classification_truth_status": row.get("classification_truth_status"),
                "classification_registry_version": row.get("classification_registry_version"),
                "classification_registry_mode": row.get("classification_registry_mode"),
                "classification_registry_hash": row.get("classification_registry_hash"),
            }
        )
        promotion_status = resolve_promotion_status(
            temporal_evaluation_mode=row["temporal_evaluation_mode"],
            provenance_resolution=row["provenance_resolution"],
            promotion_readiness_status=(
                "blocked" if classification_issues else row.get("promotion_readiness_status")
            ),
        )
        rows.append(
            {
                **row,
                "promotion_status": promotion_status,
            }
        )
    return rows


def _build_rule_baseline_promotion_summary_rows(db_path: str) -> list[dict[str, Any]]:
    return _build_rule_strategy_promotion_summary_rows(db_path, strategy_variant="momentum_baseline_v1")


def _build_rule_strategy_regime_summary_rows(db_path: str, strategy_variant: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_rule_strategy_simulation_run_ids(db_path, strategy_variant):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        run_strategy_variant = resolve_rule_strategy_variant(manifest)
        if manifest.get("regime_gate_semantics") != "benchmark_trend_binary_long_only":
            continue
        provenance_fields = _rule_strategy_provenance_fields(manifest)
        prediction_rows = list_prediction_artifact_rows(db_path, manifest["prediction_artifact_id"])
        prediction_rows = [
            row
            for row in prediction_rows
            if row.rank__momentum_score is not None
        ]
        prediction_rows = _select_prediction_rows_for_report(
            prediction_rows,
            manifest.get("input_row_selector", {}),
        )
        benchmark_rows = list_market_data_parent_rows_by_id(db_path, manifest["market_data_parent_id"])
        benchmark_close_by_ts = {
            str(row["ts"]): float(row["close"])
            for row in benchmark_rows
            if str(row["ticker"]) == str(manifest.get("gate_benchmark_symbol") or manifest.get("benchmark_symbol"))
            and str(row["timeframe"]) == "1d"
        }
        benchmark_decision_ts_values = sorted(benchmark_close_by_ts)
        month_end_closes_by_decision_ts: dict[str, float] = {}
        for decision_ts in sorted({str(row.decision_ts) for row in prediction_rows}):
            if decision_ts not in benchmark_close_by_ts:
                raise ValueError("regime summary requires benchmark month-end close at every decision_ts")
            month_end_closes_by_decision_ts[decision_ts] = benchmark_close_by_ts[decision_ts]
        decision_rows_by_key: dict[tuple[str | None, str], list[Any]] = {}
        for row in prediction_rows:
            decision_rows_by_key.setdefault((row.fold_id, str(row.decision_ts)), []).append(row)
        action_ts_by_key: dict[tuple[str | None, str], str | None] = {}
        selected_count_by_key: dict[tuple[str | None, str], int] = {}
        for rebalance_row in _build_rule_strategy_rebalance_summary_rows(db_path, strategy_variant=run_strategy_variant):
            if rebalance_row["simulation_run_id"] != simulation_run_id:
                continue
            key = (rebalance_row["fold_id"], rebalance_row["decision_ts"])
            action_ts_by_key[key] = rebalance_row["action_ts"]
            selected_count_by_key[key] = int(rebalance_row["selected_symbol_count"])
        prior_gate_by_fold: dict[str | None, int | None] = {}
        for key in sorted(
            decision_rows_by_key,
            key=lambda value: ("" if value[0] is None else str(value[0]), value[1]),
        ):
            fold_id, decision_ts = key
            ranked_rows = sorted(
                decision_rows_by_key[key],
                key=lambda row: (-float(row.rank__momentum_score), row.ticker, row.observation_id),
            )
            gate_value = _resolve_regime_gate_value(ranked_rows)
            if gate_value is None:
                raise ValueError("regime-gated strategy rows require regime__benchmark_trend_gate")
            decision_index = benchmark_decision_ts_values.index(decision_ts)
            if decision_index < 9:
                raise ValueError("regime summary requires 10 month-end closes for every gated decision")
            sma_window = benchmark_decision_ts_values[decision_index - 9 : decision_index + 1]
            benchmark_10m_sma = sum(benchmark_close_by_ts[value] for value in sma_window) / 10.0
            prior_gate = prior_gate_by_fold.get(fold_id)
            if prior_gate is None:
                transition = "initial"
            elif prior_gate == 1 and gate_value == 1:
                transition = "on_to_on"
            elif prior_gate == 1 and gate_value == 0:
                transition = "on_to_off"
            elif prior_gate == 0 and gate_value == 1:
                transition = "off_to_on"
            else:
                transition = "off_to_off"
            prior_gate_by_fold[fold_id] = gate_value
            selected_name_count = selected_count_by_key.get(key, 0)
            rows.append(
                {
                    "simulation_run_id": simulation_run_id,
                    "prediction_artifact_id": manifest["prediction_artifact_id"],
                    "strategy_variant": run_strategy_variant,
                    "fold_id": fold_id,
                    "decision_ts": decision_ts,
                    "action_ts": action_ts_by_key.get(key),
                    "gate_benchmark_symbol": manifest.get("gate_benchmark_symbol", manifest.get("benchmark_symbol")),
                    "benchmark_month_end_close": month_end_closes_by_decision_ts[decision_ts],
                    "benchmark_10m_sma": benchmark_10m_sma,
                    "benchmark_price_basis_truth": manifest.get("benchmark_price_basis_truth", manifest.get("price_basis_truth")),
                    "regime__benchmark_trend_gate": gate_value,
                    "prior_regime__benchmark_trend_gate": prior_gate,
                    "regime_transition": transition,
                    "selected_name_count": selected_name_count,
                    "cash_only_state": selected_name_count == 0,
                    "price_basis_truth": manifest.get("price_basis_truth"),
                    "temporal_evaluation_mode": manifest.get("temporal_evaluation_mode"),
                    **provenance_fields,
                }
            )
    return rows


def _build_rule_strategy_turnover_policy_summary_rows(db_path: str, strategy_variant: str | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_rule_strategy_simulation_run_ids(db_path, strategy_variant):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        run_strategy_variant = resolve_rule_strategy_variant(manifest)
        provenance_fields = _rule_strategy_provenance_fields(manifest)
        turnover_policy_family = manifest.get("turnover_policy_family", "none")
        entry_rank_threshold = manifest.get("entry_rank_threshold")
        exit_rank_threshold = manifest.get("exit_rank_threshold")
        prediction_rows = [
            row
            for row in list_prediction_artifact_rows(db_path, manifest["prediction_artifact_id"])
            if row.rank__momentum_score is not None
        ]
        prediction_rows = _select_prediction_rows_for_report(
            prediction_rows,
            manifest.get("input_row_selector", {}),
        )
        rows_by_key: dict[tuple[str, str], list[Any]] = {}
        for row in prediction_rows:
            rows_by_key.setdefault((row.fold_id, str(row.decision_ts)), []).append(row)
        action_ts_by_key = {
            (row["fold_id"], row["decision_ts"]): row["action_ts"]
            for row in _build_rule_strategy_rebalance_summary_rows(db_path, strategy_variant=run_strategy_variant)
            if row["simulation_run_id"] == simulation_run_id
        }
        prior_selected_keys_by_fold: dict[str, set[tuple[str, str]]] = {}
        for fold_id, decision_ts in sorted(rows_by_key):
            ranked_rows = sorted(
                rows_by_key[(fold_id, decision_ts)],
                key=lambda row: (-float(row.rank__momentum_score), row.ticker, row.observation_id),
            )
            gate_value = _resolve_regime_gate_value(ranked_rows)
            selection = resolve_ranked_basket_selection(
                ranked_rows=ranked_rows,
                prior_selected_keys=prior_selected_keys_by_fold.get(fold_id, set()),
                basket_target_count=int(manifest.get("basket_target_count") or len(ranked_rows)),
                turnover_policy_family=str(turnover_policy_family),
                entry_rank_threshold=None if entry_rank_threshold is None else int(entry_rank_threshold),
                exit_rank_threshold=None if exit_rank_threshold is None else int(exit_rank_threshold),
                gate_value=1 if gate_value is None else gate_value,
                gate_off_behavior=manifest.get("gate_rule") and "hold_cash",
            )
            rows.append(
                {
                    "simulation_run_id": simulation_run_id,
                    "strategy_variant": run_strategy_variant,
                    "decision_ts": decision_ts,
                    "action_ts": action_ts_by_key.get((fold_id, decision_ts)),
                    "turnover_policy_family": turnover_policy_family,
                    "entry_rank_threshold": entry_rank_threshold,
                    "exit_rank_threshold": exit_rank_threshold,
                    "basket_target_count": manifest.get("basket_target_count"),
                    "selected_name_count": selection.selected_name_count,
                    "selected_name_shortfall_count": selection.selected_name_shortfall_count,
                    "prior_selected_count": selection.prior_selected_count,
                    "retained_count": selection.retained_count,
                    "dropped_count": selection.dropped_count,
                    "new_entry_count": selection.new_entry_count,
                    "selected_tickers": sorted(row.ticker for row in selection.selected_rows),
                    "suppressed_swap_count": selection.suppressed_swap_count,
                    "regime__benchmark_trend_gate": gate_value,
                    "cash_only_state": selection.cash_only_state,
                    "price_basis_truth": manifest.get("price_basis_truth"),
                    "benchmark_price_basis_truth": manifest.get("benchmark_price_basis_truth", manifest.get("price_basis_truth")),
                    "temporal_evaluation_mode": manifest.get("temporal_evaluation_mode"),
                    **provenance_fields,
                }
            )
            prior_selected_keys_by_fold[fold_id] = set(selection.selected_keys)
    return rows


def _iter_ml_strategy_simulation_run_ids(db_path: str, ml_strategy_variant: str | None = None) -> list[str]:
    root = get_simulation_artifact_root(db_path) / "simulation_runs"
    run_ids: list[str] = []
    for manifest_path in sorted(root.glob("*/manifest.json")):
        manifest = get_simulation_run_manifest(db_path, manifest_path.parent.name)
        if manifest.get("prediction_source_family") != "trained_model":
            continue
        manifest_variant = resolve_ml_strategy_variant(manifest)
        if manifest_variant is None:
            continue
        if ml_strategy_variant is not None and manifest_variant != ml_strategy_variant:
            continue
        run_ids.append(manifest["simulation_run_id"])
    return run_ids


def _ml_strategy_fields(manifest: dict[str, Any]) -> dict[str, Any]:
    resolved = resolve_ml_simulation_provenance(manifest)
    lane_fields = resolve_ml_promotion_lane_fields(manifest)
    return {
        "ml_strategy_variant": resolve_ml_strategy_variant(manifest),
        "promotion_lane_role": lane_fields["promotion_lane_role"],
        "promotion_lane_role_resolution": lane_fields["promotion_lane_role_resolution"],
        "promotion_endpoint_selectable": lane_fields["promotion_endpoint_selectable"],
        "ml_score_usage_semantics": manifest.get("ml_score_usage_semantics"),
        "missing_prediction_policy": manifest.get("missing_prediction_policy"),
        "temporal_evaluation_mode": manifest.get("temporal_evaluation_mode"),
        "promotion_readiness_status": manifest.get("promotion_readiness_status"),
        "strategy_validity_truth": manifest.get("strategy_validity_truth"),
        "label_formula_family": resolved.get("label_formula_family"),
        "target_horizon_family": resolved.get("target_horizon_family"),
        "target_horizon_bars": resolved.get("target_horizon_bars"),
        "target_alignment_truth": resolved.get("target_alignment_truth"),
        "evaluation_family": resolved.get("evaluation_family"),
        "valuation_convention": resolved.get("valuation_convention"),
        "cost_application_truth": resolved.get("cost_application_truth"),
        "provenance_resolution": resolved["provenance_resolution"],
        "decision_clock": manifest.get("decision_clock"),
        "action_timing_policy": manifest.get("action_timing_policy"),
        "benchmark_symbol": manifest.get("benchmark_symbol"),
        "benchmark_actionability_status": manifest.get("benchmark_actionability_status"),
        "benchmark_actionability_reason": manifest.get("benchmark_actionability_reason"),
        "promotion_blocker_families": manifest.get("promotion_blocker_families"),
        "promotion_blockers_by_family": manifest.get("promotion_blockers_by_family"),
        "promotion_blockers": manifest.get("promotion_blockers"),
        "adjusted_verification_status": manifest.get("adjusted_verification_status"),
        "adjusted_verification_reason": manifest.get("adjusted_verification_reason"),
        "classification_truth_status": manifest.get("classification_truth_status"),
    }


def _ml_decision_coverage_rows(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(row["decision_ts"]): row
        for row in manifest.get("decision_coverage_rows", [])
        if row.get("decision_ts") is not None
    }


def _build_ml_strategy_rebalance_summary_rows(db_path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_ml_strategy_simulation_run_ids(db_path):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        prediction_rows = _select_prediction_rows_for_report(
            list_prediction_artifact_rows(db_path, manifest["prediction_artifact_id"]),
            manifest["input_row_selector"],
        )
        rows_by_decision_ts: dict[str, list[Any]] = {}
        for row in prediction_rows:
            rows_by_decision_ts.setdefault(str(row.decision_ts), []).append(row)
        decision_payloads_by_ts: dict[str, list[dict[str, Any]]] = {}
        for payload in list_simulation_decision_payloads(db_path, simulation_run_id):
            decision_payloads_by_ts.setdefault(str(payload["decision_ts"]), []).append(payload)
        coverage_by_ts = _ml_decision_coverage_rows(manifest)
        ml_fields = _ml_strategy_fields(manifest)
        prediction_column = _ml_strategy_prediction_column(manifest)
        basket_target_count = int(manifest.get("basket_target_count") or 0)
        for decision_ts in sorted(set(rows_by_decision_ts) | set(coverage_by_ts)):
            ranked_rows = sorted(
                rows_by_decision_ts.get(decision_ts, []),
                key=lambda row: (-float(getattr(row, prediction_column) or 0.0), row.ticker, row.observation_id),
            )
            selected_rows = ranked_rows[:basket_target_count]
            decision_payloads = decision_payloads_by_ts.get(decision_ts, [])
            action_ts = next((str(payload["first_actionable_ts"]) for payload in decision_payloads), None)
            coverage_row = coverage_by_ts.get(decision_ts, {})
            rows.append(
                {
                    "simulation_run_id": simulation_run_id,
                    "decision_ts": decision_ts,
                    "action_ts": action_ts,
                    "eligible_symbol_count": int(coverage_row.get("eligible_symbol_count", 0)),
                    "predicted_symbol_count": int(coverage_row.get("predicted_symbol_count", len(ranked_rows))),
                    "missing_prediction_symbol_count": int(
                        coverage_row.get("missing_prediction_symbol_count", 0)
                    ),
                    "selected_symbol_count": len(selected_rows),
                    "selected_tickers": sorted(row.ticker for row in selected_rows),
                    "selected_symbol_shortfall_count": max(0, basket_target_count - len(selected_rows)),
                    **ml_fields,
                }
            )
    return rows


def _build_ml_strategy_turnover_summary_rows(db_path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    prior_selected_by_run: dict[str, set[str]] = {}
    for rebalance_row in _build_ml_strategy_rebalance_summary_rows(db_path):
        simulation_run_id = str(rebalance_row["simulation_run_id"])
        selected_tickers = set(rebalance_row["selected_tickers"])
        prior_selected = prior_selected_by_run.get(simulation_run_id, set())
        rows.append(
            {
                **rebalance_row,
                "prior_selected_symbol_count": len(prior_selected),
                "retained_symbol_count": len(prior_selected & selected_tickers),
                "dropped_symbol_count": len(prior_selected - selected_tickers),
                "new_entry_symbol_count": len(selected_tickers - prior_selected),
            }
        )
        prior_selected_by_run[simulation_run_id] = selected_tickers
    return rows


def _ml_strategy_prediction_column(manifest: dict[str, Any]) -> str:
    output_column_list = list(manifest.get("prediction_column_list", []))
    if output_column_list:
        return str(output_column_list[0])
    variant = resolve_ml_strategy_variant(manifest)
    if variant is None:
        return "pred__forward_return_5"
    return get_ml_strategy_profile(variant).prediction_column


def _build_ml_strategy_benchmark_comparison_rows(db_path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_ml_strategy_simulation_run_ids(db_path):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        metrics_by_name = {
            row["metric_name"]: float(row["metric_value"])
            for row in get_simulation_summary_metrics_payload(db_path, simulation_run_id)
        }
        rows.append(
            {
                "simulation_run_id": simulation_run_id,
                "ending_equity": metrics_by_name.get("ending_equity"),
                "total_return": metrics_by_name.get("total_return"),
                "benchmark_ending_equity": metrics_by_name.get("benchmark_ending_equity"),
                "benchmark_total_return": metrics_by_name.get("benchmark_total_return"),
                "excess_return_vs_benchmark": metrics_by_name.get("excess_return_vs_benchmark"),
                **_ml_strategy_fields(manifest),
            }
        )
    return rows


def _build_ml_strategy_cost_sensitivity_rows(db_path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    turnover_rows_by_run: dict[str, list[dict[str, Any]]] = {}
    for row in _build_ml_strategy_turnover_summary_rows(db_path):
        turnover_rows_by_run.setdefault(str(row["simulation_run_id"]), []).append(row)
    for simulation_run_id, turnover_rows in turnover_rows_by_run.items():
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        selected_name_turnover = sum(
            row["dropped_symbol_count"] + row["new_entry_symbol_count"]
            for row in turnover_rows
        )
        for scenario in DEFAULT_COST_SCENARIOS:
            rows.append(
                {
                    "simulation_run_id": simulation_run_id,
                    "scenario_name": scenario.name,
                    "bps_per_dollar": scenario.bps_per_dollar,
                    "selected_name_turnover": selected_name_turnover,
                    "cost_application_truth": "diagnostic_post_simulation_overlay_only",
                    **_ml_strategy_fields(manifest),
                }
            )
    return rows


def _build_ml_strategy_latest_holdout_summary_rows(db_path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_ml_strategy_simulation_run_ids(db_path):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        if manifest.get("temporal_evaluation_mode") != "latest_holdout_single_fold_only":
            continue
        coverage_rows = _ml_decision_coverage_rows(manifest)
        rows.append(
            {
                "simulation_run_id": simulation_run_id,
                "decision_count": len(coverage_rows),
                "eligible_symbol_count_total": sum(int(row.get("eligible_symbol_count", 0)) for row in coverage_rows.values()),
                "predicted_symbol_count_total": sum(int(row.get("predicted_symbol_count", 0)) for row in coverage_rows.values()),
                "missing_prediction_symbol_count_total": sum(
                    int(row.get("missing_prediction_symbol_count", 0)) for row in coverage_rows.values()
                ),
                **_ml_strategy_fields(manifest),
            }
        )
    return rows


def _build_ml_strategy_promotion_summary_rows(db_path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_ml_strategy_simulation_run_ids(db_path):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        coverage_rows = _ml_decision_coverage_rows(manifest)
        rows.append(
            {
                "simulation_run_id": simulation_run_id,
                "decision_count": len(coverage_rows),
                "eligible_symbol_count_total": sum(int(row.get("eligible_symbol_count", 0)) for row in coverage_rows.values()),
                "predicted_symbol_count_total": sum(int(row.get("predicted_symbol_count", 0)) for row in coverage_rows.values()),
                "missing_prediction_symbol_count_total": sum(
                    int(row.get("missing_prediction_symbol_count", 0)) for row in coverage_rows.values()
                ),
                **_ml_strategy_fields(manifest),
            }
        )
    return rows


def _build_ml_strategy_walk_forward_summary_rows(db_path: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for simulation_run_id in _iter_ml_strategy_simulation_run_ids(db_path):
        manifest = get_simulation_run_manifest(db_path, simulation_run_id)
        if manifest.get("temporal_evaluation_mode") != "rolling_walk_forward_36m_train_12m_test_1m":
            continue
        coverage_rows = _ml_decision_coverage_rows(manifest)
        rows.append(
            {
                "simulation_run_id": simulation_run_id,
                "candidate_fold_count": manifest.get("candidate_fold_count"),
                "realized_fold_count": manifest.get("realized_fold_count"),
                "walk_forward_fold_manifest_content_hash": manifest.get("walk_forward_fold_manifest_content_hash"),
                "walk_forward_fold_policy_hash": manifest.get("walk_forward_fold_policy_hash"),
                "eligible_candidate_pair_count_total": sum(
                    int(row.get("eligible_candidate_pair_count", 0)) for row in coverage_rows.values()
                ),
                "projected_owner_row_count_total": sum(
                    int(row.get("projected_owner_row_count", 0)) for row in coverage_rows.values()
                ),
                "missing_label_candidate_pair_count_total": sum(
                    int(row.get("missing_label_candidate_pair_count", 0)) for row in coverage_rows.values()
                ),
                "missing_fold_local_prediction_pair_count_total": sum(
                    int(row.get("missing_fold_local_prediction_pair_count", 0)) for row in coverage_rows.values()
                ),
                "duplicate_candidate_pair_count_resolved_by_owner_rule_total": sum(
                    int(row.get("duplicate_candidate_pair_count_resolved_by_owner_rule", 0))
                    for row in coverage_rows.values()
                ),
                **_ml_strategy_fields(manifest),
            }
        )
    return rows


def _find_next_portfolio_ts(portfolio_by_ts: dict[str, dict[str, object]], decision_ts: str) -> str | None:
    for event_ts in sorted(portfolio_by_ts):
        if event_ts > decision_ts:
            return event_ts
    return None


def _select_prediction_rows_for_report(prediction_rows: list[Any], selector: dict[str, object]) -> list[Any]:
    selected_fold_ids = set(selector.get("fold_ids", []))
    selected_split_names = set(selector.get("split_names", []))
    fold_selection_mode = str(selector.get("fold_selection_mode", "explicit"))
    filtered: list[Any] = []
    for row in prediction_rows:
        fold_allowed = row.fold_id in selected_fold_ids if selected_fold_ids else fold_selection_mode == "all_realized_folds"
        split_allowed = row.split_name in selected_split_names if selected_split_names else True
        if fold_allowed and split_allowed:
            filtered.append(row)
    return filtered


__all__ = [
    "ARTIFACT_REPORT_BUILDERS",
    "PYTHON_REPORT_BUILDERS",
    "REPORT_SQL",
    "list_duckdb_reports",
    "run_duckdb_report",
]
