from __future__ import annotations

import hashlib
import json
import shlex
import shutil
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from app.backtesting import run_rule_baseline_pipeline
from app.db.connection import get_connection
from app.db.prediction_schema_compat import ensure_prediction_schema_compat
from app.execution.service import (
    DEFAULT_BROKER,
    build_execution_status,
    plan_execution_run,
    reconcile_execution_run,
    submit_execution_run,
    validate_execution_run,
)
from app.market_data.artifacts import (
    get_artifact_root,
    get_import_run_manifest,
    get_market_data_parent_manifest_by_id,
    list_market_data_parent_rows_by_id,
)
from app.market_data.ids import (
    canonical_bar_set_content_hash_from_id,
    market_history_slice_content_hash_from_id,
)
from app.market_data.market_parent import classify_market_data_parent_id
from app.market_data.market_calendar import is_trading_day
from app.market_data.universe_reporting import (
    build_daily_universe_evaluation_rows,
    iso_ts_to_date,
    list_known_market_data_parent_ids,
)
from app.rule_strategy_promotion import list_month_end_dates


DEFAULT_SMOKE_ROOT = "data/smoke/execution"
DEFAULT_SMOKE_ACCOUNT_ALIAS = "smoke_fake_paper"
DEFAULT_SMOKE_INITIAL_CASH = 100_000.0
DEFAULT_MIN_MONTH_END_ANCHORS = 13
DEFAULT_MIN_PARENT_ROWS = 0
DEFAULT_SIDECAR_SMOKE_DB_PATH = "/Users/kogaryu/dev/rudedude_data/db/overnight.sqlite3"
DEFAULT_MARKETDATE_IMPORT_BATCH_PREFIX = "massive-flatfile-marketdate"


def build_execution_smoke_readiness_report(
    *,
    source_db_path: str,
    parent_id: str | None = None,
    min_month_end_anchors: int = DEFAULT_MIN_MONTH_END_ANCHORS,
    min_parent_rows: int = DEFAULT_MIN_PARENT_ROWS,
    classification_registry_path: str | None = None,
) -> dict[str, Any]:
    """Inspect whether existing market-data parents can satisfy local execution smoke."""

    source_path = Path(source_db_path).expanduser().resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"source DB not found: {source_path}")
    selection = _select_parent(
        db_path=str(source_path),
        parent_id=parent_id,
        min_month_end_anchors=min_month_end_anchors,
        min_parent_rows=min_parent_rows,
        classification_registry_path=classification_registry_path,
    )
    selected_parent = selection["selected_parent"]
    blockers = selection["preflight_blockers"]
    return {
        "artifact_type": "execution_smoke_readiness_report",
        "status": "ready" if not blockers and selected_parent is not None else "blocked",
        "generated_at": _utc_now(),
        "source_db_path": str(source_path),
        "selection_policy": {
            "explicit_parent_id": parent_id,
            "auto_selection": parent_id is None,
            "min_month_end_anchors": min_month_end_anchors,
            "min_parent_rows": min_parent_rows,
            "primary_blocker": "month_end_anchor_count",
            "row_count_is_secondary": True,
            "parent_scope": "repo_consumable_market_data_parents_only",
            "auto_preference": [
                "latest_feasible_raw_market_history_slice",
                "latest_feasible_raw_canonical_bar_set",
                "latest_inspected_parent_with_blockers",
            ],
        },
        "recommended_parent_id": None if selected_parent is None or blockers else selected_parent["parent_id"],
        "selected_parent": selected_parent,
        "preflight_blockers": blockers,
        "candidate_count": len(selection["parent_candidates"]),
        "feasible_candidate_count": sum(1 for candidate in selection["parent_candidates"] if candidate["feasible"]),
        "parent_candidates": selection["parent_candidates"],
    }


def build_execution_smoke_assembly_plan(
    *,
    source_db_path: str = DEFAULT_SIDECAR_SMOKE_DB_PATH,
    import_batch_prefix: str = DEFAULT_MARKETDATE_IMPORT_BATCH_PREFIX,
    required_sidecar_db_path: str = DEFAULT_SIDECAR_SMOKE_DB_PATH,
) -> dict[str, Any]:
    """Build a read-only sidecar plan for assembling market-date canonical parents."""

    source_path = Path(source_db_path).expanduser().resolve()
    required_path = Path(required_sidecar_db_path).expanduser().resolve()
    if source_path != required_path:
        raise ValueError(
            "execution smoke assembly planning is sidecar-only; "
            f"source_db_path must be {required_path}"
        )
    if not source_path.exists():
        raise FileNotFoundError(f"sidecar DB not found: {source_path}")

    import_rows = _list_marketdate_import_rows(
        db_path=str(source_path),
        import_batch_prefix=import_batch_prefix,
    )
    selected_parents: list[dict[str, Any]] = []
    rejected_imports: list[dict[str, Any]] = []
    blockers: list[dict[str, Any]] = []
    seen_parent_ids: dict[str, str] = {}

    for row in import_rows:
        import_batch_id = str(row["import_batch_id"])
        trade_date = _trade_date_from_import_batch_id(import_batch_id, import_batch_prefix)
        if trade_date is None:
            rejected_imports.append(
                {
                    "import_batch_id": import_batch_id,
                    "status": row["status"],
                    "reason": "import_batch_id_missing_trade_date_suffix",
                }
            )
            continue
        if str(row["status"]) != "completed":
            rejected_imports.append(
                {
                    "import_batch_id": import_batch_id,
                    "trade_date": trade_date.isoformat(),
                    "status": row["status"],
                    "reason": "import_run_not_completed",
                }
            )
            continue
        try:
            import_manifest = get_import_run_manifest(str(source_path), import_batch_id)
        except Exception as exc:
            blockers.append(
                {
                    "code": "import_run_manifest_unreadable",
                    "import_batch_id": import_batch_id,
                    "trade_date": trade_date.isoformat(),
                    "error": {"type": type(exc).__name__, "message": str(exc)},
                }
            )
            continue
        canonical_bar_set_id = import_manifest.get("canonical_bar_set_id")
        if not isinstance(canonical_bar_set_id, str) or not canonical_bar_set_id:
            rejected_imports.append(
                {
                    "import_batch_id": import_batch_id,
                    "trade_date": trade_date.isoformat(),
                    "status": row["status"],
                    "reason": "missing_canonical_bar_set_id",
                }
            )
            continue
        if canonical_bar_set_id in seen_parent_ids:
            blockers.append(
                {
                    "code": "duplicate_canonical_parent_in_completed_marketdate_imports",
                    "canonical_bar_set_id": canonical_bar_set_id,
                    "first_import_batch_id": seen_parent_ids[canonical_bar_set_id],
                    "duplicate_import_batch_id": import_batch_id,
                }
            )
            continue
        seen_parent_ids[canonical_bar_set_id] = import_batch_id

        try:
            parent_class = classify_market_data_parent_id(canonical_bar_set_id)
            parent_manifest = get_market_data_parent_manifest_by_id(str(source_path), canonical_bar_set_id)
            parent_rows = list_market_data_parent_rows_by_id(str(source_path), canonical_bar_set_id)
        except Exception as exc:
            blockers.append(
                {
                    "code": "canonical_parent_unreadable",
                    "import_batch_id": import_batch_id,
                    "canonical_bar_set_id": canonical_bar_set_id,
                    "trade_date": trade_date.isoformat(),
                    "error": {"type": type(exc).__name__, "message": str(exc)},
                }
            )
            continue
        if parent_class != "canonical_bar_set":
            blockers.append(
                {
                    "code": "marketdate_parent_not_canonical_bar_set",
                    "import_batch_id": import_batch_id,
                    "canonical_bar_set_id": canonical_bar_set_id,
                    "parent_class": parent_class,
                    "trade_date": trade_date.isoformat(),
                }
            )
            continue
        if parent_manifest.get("price_basis") != "raw":
            blockers.append(
                {
                    "code": "marketdate_parent_price_basis_not_raw",
                    "import_batch_id": import_batch_id,
                    "canonical_bar_set_id": canonical_bar_set_id,
                    "price_basis": parent_manifest.get("price_basis"),
                    "trade_date": trade_date.isoformat(),
                }
            )
            continue
        row_dates = sorted({iso_ts_to_date(str(parent_row["ts"])) for parent_row in parent_rows})
        if row_dates != [trade_date]:
            blockers.append(
                {
                    "code": "marketdate_parent_date_mismatch",
                    "import_batch_id": import_batch_id,
                    "canonical_bar_set_id": canonical_bar_set_id,
                    "trade_date": trade_date.isoformat(),
                    "parent_dates": [parent_date.isoformat() for parent_date in row_dates],
                }
            )
            continue
        selected_parents.append(
            {
                "trade_date": trade_date.isoformat(),
                "import_batch_id": import_batch_id,
                "canonical_bar_set_id": canonical_bar_set_id,
                "price_basis": parent_manifest.get("price_basis"),
                "created_at": parent_manifest.get("created_at"),
                "row_count": len(parent_rows),
                "unique_symbol_count": len({str(parent_row["ticker"]).upper() for parent_row in parent_rows}),
                "parent_date_min": row_dates[0].isoformat() if row_dates else None,
                "parent_date_max": row_dates[-1].isoformat() if row_dates else None,
            }
        )

    selected_parents = sorted(
        selected_parents,
        key=lambda parent: (str(parent["trade_date"]), str(parent["canonical_bar_set_id"])),
    )
    selected_dates = [date.fromisoformat(str(parent["trade_date"])) for parent in selected_parents]
    continuity = _build_continuity_summary(selected_dates)
    month_end_anchors = list_month_end_dates(selected_dates)
    if not selected_parents:
        blockers.append(
            {
                "code": "no_completed_raw_marketdate_canonical_parents",
                "import_batch_prefix": import_batch_prefix,
            }
        )
    if continuity["material_gap"]:
        blockers.append(
            {
                "code": "missing_trading_dates_between_completed_marketdate_parents",
                "missing_trading_date_count": continuity["missing_trading_date_count"],
                "missing_trading_dates_sample": continuity["missing_trading_dates_sample"],
            }
        )

    assemble_argv = [
        "./.venv/bin/python",
        "-m",
        "app.main",
        "assemble-market-history",
        "--db-path",
        str(source_path),
    ]
    for parent in selected_parents:
        assemble_argv.extend(["--canonical-bar-set-id", str(parent["canonical_bar_set_id"])])
    follow_up_readiness = shlex.join(
        [
            "./.venv/bin/python",
            "-m",
            "app.main",
            "execute",
            "smoke-readiness",
            "--source-db",
            str(source_path),
            "--parent-id",
            "<mhs_id>",
        ]
    )
    follow_up_smoke = shlex.join(
        [
            "./.venv/bin/python",
            "-m",
            "app.main",
            "execute",
            "smoke-local",
            "--source-db",
            str(source_path),
            "--parent-id",
            "<mhs_id>",
        ]
    )

    return {
        "artifact_type": "execution_smoke_assembly_plan",
        "status": "blocked" if blockers else "ready_to_assemble",
        "generated_at": _utc_now(),
        "source_db_path": str(source_path),
        "sidecar_only": True,
        "import_batch_prefix": import_batch_prefix,
        "selection_policy": {
            "scope": "completed_raw_marketdate_canonical_parents_only",
            "source_db_policy": "sidecar_only_no_primary_db_fallback",
            "ordering": "trade_date_ascending_then_canonical_bar_set_id",
            "readiness_authority": "execute smoke-readiness",
            "backfill_day_count_is_operator_heuristic_only": True,
        },
        "completed_import_count": sum(1 for row in import_rows if str(row["status"]) == "completed"),
        "selected_parent_count": len(selected_parents),
        "date_min": selected_dates[0].isoformat() if selected_dates else None,
        "date_max": selected_dates[-1].isoformat() if selected_dates else None,
        "distinct_trading_date_count": len(selected_dates),
        "month_end_anchor_count": len(month_end_anchors),
        "month_end_anchors": [trade_date.isoformat() for trade_date in month_end_anchors],
        "continuity": continuity,
        "blockers": blockers,
        "rejected_imports": rejected_imports,
        "selected_parents": selected_parents,
        "assemble_command_argv": None if blockers else assemble_argv,
        "assemble_command": None if blockers else shlex.join(assemble_argv),
        "follow_up_commands": {
            "smoke_readiness": follow_up_readiness,
            "smoke_local": follow_up_smoke,
        },
    }


def run_local_execution_smoke(
    *,
    source_db_path: str,
    smoke_root: str = DEFAULT_SMOKE_ROOT,
    parent_id: str | None = None,
    account_alias: str = DEFAULT_SMOKE_ACCOUNT_ALIAS,
    initial_cash: float = DEFAULT_SMOKE_INITIAL_CASH,
    min_month_end_anchors: int = DEFAULT_MIN_MONTH_END_ANCHORS,
    min_parent_rows: int = DEFAULT_MIN_PARENT_ROWS,
    classification_registry_path: str | None = None,
) -> dict[str, Any]:
    """Run a fully local rule-baseline to fake-paper smoke on a copied DB."""

    source_path = Path(source_db_path).expanduser().resolve()
    if not source_path.exists():
        raise FileNotFoundError(f"source DB not found: {source_path}")

    source_fingerprint = _file_sha256(source_path)
    smoke_run_id = _build_smoke_run_id(source_fingerprint)
    run_dir = Path(smoke_root).expanduser().resolve() / smoke_run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    copied_db_path = run_dir / source_path.name
    shutil.copy2(source_path, copied_db_path)

    report: dict[str, Any] = {
        "artifact_type": "execution_smoke_local_report",
        "smoke_run_id": smoke_run_id,
        "status": "started",
        "created_at": _utc_now(),
        "source_db_path": str(source_path),
        "copied_db_path": str(copied_db_path),
        "smoke_run_dir": str(run_dir),
        "source_db_fingerprint": {
            "algorithm": "sha256",
            "value": source_fingerprint,
        },
        "selection_policy": {
            "explicit_parent_id": parent_id,
            "auto_selection": parent_id is None,
            "min_month_end_anchors": min_month_end_anchors,
            "min_parent_rows": min_parent_rows,
            "primary_blocker": "month_end_anchor_count",
            "row_count_is_secondary": True,
            "parent_scope": "repo_consumable_market_data_parents_only",
        },
        "schema_repair": None,
        "selected_parent": None,
        "parent_candidates": [],
        "preflight_blockers": [],
        "prediction_artifact_id": None,
        "simulation_run_id": None,
        "execution_run_id": None,
        "final_cash_fill_summary": None,
        "report_path": str(run_dir / "smoke_report.json"),
    }

    try:
        schema_repair = ensure_prediction_schema_compat(str(copied_db_path)).to_dict()
        report["schema_repair"] = schema_repair

        selection = _select_parent(
            db_path=str(source_path),
            parent_id=parent_id,
            min_month_end_anchors=min_month_end_anchors,
            min_parent_rows=min_parent_rows,
            classification_registry_path=classification_registry_path,
        )
        report["selected_parent"] = selection["selected_parent"]
        report["parent_candidates"] = selection["parent_candidates"]
        report["preflight_blockers"] = selection["preflight_blockers"]
        selected_parent_id = selection["selected_parent"]["parent_id"] if selection["selected_parent"] else None
        if selection["preflight_blockers"] or selected_parent_id is None:
            report["status"] = "blocked"
            _write_report(report)
            return report

        _copy_market_data_parent_artifact(
            source_db_path=str(source_path),
            copied_db_path=str(copied_db_path),
            parent_id=selected_parent_id,
        )
        pipeline_result = run_rule_baseline_pipeline(
            db_path=str(copied_db_path),
            market_data_parent_id=selected_parent_id,
            classification_registry_path=classification_registry_path,
        )
        prediction_artifact_id = str(pipeline_result["prediction_artifact"]["prediction_artifact_id"])
        simulation_run_id = str(pipeline_result["simulation_run"]["simulation_run_id"])
        report["prediction_artifact_id"] = prediction_artifact_id
        report["simulation_run_id"] = simulation_run_id

        plan_status = plan_execution_run(
            db_path=str(copied_db_path),
            prediction_artifact_id=prediction_artifact_id,
            simulation_run_id=simulation_run_id,
            account_alias=account_alias,
            broker=DEFAULT_BROKER,
            initial_cash=initial_cash,
        )
        execution_run_id = str(plan_status["execution_run_id"])
        report["execution_run_id"] = execution_run_id

        validate_execution_run(db_path=str(copied_db_path), execution_run_id=execution_run_id)
        submit_execution_run(
            db_path=str(copied_db_path),
            execution_run_id=execution_run_id,
            broker=DEFAULT_BROKER,
        )
        reconcile_execution_run(db_path=str(copied_db_path), execution_run_id=execution_run_id)
        final_status = build_execution_status(db_path=str(copied_db_path), execution_run_id=execution_run_id)
        report["execution_status"] = final_status
        report["final_cash_fill_summary"] = _build_final_cash_fill_summary(
            db_path=str(copied_db_path),
            execution_run_id=execution_run_id,
            account_alias=account_alias,
        )
        report["status"] = "completed"
        _write_report(report)
        return report
    except Exception as exc:
        report["status"] = "failed"
        report["error"] = {
            "type": type(exc).__name__,
            "message": str(exc),
        }
        _write_report(report)
        raise


def _select_parent(
    *,
    db_path: str,
    parent_id: str | None,
    min_month_end_anchors: int,
    min_parent_rows: int,
    classification_registry_path: str | None,
) -> dict[str, Any]:
    candidate_ids = [parent_id] if parent_id is not None else list_known_market_data_parent_ids(db_path)
    parent_candidates = [
        _inspect_parent_candidate(
            db_path=db_path,
            parent_id=str(candidate_id),
            min_month_end_anchors=min_month_end_anchors,
            min_parent_rows=min_parent_rows,
            classification_registry_path=classification_registry_path,
        )
        for candidate_id in candidate_ids
    ]
    if parent_id is not None:
        selected_parent = parent_candidates[0] if parent_candidates else None
        blockers = [] if selected_parent and selected_parent["feasible"] else _selection_blockers(selected_parent)
        return {
            "selected_parent": selected_parent,
            "parent_candidates": parent_candidates,
            "preflight_blockers": blockers,
        }

    feasible_candidates = [candidate for candidate in parent_candidates if candidate["feasible"]]
    if feasible_candidates:
        selected_parent = sorted(feasible_candidates, key=_feasible_candidate_sort_key, reverse=True)[0]
        return {
            "selected_parent": selected_parent,
            "parent_candidates": parent_candidates,
            "preflight_blockers": [],
        }
    selected_parent = sorted(parent_candidates, key=_fallback_candidate_sort_key, reverse=True)[0] if parent_candidates else None
    return {
        "selected_parent": selected_parent,
        "parent_candidates": parent_candidates,
        "preflight_blockers": _selection_blockers(selected_parent),
    }


def _list_marketdate_import_rows(*, db_path: str, import_batch_prefix: str) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT import_batch_id, status, started_at, completed_at, input_path, rows_inserted
            FROM import_runs
            WHERE import_batch_id LIKE ?
            ORDER BY import_batch_id ASC
            """,
            (f"{import_batch_prefix}-%",),
        ).fetchall()
    return [dict(row) for row in rows]


def _trade_date_from_import_batch_id(import_batch_id: str, import_batch_prefix: str) -> date | None:
    prefix = f"{import_batch_prefix}-"
    if not import_batch_id.startswith(prefix):
        return None
    suffix = import_batch_id.removeprefix(prefix)
    try:
        return date.fromisoformat(suffix)
    except ValueError:
        return None


def _inspect_parent_candidate(
    *,
    db_path: str,
    parent_id: str,
    min_month_end_anchors: int,
    min_parent_rows: int,
    classification_registry_path: str | None,
) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "parent_id": parent_id,
        "parent_class": None,
        "price_basis": None,
        "created_at": None,
        "row_count": 0,
        "unique_symbol_count": 0,
        "date_min": None,
        "date_max": None,
        "unique_trading_date_count": 0,
        "month_end_anchor_count": 0,
        "month_end_anchors": [],
        "continuity": {
            "status": "unknown",
            "expected_trading_date_count": 0,
            "observed_trading_date_count": 0,
            "missing_trading_date_count": 0,
            "missing_trading_dates_sample": [],
            "material_gap": False,
        },
        "eligible_evaluation_row_count": None,
        "blockers": [],
        "feasible": False,
    }
    try:
        summary["parent_class"] = classify_market_data_parent_id(parent_id)
        manifest = get_market_data_parent_manifest_by_id(db_path, parent_id)
        rows = list_market_data_parent_rows_by_id(db_path, parent_id)
    except Exception as exc:
        summary["blockers"].append("parent_unreadable")
        summary["error"] = {
            "type": type(exc).__name__,
            "message": str(exc),
        }
        return summary

    dates = sorted({iso_ts_to_date(str(row["ts"])) for row in rows})
    month_end_anchors = list_month_end_dates(dates)
    continuity = _build_continuity_summary(dates)
    summary.update(
        {
            "price_basis": manifest.get("price_basis"),
            "created_at": manifest.get("created_at"),
            "row_count": len(rows),
            "unique_symbol_count": len({str(row["ticker"]).upper() for row in rows}),
            "date_min": dates[0].isoformat() if dates else None,
            "date_max": dates[-1].isoformat() if dates else None,
            "unique_trading_date_count": len(dates),
            "month_end_anchor_count": len(month_end_anchors),
            "month_end_anchors": [trade_date.isoformat() for trade_date in month_end_anchors],
            "continuity": continuity,
        }
    )
    if manifest.get("price_basis") != "raw":
        summary["blockers"].append("parent_price_basis_not_raw")
    if len(month_end_anchors) < min_month_end_anchors:
        summary["blockers"].append("insufficient_month_end_anchors")
    if continuity["material_gap"]:
        summary["blockers"].append("missing_trading_dates")
    if len(rows) < min_parent_rows:
        summary["blockers"].append("insufficient_parent_rows")
    if not summary["blockers"]:
        try:
            evaluation_rows = build_daily_universe_evaluation_rows(
                db_path=db_path,
                market_data_parent_id=parent_id,
                classification_registry_path=classification_registry_path,
            )
            summary["eligible_evaluation_row_count"] = sum(
                1 for row in evaluation_rows if row.get("eligible") is True
            )
            if summary["eligible_evaluation_row_count"] == 0:
                summary["blockers"].append("no_eligible_symbols")
        except Exception as exc:
            summary["blockers"].append("eligibility_preflight_failed")
            summary["eligibility_error"] = {
                "type": type(exc).__name__,
                "message": str(exc),
            }
    summary["feasible"] = not summary["blockers"]
    return summary


def _selection_blockers(selected_parent: dict[str, Any] | None) -> list[dict[str, Any]]:
    if selected_parent is None:
        return [{"code": "no_repo_consumable_market_data_parent", "parent_id": None}]
    return [
        {
            "code": blocker,
            "parent_id": selected_parent["parent_id"],
            "month_end_anchor_count": selected_parent["month_end_anchor_count"],
            "row_count": selected_parent["row_count"],
        }
        for blocker in selected_parent["blockers"]
    ]


def _feasible_candidate_sort_key(candidate: dict[str, Any]) -> tuple[int, str, int, int, str]:
    return (
        1 if candidate.get("parent_class") == "market_history_slice" else 0,
        str(candidate.get("created_at") or ""),
        int(candidate.get("month_end_anchor_count") or 0),
        int(candidate.get("row_count") or 0),
        str(candidate.get("parent_id") or ""),
    )


def _fallback_candidate_sort_key(candidate: dict[str, Any]) -> tuple[str, int, int, str]:
    return (
        str(candidate.get("created_at") or ""),
        int(candidate.get("month_end_anchor_count") or 0),
        int(candidate.get("row_count") or 0),
        str(candidate.get("parent_id") or ""),
    )


def _build_continuity_summary(dates: list[date]) -> dict[str, Any]:
    if not dates:
        return {
            "status": "no_dates",
            "expected_trading_date_count": 0,
            "observed_trading_date_count": 0,
            "missing_trading_date_count": 0,
            "missing_trading_dates_sample": [],
            "material_gap": False,
        }
    observed = set(dates)
    expected = [
        trade_date
        for trade_date in _date_range(dates[0], dates[-1])
        if is_trading_day(trade_date)
    ]
    missing = [trade_date for trade_date in expected if trade_date not in observed]
    return {
        "status": "gapped" if missing else "continuous",
        "expected_trading_date_count": len(expected),
        "observed_trading_date_count": len(dates),
        "missing_trading_date_count": len(missing),
        "missing_trading_dates_sample": [trade_date.isoformat() for trade_date in missing[:20]],
        "material_gap": bool(missing),
    }


def _date_range(start_date: date, end_date: date) -> list[date]:
    values: list[date] = []
    current = start_date
    while current <= end_date:
        values.append(current)
        current += timedelta(days=1)
    return values


def _copy_market_data_parent_artifact(*, source_db_path: str, copied_db_path: str, parent_id: str) -> None:
    parent_class = classify_market_data_parent_id(parent_id)
    if parent_class == "canonical_bar_set":
        relative_dir = Path("canonical_bar_sets") / canonical_bar_set_content_hash_from_id(parent_id)
    else:
        relative_dir = Path("market_history_slices") / market_history_slice_content_hash_from_id(parent_id)
    source_dir = get_artifact_root(source_db_path) / relative_dir
    dest_dir = get_artifact_root(copied_db_path) / relative_dir
    if not source_dir.exists():
        raise FileNotFoundError(f"market-data parent artifact not found: {source_dir}")
    shutil.copytree(source_dir, dest_dir, dirs_exist_ok=False)


def _build_final_cash_fill_summary(
    *,
    db_path: str,
    execution_run_id: str,
    account_alias: str,
) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        account_row = conn.execute(
            """
            SELECT initial_cash_usd
            FROM execution_accounts
            WHERE account_alias = ?
            """,
            (account_alias,),
        ).fetchone()
        fill_rows = conn.execute(
            """
            SELECT symbol, side, fill_quantity, fill_notional_usd
            FROM execution_fills
            WHERE execution_run_id = ?
            ORDER BY fill_ts ASC, execution_fill_id ASC
            """,
            (execution_run_id,),
        ).fetchall()
        result_rows = conn.execute(
            """
            SELECT execution_status, COUNT(*) AS count_total
            FROM execution_results
            WHERE execution_run_id = ?
            GROUP BY execution_status
            """,
            (execution_run_id,),
        ).fetchall()
    cash = float(account_row["initial_cash_usd"]) if account_row else 0.0
    positions: dict[str, int] = {}
    fill_count = 0
    fill_notional = 0.0
    for row in fill_rows:
        symbol = str(row["symbol"])
        quantity = int(row["fill_quantity"])
        notional = float(row["fill_notional_usd"])
        fill_count += 1
        fill_notional += notional
        if row["side"] == "BUY":
            positions[symbol] = positions.get(symbol, 0) + quantity
            cash -= notional
        else:
            positions[symbol] = positions.get(symbol, 0) - quantity
            cash += notional
    return {
        "cash_usd": cash,
        "fill_count": fill_count,
        "filled_notional_usd": fill_notional,
        "position_count": sum(1 for quantity in positions.values() if quantity != 0),
        "positions": {symbol: quantity for symbol, quantity in sorted(positions.items()) if quantity != 0},
        "execution_result_counts": {row["execution_status"]: int(row["count_total"]) for row in result_rows},
    }


def _write_report(report: dict[str, Any]) -> None:
    report_path = Path(str(report["report_path"]))
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report["updated_at"] = _utc_now()
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _build_smoke_run_id(source_fingerprint: str) -> str:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    return f"execution_smoke_{timestamp}_{source_fingerprint[:12]}"


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


__all__ = [
    "DEFAULT_MARKETDATE_IMPORT_BATCH_PREFIX",
    "DEFAULT_MIN_MONTH_END_ANCHORS",
    "DEFAULT_MIN_PARENT_ROWS",
    "DEFAULT_SIDECAR_SMOKE_DB_PATH",
    "DEFAULT_SMOKE_ACCOUNT_ALIAS",
    "DEFAULT_SMOKE_INITIAL_CASH",
    "DEFAULT_SMOKE_ROOT",
    "build_execution_smoke_assembly_plan",
    "build_execution_smoke_readiness_report",
    "run_local_execution_smoke",
]
