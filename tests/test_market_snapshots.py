from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

from app.db.init_db import init_db
from app.market_data.artifacts import get_market_data_artifact_root
from app.market_data.snapshots import (
    export_market_snapshot,
    refresh_ml_workspace,
    sync_market_snapshot,
    verify_market_snapshot,
)


def test_market_snapshot_export_writes_verified_snapshot_and_latest_pointer(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    snapshot_root = tmp_path / "snapshots"
    init_db(str(db_path), "app/db/schema.sql")
    _seed_market_data(db_path)

    result = export_market_snapshot(
        db_path=str(db_path),
        snapshot_root=str(snapshot_root),
        skip_if_no_change=False,
    )

    assert result["status"] == "exported"
    snapshot_dir = Path(result["snapshot_dir"])
    assert snapshot_dir.exists()
    verification = verify_market_snapshot(snapshot_dir=str(snapshot_dir))
    assert verification["status"] == "ok"

    manifest = json.loads((snapshot_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["snapshot_state"]["latest_completed_import_batch_id"] == "massive-flatfile-marketdate-2026-04-02"
    assert manifest["snapshot_state"]["price_bars_row_count"] == 2

    latest_pointer = json.loads((snapshot_root / "latest.json").read_text(encoding="utf-8"))
    assert latest_pointer["market_snapshot_id"] == result["market_snapshot_id"]


def test_market_snapshot_export_can_skip_when_state_has_not_changed(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    snapshot_root = tmp_path / "snapshots"
    init_db(str(db_path), "app/db/schema.sql")
    _seed_market_data(db_path)

    first = export_market_snapshot(
        db_path=str(db_path),
        snapshot_root=str(snapshot_root),
    )
    second = export_market_snapshot(
        db_path=str(db_path),
        snapshot_root=str(snapshot_root),
        skip_if_no_change=True,
    )

    assert first["status"] == "exported"
    assert second["status"] == "no_change"
    assert second["market_snapshot_id"] == first["market_snapshot_id"]


def test_market_snapshot_sync_and_ml_workspace_refresh_use_local_snapshot_cache(tmp_path: Path) -> None:
    server_root = tmp_path / "server"
    source_db_path = server_root / "stock_data.sqlite3"
    snapshot_root = server_root / "snapshots"
    cache_root = tmp_path / "cache"
    workspace_root = tmp_path / "ml_workspaces"
    init_db(str(source_db_path), "app/db/schema.sql")
    _seed_market_data(source_db_path)

    exported = export_market_snapshot(
        db_path=str(source_db_path),
        snapshot_root=str(snapshot_root),
    )
    synced = sync_market_snapshot(
        source_snapshot_root=str(snapshot_root),
        cache_root=str(cache_root),
    )
    refreshed = refresh_ml_workspace(
        cache_root=str(cache_root),
        workspace_root=str(workspace_root),
    )

    assert exported["market_snapshot_id"] == synced["market_snapshot_id"] == refreshed["market_snapshot_id"]
    cached_snapshot_dir = Path(synced["snapshot_dir"])
    assert verify_market_snapshot(snapshot_dir=str(cached_snapshot_dir))["status"] == "ok"

    workspace_dir = Path(refreshed["workspace_dir"])
    assert (workspace_dir / "stock_data.sqlite3").exists()
    assert (workspace_dir / "market_data_artifacts").exists()
    workspace_manifest = json.loads((workspace_dir / "workspace_manifest.json").read_text(encoding="utf-8"))
    assert workspace_manifest["market_snapshot_id"] == synced["market_snapshot_id"]

    existing = refresh_ml_workspace(
        cache_root=str(cache_root),
        workspace_root=str(workspace_root),
    )
    assert existing["status"] == "existing"
    assert existing["market_snapshot_id"] == synced["market_snapshot_id"]


def _seed_market_data(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO import_runs (
                import_batch_id,
                source,
                timeframe,
                input_path,
                status,
                started_at,
                completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "massive-flatfile-marketdate-2026-04-02",
                "massive_tick_bars",
                "1d",
                "input",
                "completed",
                "2026-04-03T00:00:00Z",
                "2026-04-03T00:05:00Z",
            ),
        )
        conn.executemany(
            """
            INSERT INTO price_bars (
                ticker, timeframe, ts, open, high, low, close, volume, source, import_batch_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("AAPL", "1d", "2026-04-02T00:00:00Z", 1.0, 2.0, 1.0, 2.0, 100, "massive_tick_bars", "massive-flatfile-marketdate-2026-04-02"),
                ("MSFT", "1d", "2026-04-02T00:00:00Z", 3.0, 4.0, 3.0, 4.0, 200, "massive_tick_bars", "massive-flatfile-marketdate-2026-04-02"),
            ],
        )
    artifact_root = get_market_data_artifact_root(str(db_path))
    run_dir = artifact_root / "import_runs" / "massive-flatfile-marketdate-2026-04-02"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "manifest.json").write_text('{"status":"completed"}\n', encoding="utf-8")
