from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import pytest

from app.cli.parser import parse_args
from app.db.connection import get_connection
from app.execution.smoke import (
    build_execution_smoke_assembly_plan,
    build_execution_smoke_readiness_report,
    run_local_execution_smoke,
)
from app.market_data import assemble_market_history_slice
from app.market_data.artifacts import get_artifact_root
from app.market_data.import_runner import run_import
from app.market_data.market_calendar import is_trading_day
from app.cli.commands import DEFAULT_SCHEMA_PATH
from tests.backtesting.test_rule_baseline import _build_rule_baseline_parent


def test_execute_smoke_local_parser_defaults() -> None:
    args = parse_args(["execute", "smoke-local", "--source-db", "source.sqlite3"])

    assert args.command == "execute"
    assert args.execute_command == "smoke-local"
    assert args.source_db == "source.sqlite3"
    assert args.min_month_end_anchors == 13
    assert args.min_parent_rows == 0


def test_execute_smoke_readiness_parser_defaults() -> None:
    args = parse_args(["execute", "smoke-readiness", "--source-db", "source.sqlite3"])

    assert args.command == "execute"
    assert args.execute_command == "smoke-readiness"
    assert args.source_db == "source.sqlite3"
    assert args.min_month_end_anchors == 13
    assert args.min_parent_rows == 0


def test_execute_smoke_assembly_plan_parser_defaults() -> None:
    args = parse_args(["execute", "smoke-assembly-plan"])

    assert args.command == "execute"
    assert args.execute_command == "smoke-assembly-plan"
    assert args.source_db == "/Users/kogaryu/dev/rudedude_data/db/overnight.sqlite3"
    assert args.import_batch_prefix == "massive-flatfile-marketdate"


def test_execution_smoke_assembly_plan_rejects_primary_db_path() -> None:
    with pytest.raises(ValueError, match="sidecar-only"):
        build_execution_smoke_assembly_plan(source_db_path="data/db/stock_data.sqlite3")


def test_execution_smoke_assembly_plan_selects_completed_marketdate_imports_in_trade_date_order(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "sidecar.sqlite3"
    first_parent = _build_daily_marketdate_import(tmp_path, db_path, date(2026, 1, 2))
    second_parent = _build_daily_marketdate_import(tmp_path, db_path, date(2026, 1, 5))
    _build_daily_marketdate_import(tmp_path, db_path, date(2026, 1, 6), status_override="failed")

    report = build_execution_smoke_assembly_plan(
        source_db_path=str(db_path),
        required_sidecar_db_path=str(db_path),
    )

    assert report["status"] == "ready_to_assemble"
    assert report["selected_parent_count"] == 2
    assert [parent["trade_date"] for parent in report["selected_parents"]] == [
        "2026-01-02",
        "2026-01-05",
    ]
    assert [parent["canonical_bar_set_id"] for parent in report["selected_parents"]] == [
        first_parent,
        second_parent,
    ]
    assert "execute smoke-readiness --source-db" in report["follow_up_commands"]["smoke_readiness"]
    assert "execute smoke-local --source-db" in report["follow_up_commands"]["smoke_local"]
    assert report["assemble_command"].count("--canonical-bar-set-id") == 2
    assert any(rejected["reason"] == "import_run_not_completed" for rejected in report["rejected_imports"])


def test_execution_smoke_assembly_plan_blocks_non_raw_marketdate_parent(tmp_path: Path) -> None:
    db_path = tmp_path / "sidecar.sqlite3"
    parent_id = _build_daily_marketdate_import(tmp_path, db_path, date(2026, 1, 2))
    manifest_path = get_artifact_root(str(db_path)) / "canonical_bar_sets" / parent_id.removeprefix("cbs_") / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["price_basis"] = "split_adjusted"
    manifest_path.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")

    report = build_execution_smoke_assembly_plan(
        source_db_path=str(db_path),
        required_sidecar_db_path=str(db_path),
    )

    assert report["status"] == "blocked"
    assert report["assemble_command"] is None
    assert [blocker["code"] for blocker in report["blockers"]] == [
        "marketdate_parent_price_basis_not_raw",
        "no_completed_raw_marketdate_canonical_parents",
    ]


def test_execution_smoke_assembly_plan_blocks_marketdate_parent_date_mismatch(tmp_path: Path) -> None:
    db_path = tmp_path / "sidecar.sqlite3"
    parent_id = _build_daily_marketdate_import(tmp_path, db_path, date(2026, 1, 2))
    rows_path = get_artifact_root(str(db_path)) / "canonical_bar_sets" / parent_id.removeprefix("cbs_") / "rows.jsonl"
    rows = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line]
    for row in rows:
        row["ts"] = str(row["ts"]).replace("2026-01-02", "2026-01-05")
    rows_path.write_text(
        "\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n",
        encoding="utf-8",
    )

    report = build_execution_smoke_assembly_plan(
        source_db_path=str(db_path),
        required_sidecar_db_path=str(db_path),
    )

    assert report["status"] == "blocked"
    assert [blocker["code"] for blocker in report["blockers"]] == [
        "marketdate_parent_date_mismatch",
        "no_completed_raw_marketdate_canonical_parents",
    ]


def test_execution_smoke_assembly_plan_reports_gaps_without_readiness_verdict(tmp_path: Path) -> None:
    db_path = tmp_path / "sidecar.sqlite3"
    _build_daily_marketdate_import(tmp_path, db_path, date(2026, 1, 2))
    _build_daily_marketdate_import(tmp_path, db_path, date(2026, 1, 6))

    report = build_execution_smoke_assembly_plan(
        source_db_path=str(db_path),
        required_sidecar_db_path=str(db_path),
    )

    assert report["status"] == "blocked"
    assert report["selection_policy"]["readiness_authority"] == "execute smoke-readiness"
    assert report["continuity"]["status"] == "gapped"
    assert report["continuity"]["missing_trading_dates_sample"] == ["2026-01-05"]
    assert [blocker["code"] for blocker in report["blockers"]] == [
        "missing_trading_dates_between_completed_marketdate_parents",
    ]


def test_execution_smoke_assembly_plan_does_not_call_market_history_assembler(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "sidecar.sqlite3"
    _build_daily_marketdate_import(tmp_path, db_path, date(2026, 1, 2))

    def fail_assembler(*_args, **_kwargs):
        raise AssertionError("assembly planner must not assemble market history")

    monkeypatch.setattr("app.market_data.history_slices.assemble_market_history_slice", fail_assembler)

    report = build_execution_smoke_assembly_plan(
        source_db_path=str(db_path),
        required_sidecar_db_path=str(db_path),
    )

    assert report["status"] == "ready_to_assemble"


def test_execution_smoke_readiness_blocks_high_row_count_with_insufficient_anchors(tmp_path: Path) -> None:
    source_root = tmp_path / "source"
    source_root.mkdir()
    db_path, parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        source_root,
        stock_symbol_count=22,
        trading_day_count=40,
    )

    report = build_execution_smoke_readiness_report(
        source_db_path=str(db_path),
        parent_id=parent_id,
        min_month_end_anchors=13,
        classification_registry_path=str(classification_registry_path),
    )

    assert report["status"] == "blocked"
    assert report["recommended_parent_id"] is None
    assert report["selected_parent"]["row_count"] > 0
    assert report["selected_parent"]["month_end_anchor_count"] < 13
    assert [blocker["code"] for blocker in report["preflight_blockers"]] == [
        "insufficient_month_end_anchors",
    ]


def test_execution_smoke_readiness_prefers_latest_feasible_raw_market_history_slice(tmp_path: Path) -> None:
    source_root = tmp_path / "source"
    source_root.mkdir()
    db_path, canonical_parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        source_root,
        stock_symbol_count=22,
    )
    history_artifact = assemble_market_history_slice(
        db_path=str(db_path),
        canonical_bar_set_ids=[canonical_parent_id],
    )

    report = build_execution_smoke_readiness_report(
        source_db_path=str(db_path),
        min_month_end_anchors=13,
        classification_registry_path=str(classification_registry_path),
    )

    assert report["status"] == "ready"
    assert report["recommended_parent_id"] == history_artifact["market_history_slice_id"]
    assert report["selected_parent"]["parent_class"] == "market_history_slice"
    assert report["selected_parent"]["price_basis"] == "raw"
    assert report["selected_parent"]["continuity"]["status"] == "continuous"


def test_execution_smoke_readiness_blocks_non_raw_parent(tmp_path: Path) -> None:
    source_root = tmp_path / "source"
    source_root.mkdir()
    db_path, parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        source_root,
        stock_symbol_count=22,
    )
    manifest_path = get_artifact_root(str(db_path)) / "canonical_bar_sets" / parent_id.removeprefix("cbs_") / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["price_basis"] = "split_adjusted"
    manifest_path.write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")

    report = build_execution_smoke_readiness_report(
        source_db_path=str(db_path),
        parent_id=parent_id,
        min_month_end_anchors=13,
        classification_registry_path=str(classification_registry_path),
    )

    assert report["status"] == "blocked"
    assert report["selected_parent"]["price_basis"] == "split_adjusted"
    assert [blocker["code"] for blocker in report["preflight_blockers"]] == [
        "parent_price_basis_not_raw",
    ]


def test_execution_smoke_readiness_surfaces_material_trading_date_gaps(tmp_path: Path) -> None:
    source_root = tmp_path / "source"
    source_root.mkdir()
    db_path, parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        source_root,
        stock_symbol_count=22,
    )
    rows_path = get_artifact_root(str(db_path)) / "canonical_bar_sets" / parent_id.removeprefix("cbs_") / "rows.jsonl"
    rows = [
        json.loads(line)
        for line in rows_path.read_text(encoding="utf-8").splitlines()
        if line
    ]
    removed_date = sorted({str(row["ts"])[:10] for row in rows})[20]
    rows_path.write_text(
        "\n".join(json.dumps(row, sort_keys=True) for row in rows if str(row["ts"])[:10] != removed_date) + "\n",
        encoding="utf-8",
    )

    report = build_execution_smoke_readiness_report(
        source_db_path=str(db_path),
        parent_id=parent_id,
        min_month_end_anchors=13,
        classification_registry_path=str(classification_registry_path),
    )

    assert report["status"] == "blocked"
    assert report["selected_parent"]["continuity"]["status"] == "gapped"
    assert report["selected_parent"]["continuity"]["missing_trading_dates_sample"] == [removed_date]
    assert [blocker["code"] for blocker in report["preflight_blockers"]] == [
        "missing_trading_dates",
    ]


def test_local_execution_smoke_blocks_before_artifacts_when_month_end_anchors_insufficient(tmp_path: Path) -> None:
    source_root = tmp_path / "source"
    source_root.mkdir()
    db_path, parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        source_root,
        stock_symbol_count=5,
        trading_day_count=40,
    )
    source_hash_before = _file_sha256(db_path)

    report = run_local_execution_smoke(
        source_db_path=str(db_path),
        smoke_root=str(tmp_path / "smoke"),
        parent_id=parent_id,
        classification_registry_path=str(classification_registry_path),
    )

    assert report["status"] == "blocked"
    assert report["copied_db_path"] != str(db_path)
    assert report["schema_repair"]["status"] == "current"
    assert report["selected_parent"]["parent_id"] == parent_id
    assert report["selected_parent"]["month_end_anchor_count"] < 13
    assert [blocker["code"] for blocker in report["preflight_blockers"]] == [
        "insufficient_month_end_anchors",
    ]
    assert Path(report["report_path"]).exists()
    assert not (Path(report["smoke_run_dir"]) / "prediction_artifacts").exists()
    assert not (Path(report["smoke_run_dir"]) / "execution_artifacts").exists()
    assert _file_sha256(db_path) == source_hash_before


def test_local_execution_smoke_copies_db_and_completes_fake_paper_run(tmp_path: Path) -> None:
    source_root = tmp_path / "source"
    source_root.mkdir()
    db_path, parent_id, classification_registry_path, _ = _build_rule_baseline_parent(
        source_root,
        stock_symbol_count=22,
    )
    source_hash_before = _file_sha256(db_path)

    report = run_local_execution_smoke(
        source_db_path=str(db_path),
        smoke_root=str(tmp_path / "smoke"),
        parent_id=parent_id,
        classification_registry_path=str(classification_registry_path),
        initial_cash=100_000.0,
    )

    assert report["status"] == "completed"
    assert report["source_db_fingerprint"]["value"] == source_hash_before
    assert _file_sha256(db_path) == source_hash_before
    assert report["selected_parent"]["parent_id"] == parent_id
    assert report["prediction_artifact_id"]
    assert report["simulation_run_id"]
    assert report["execution_run_id"]
    assert report["execution_status"]["reconciliation_status"] == "reconciled"
    assert report["final_cash_fill_summary"]["cash_usd"] >= 0.0
    assert report["final_cash_fill_summary"]["fill_count"] > 0
    assert report["final_cash_fill_summary"]["execution_result_counts"].get("filled", 0) > 0
    assert Path(report["report_path"]).exists()
    assert json.loads(Path(report["report_path"]).read_text(encoding="utf-8"))["status"] == "completed"

    with get_connection(str(db_path)) as conn:
        source_prediction_count = conn.execute("SELECT COUNT(*) AS count_total FROM prediction_artifacts").fetchone()
        source_execution_count = conn.execute("SELECT COUNT(*) AS count_total FROM execution_runs").fetchone()
    assert int(source_prediction_count["count_total"]) == 0
    assert int(source_execution_count["count_total"]) == 0


def _build_daily_marketdate_import(
    tmp_path: Path,
    db_path: Path,
    trade_date: date,
    *,
    status_override: str | None = None,
) -> str:
    assert is_trading_day(trade_date)
    import_batch_id = f"massive-flatfile-marketdate-{trade_date.isoformat()}"
    input_dir = tmp_path / import_batch_id
    input_dir.mkdir()
    input_path = input_dir / "AAA.csv"
    input_path.write_text(
        "\n".join(
            [
                "date,open,high,low,close,volume",
                f"{trade_date.isoformat()},100.00,101.00,99.00,100.50,1000000",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path=DEFAULT_SCHEMA_PATH,
        import_batch_id=import_batch_id,
    )
    if status_override is not None:
        with get_connection(str(db_path)) as conn:
            conn.execute(
                """
                UPDATE import_runs
                SET status = ?
                WHERE import_batch_id = ?
                """,
                (status_override, import_batch_id),
            )
            conn.commit()
    manifest_path = get_artifact_root(str(db_path)) / "import_runs" / import_batch_id / "manifest.json"
    return str(json.loads(manifest_path.read_text(encoding="utf-8"))["canonical_bar_set_id"])


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
