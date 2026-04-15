from __future__ import annotations

import json
import sqlite3
import threading
from datetime import date
from pathlib import Path

import pytest

from app.db.init_db import init_db
from app.market_data import nightly_massive
from app.market_data.nightly_massive import (
    acquire_nightly_lock,
    build_missing_massive_download_queue,
    build_nightly_massive_status,
    list_missing_backlog_dates,
    prune_successful_days,
    run_bootstrap_massive_backfill,
    run_nightly_massive,
    run_nightly_massive_precheck,
    write_nightly_massive_status,
)


def test_list_missing_backlog_dates_skips_completed_batches_and_orders_oldest_first(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    init_db(str(db_path), "app/db/schema.sql")

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO import_runs (
                import_batch_id,
                source,
                timeframe,
                input_path,
                status,
                started_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "massive-flatfile-marketdate-2024-11-04",
                "massive_tick_bars",
                "1d",
                "input",
                "completed",
                "2024-11-05T00:00:00Z",
            ),
        )

    backlog = list_missing_backlog_dates(
        db_path=str(db_path),
        import_batch_prefix="massive-flatfile-marketdate",
        backlog_trading_days=3,
        today=date(2024, 11, 6),
    )

    assert backlog == ["2024-11-01", "2024-11-05"]


def test_build_missing_massive_download_queue_returns_missing_dates_with_remote_paths(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    init_db(str(db_path), "app/db/schema.sql")

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO import_runs (
                import_batch_id,
                source,
                timeframe,
                input_path,
                status,
                started_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "massive-flatfile-marketdate-2024-11-04",
                "massive_tick_bars",
                "1d",
                "input",
                "completed",
                "2024-11-05T00:00:00Z",
            ),
        )

    queue = build_missing_massive_download_queue(
        db_path=str(db_path),
        import_batch_prefix="massive-flatfile-marketdate",
        remote_root="s3massive:flatfiles/us_stocks_sip/trades_v1",
        target_trading_days=3,
        today=date(2024, 11, 6),
    )

    assert [request.trade_date for request in queue] == ["2024-11-01", "2024-11-05"]
    assert [request.import_batch_id for request in queue] == [
        "massive-flatfile-marketdate-2024-11-01",
        "massive-flatfile-marketdate-2024-11-05",
    ]
    assert [request.remote_path for request in queue] == [
        "s3massive:flatfiles/us_stocks_sip/trades_v1/2024/11/2024-11-01.csv.gz",
        "s3massive:flatfiles/us_stocks_sip/trades_v1/2024/11/2024-11-05.csv.gz",
    ]


def test_build_missing_massive_download_queue_excludes_weekends_and_market_holidays(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    init_db(str(db_path), "app/db/schema.sql")

    queue = build_missing_massive_download_queue(
        db_path=str(db_path),
        import_batch_prefix="massive-flatfile-marketdate",
        remote_root="s3massive:flatfiles/us_stocks_sip/trades_v1",
        target_trading_days=4,
        today=date(2024, 7, 8),
    )

    assert [request.trade_date for request in queue] == [
        "2024-07-01",
        "2024-07-02",
        "2024-07-03",
        "2024-07-05",
    ]


def test_run_nightly_massive_precheck_reports_candidates_and_low_fd_blocker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    init_db(str(db_path), "app/db/schema.sql")

    raw_root.mkdir(parents=True, exist_ok=True)
    (raw_root / "2024-11-01.csv.gz").write_bytes(b"raw")
    (raw_root / "2024-11-02.csv.gz.part").write_bytes(b"partial")
    (raw_root / "2024-11-03.csv.gz.complete.json").write_text("{}\n", encoding="utf-8")

    incomplete_stage = staged_root / "marketdate" / "2024-11-01"
    incomplete_stage.mkdir(parents=True, exist_ok=True)
    (incomplete_stage / "tmp.txt").write_text("partial\n", encoding="utf-8")

    monkeypatch.setattr("app.market_data.nightly_massive._read_fd_limits", lambda: (256, 4096))
    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_backlog_dates",
        lambda **_: ["2024-11-01"],
    )

    report = run_nightly_massive_precheck(
        db_path=str(db_path),
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        semantic_lane="marketdate",
        import_batch_prefix="massive-flatfile-marketdate",
        mode="nightly",
        today=date(2024, 11, 6),
    )

    assert report["status"] == "blocked"
    assert "fd soft limit too low: 256 < 1024" in report["fatal_blockers"]
    assert report["raw_without_marker"] == ["2024-11-01.csv.gz"]
    assert report["raw_part_files"] == ["2024-11-02.csv.gz.part"]
    assert report["marker_without_raw"] == ["2024-11-03.csv.gz.complete.json"]
    assert report["incomplete_staged_dirs"] == ["2024-11-01"]
    assert Path(report["report_path"]).exists()


def test_prune_successful_days_removes_old_complete_stage_and_raw(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    semantic_lane = "marketdate"
    trade_date = "2024-11-04"
    import_batch_id = f"massive-flatfile-{semantic_lane}-{trade_date}"
    init_db(str(db_path), "app/db/schema.sql")

    raw_root.mkdir(parents=True, exist_ok=True)
    raw_path = raw_root / f"{trade_date}.csv.gz"
    raw_path.write_bytes(b"raw")
    nightly_massive._write_raw_complete_marker(
        raw_path=raw_path,
        remote_path=f"s3massive:flatfiles/us_stocks_sip/trades_v1/2024/11/{trade_date}.csv.gz",
    )
    staged_dir = staged_root / semantic_lane / trade_date
    staged_dir.mkdir(parents=True, exist_ok=True)
    (staged_dir / "manifest.json").write_text("{}\n", encoding="utf-8")
    (staged_dir / "_COMPLETE").write_text("2024-11-05T00:00:00Z\n", encoding="utf-8")

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO import_runs (
                import_batch_id,
                source,
                timeframe,
                input_path,
                status,
                started_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                import_batch_id,
                "massive_tick_bars",
                "1d",
                "input",
                "completed",
                "2024-11-05T00:00:00Z",
            ),
        )

    actions = prune_successful_days(
        db_path=str(db_path),
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        semantic_lane=semantic_lane,
        import_batch_prefix=f"massive-flatfile-{semantic_lane}",
        retention_days=7,
        today=date(2024, 11, 20),
    )

    assert actions == [
        {
            "trade_date": trade_date,
            "import_batch_id": import_batch_id,
            "raw_deleted": True,
            "staged_deleted": True,
        }
    ]
    assert not (raw_root / f"{trade_date}.csv.gz").exists()
    assert not nightly_massive._raw_complete_marker_path(raw_path).exists()
    assert not staged_dir.exists()


def test_run_nightly_massive_continues_after_per_date_failure_and_writes_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")

    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_backlog_dates",
        lambda **_: ["2024-11-04", "2024-11-05"],
    )
    monkeypatch.setattr(
        "app.market_data.nightly_massive._record_disk_check",
        lambda report, path, min_free_gb, reason: report["disk_checks"].append({"reason": reason}),
    )
    monkeypatch.setattr(
        "app.market_data.nightly_massive._download_trade_date",
        lambda remote_path, raw_path: raw_path.write_bytes(b"raw"),
    )

    staged_calls: list[str] = []

    def fake_stage(*, input_path: str, output_dir: str, semantic_lane: str, market_hours_only: bool) -> dict[str, object]:
        staged_path = Path(output_dir)
        staged_path.mkdir(parents=True, exist_ok=True)
        (staged_path / "manifest.json").write_text("{}\n", encoding="utf-8")
        (staged_path / "_COMPLETE").write_text("done\n", encoding="utf-8")
        staged_calls.append(output_dir)
        return {}

    import_calls: list[str] = []

    def fake_import(*, input_dir: str, db_path: str, schema_path: str, import_batch_id: str, source: str) -> None:
        import_calls.append(import_batch_id)
        if import_batch_id.endswith("2024-11-04"):
            raise RuntimeError("forced import failure")

    monkeypatch.setattr("app.market_data.nightly_massive.stream_ticks_to_daily_bars", fake_stage)
    monkeypatch.setattr("app.market_data.nightly_massive._run_import_quietly", fake_import)

    report = run_nightly_massive(
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        state_root=str(state_root),
        remote_root="s3massive:flatfiles/us_stocks_sip/trades_v1",
        semantic_lane="marketdate",
        market_hours_only=True,
        import_batch_prefix="massive-flatfile-marketdate",
        today=date(2024, 11, 6),
    )

    assert report["status"] == "completed_with_failures"
    assert [row["trade_date"] for row in report["date_results"]] == ["2024-11-04", "2024-11-05"]
    assert report["date_results"][0]["status"] == "failed"
    assert report["date_results"][1]["status"] == "completed"
    assert report["date_results"][0]["total_duration_seconds"] is not None
    assert report["date_results"][1]["total_duration_seconds"] is not None
    assert import_calls == [
        "massive-flatfile-marketdate-2024-11-04",
        "massive-flatfile-marketdate-2024-11-05",
    ]
    report_path = Path(report["report_path"])
    assert report_path.exists()
    persisted = json.loads(report_path.read_text(encoding="utf-8"))
    assert persisted["status"] == "completed_with_failures"
    status_path = state_root / "nightly_massive_status.json"
    assert status_path.exists()
    status = json.loads(status_path.read_text(encoding="utf-8"))
    assert status["runner"]["active"] is False
    assert status["latest_run"]["status"] == "completed_with_failures"
    assert status["latest_run"]["failure_count"] == 1


def test_run_nightly_massive_blocks_on_low_disk_before_download(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")

    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_backlog_dates",
        lambda **_: ["2024-11-04"],
    )

    def fake_disk_check(report, path, min_free_gb, reason) -> None:
        report["disk_checks"].append({"reason": reason})
        raise RuntimeError("download should not begin")

    download_called = {"called": False}

    def fake_download(*, remote_path: str, raw_path: Path) -> None:
        download_called["called"] = True

    monkeypatch.setattr("app.market_data.nightly_massive._record_disk_check", fake_disk_check)
    monkeypatch.setattr("app.market_data.nightly_massive._download_trade_date", fake_download)

    report = run_nightly_massive(
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        state_root=str(state_root),
        import_batch_prefix="massive-flatfile-marketdate",
        today=date(2024, 11, 6),
    )

    assert report["status"] == "failed"
    assert download_called == {"called": False}


def test_run_nightly_massive_blocks_on_precheck_before_download(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")

    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_backlog_dates",
        lambda **_: ["2024-11-04"],
    )
    monkeypatch.setattr("app.market_data.nightly_massive._read_fd_limits", lambda: (256, 4096))

    download_called = {"called": False}

    def fake_download(*, remote_path: str, raw_path: Path) -> None:
        download_called["called"] = True

    monkeypatch.setattr("app.market_data.nightly_massive._download_trade_date", fake_download)

    report = run_nightly_massive(
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        state_root=str(state_root),
        import_batch_prefix="massive-flatfile-marketdate",
        today=date(2024, 11, 6),
    )

    assert report["status"] == "blocked_precheck"
    assert download_called == {"called": False}
    assert report["precheck_status"] == "blocked"


def test_run_nightly_massive_quarantines_unmarked_raw_and_incomplete_stage_before_no_work(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")

    raw_root.mkdir(parents=True, exist_ok=True)
    legacy_raw = raw_root / "2025-11-03.csv.gz"
    legacy_raw.write_bytes(b"raw")
    lane_incomplete = staged_root / "marketdate" / "2025-11-03"
    lane_incomplete.mkdir(parents=True, exist_ok=True)
    (lane_incomplete / "tmp.txt").write_text("partial\n", encoding="utf-8")

    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_backlog_dates",
        lambda **_: [],
    )

    report = run_nightly_massive(
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        state_root=str(state_root),
        import_batch_prefix="massive-flatfile-marketdate",
        today=date(2024, 11, 6),
    )

    assert report["status"] == "no_work"
    assert any(action["type"] == "quarantine_raw" for action in report["quarantine_actions"])
    assert any(action["type"] == "quarantine_staged_dir" for action in report["quarantine_actions"])
    assert not legacy_raw.exists()
    assert not lane_incomplete.exists()
    assert (raw_root / "_quarantine_unmarked" / "2025-11-03.csv.gz").exists()
    assert (staged_root / "_quarantine_incomplete" / "2025-11-03").exists()


def test_run_nightly_massive_redownloads_existing_raw_without_completion_marker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")

    raw_root.mkdir(parents=True, exist_ok=True)
    stale_raw_path = raw_root / "2024-11-04.csv.gz"
    stale_raw_path.write_bytes(b"stale")

    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_backlog_dates",
        lambda **_: ["2024-11-04"],
    )
    monkeypatch.setattr(
        "app.market_data.nightly_massive._record_disk_check",
        lambda report, path, min_free_gb, reason: report["disk_checks"].append({"reason": reason}),
    )

    download_calls: list[str] = []

    def fake_download(*, remote_path: str, raw_path: Path) -> None:
        download_calls.append(remote_path)
        raw_path.write_bytes(b"fresh")
        nightly_massive._write_raw_complete_marker(raw_path=raw_path, remote_path=remote_path)

    def fake_stage(*, input_path: str, output_dir: str, semantic_lane: str, market_hours_only: bool) -> dict[str, object]:
        staged_path = Path(output_dir)
        staged_path.mkdir(parents=True, exist_ok=True)
        (staged_path / "manifest.json").write_text("{}\n", encoding="utf-8")
        (staged_path / "_COMPLETE").write_text("done\n", encoding="utf-8")
        return {}

    monkeypatch.setattr("app.market_data.nightly_massive._download_trade_date", fake_download)
    monkeypatch.setattr("app.market_data.nightly_massive.stream_ticks_to_daily_bars", fake_stage)
    monkeypatch.setattr("app.market_data.nightly_massive._run_import_quietly", lambda **_: None)

    report = run_nightly_massive(
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        state_root=str(state_root),
        import_batch_prefix="massive-flatfile-marketdate",
        today=date(2024, 11, 6),
    )

    assert report["status"] == "completed"
    assert download_calls == ["s3massive:flatfiles/us_stocks_sip/trades_v1/2024/11/2024-11-04.csv.gz"]
    assert stale_raw_path.read_bytes() == b"fresh"
    assert nightly_massive._raw_file_is_complete(stale_raw_path) is True


def test_run_nightly_massive_overlaps_next_prefetch_with_current_stage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")

    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_backlog_dates",
        lambda **_: ["2024-11-04", "2024-11-05"],
    )
    monkeypatch.setattr(
        "app.market_data.nightly_massive._record_disk_check",
        lambda report, path, min_free_gb, reason: report["disk_checks"].append({"reason": reason}),
    )

    second_prefetch_started = threading.Event()

    def fake_download(*, remote_path: str, raw_path: Path) -> None:
        raw_path.write_bytes(remote_path.encode("utf-8"))
        nightly_massive._write_raw_complete_marker(raw_path=raw_path, remote_path=remote_path)
        if remote_path.endswith("2024-11-05.csv.gz"):
            second_prefetch_started.set()

    def fake_stage(*, input_path: str, output_dir: str, semantic_lane: str, market_hours_only: bool) -> dict[str, object]:
        if input_path.endswith("2024-11-04.csv.gz"):
            assert second_prefetch_started.wait(timeout=1)
        staged_path = Path(output_dir)
        staged_path.mkdir(parents=True, exist_ok=True)
        (staged_path / "manifest.json").write_text("{}\n", encoding="utf-8")
        (staged_path / "_COMPLETE").write_text("done\n", encoding="utf-8")
        return {}

    monkeypatch.setattr("app.market_data.nightly_massive._download_trade_date", fake_download)
    monkeypatch.setattr("app.market_data.nightly_massive.stream_ticks_to_daily_bars", fake_stage)
    monkeypatch.setattr("app.market_data.nightly_massive._run_import_quietly", lambda **_: None)

    report = run_nightly_massive(
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        state_root=str(state_root),
        import_batch_prefix="massive-flatfile-marketdate",
        prefetch_enabled=True,
        today=date(2024, 11, 6),
    )

    assert report["status"] == "completed"
    assert report["pipeline_mode"] == "one_ahead_prefetch_v1"
    assert report["date_results"][0]["download_mode"] == "prefetched"
    assert report["date_results"][1]["download_mode"] == "prefetched"
    assert any(
        event["trade_date"] == "2024-11-05" and event["event"] == "started"
        for event in report["prefetch_events"]
    )
    assert report["prefetch_failures"] == []


def test_run_nightly_massive_retries_failed_prefetch_synchronously(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")

    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_backlog_dates",
        lambda **_: ["2024-11-04", "2024-11-05"],
    )
    monkeypatch.setattr(
        "app.market_data.nightly_massive._record_disk_check",
        lambda report, path, min_free_gb, reason: report["disk_checks"].append({"reason": reason}),
    )

    download_counts: dict[str, int] = {}

    def fake_download(*, remote_path: str, raw_path: Path) -> None:
        count = download_counts.get(remote_path, 0) + 1
        download_counts[remote_path] = count
        if remote_path.endswith("2024-11-05.csv.gz") and count == 1:
            raise RuntimeError("forced prefetch failure")
        raw_path.write_bytes(remote_path.encode("utf-8"))
        nightly_massive._write_raw_complete_marker(raw_path=raw_path, remote_path=remote_path)

    def fake_stage(*, input_path: str, output_dir: str, semantic_lane: str, market_hours_only: bool) -> dict[str, object]:
        staged_path = Path(output_dir)
        staged_path.mkdir(parents=True, exist_ok=True)
        (staged_path / "manifest.json").write_text("{}\n", encoding="utf-8")
        (staged_path / "_COMPLETE").write_text("done\n", encoding="utf-8")
        return {}

    monkeypatch.setattr("app.market_data.nightly_massive._download_trade_date", fake_download)
    monkeypatch.setattr("app.market_data.nightly_massive.stream_ticks_to_daily_bars", fake_stage)
    monkeypatch.setattr("app.market_data.nightly_massive._run_import_quietly", lambda **_: None)

    report = run_nightly_massive(
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        state_root=str(state_root),
        import_batch_prefix="massive-flatfile-marketdate",
        prefetch_enabled=True,
        today=date(2024, 11, 6),
    )

    assert report["status"] == "completed"
    assert report["date_results"][1]["download_mode"] == "retry_after_prefetch_failure"
    assert report["prefetch_failures"][0]["trade_date"] == "2024-11-05"
    assert download_counts["s3massive:flatfiles/us_stocks_sip/trades_v1/2024/11/2024-11-05.csv.gz"] == 2


def test_run_nightly_massive_resets_failed_deterministic_batch_before_retry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    artifact_root = tmp_path / "market_data_artifacts"
    init_db(str(db_path), "app/db/schema.sql")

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
                failure_reason
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "massive-flatfile-marketdate-2024-11-04",
                "massive_tick_bars",
                "1d",
                "input",
                "failed",
                "2024-11-05T00:00:00Z",
                "forced",
            ),
        )
        conn.execute(
            """
            INSERT INTO price_bars (
                ticker, timeframe, ts, open, high, low, close, volume, source, import_batch_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("A", "1d", "2024-11-04T00:00:00Z", 1.0, 1.0, 1.0, 1.0, 1, "massive_tick_bars", "massive-flatfile-marketdate-2024-11-04"),
        )
        conn.execute(
            """
            INSERT INTO rejected_rows (
                import_batch_id, ticker, file_path, raw_row_json, issues_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("massive-flatfile-marketdate-2024-11-04", "A", "file.csv", "{}", "[]", "2024-11-05T00:00:00Z"),
        )

    (artifact_root / "import_runs" / "massive-flatfile-marketdate-2024-11-04").mkdir(parents=True, exist_ok=True)
    (artifact_root / "rejected_raw_row_logs" / "massive-flatfile-marketdate-2024-11-04").mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_backlog_dates",
        lambda **_: ["2024-11-04"],
    )
    monkeypatch.setattr(
        "app.market_data.nightly_massive._record_disk_check",
        lambda report, path, min_free_gb, reason: report["disk_checks"].append({"reason": reason}),
    )

    def fake_download(*, remote_path: str, raw_path: Path) -> None:
        raw_path.write_bytes(b"raw")
        nightly_massive._write_raw_complete_marker(raw_path=raw_path, remote_path=remote_path)

    def fake_stage(*, input_path: str, output_dir: str, semantic_lane: str, market_hours_only: bool) -> dict[str, object]:
        staged_path = Path(output_dir)
        staged_path.mkdir(parents=True, exist_ok=True)
        (staged_path / "manifest.json").write_text("{}\n", encoding="utf-8")
        (staged_path / "_COMPLETE").write_text("done\n", encoding="utf-8")
        return {}

    monkeypatch.setattr("app.market_data.nightly_massive._download_trade_date", fake_download)
    monkeypatch.setattr("app.market_data.nightly_massive.stream_ticks_to_daily_bars", fake_stage)
    monkeypatch.setattr("app.market_data.nightly_massive._run_import_quietly", lambda **_: None)

    report = run_nightly_massive(
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        state_root=str(state_root),
        import_batch_prefix="massive-flatfile-marketdate",
        prefetch_enabled=False,
        today=date(2024, 11, 6),
    )

    assert report["status"] == "completed"
    assert report["retry_resets"][0]["import_batch_id"] == "massive-flatfile-marketdate-2024-11-04"
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM import_runs WHERE import_batch_id = ?", ("massive-flatfile-marketdate-2024-11-04",)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM price_bars WHERE import_batch_id = ?", ("massive-flatfile-marketdate-2024-11-04",)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM rejected_rows WHERE import_batch_id = ?", ("massive-flatfile-marketdate-2024-11-04",)).fetchone()[0] == 0
    assert not (artifact_root / "import_runs" / "massive-flatfile-marketdate-2024-11-04").exists()
    assert not (artifact_root / "rejected_raw_row_logs" / "massive-flatfile-marketdate-2024-11-04").exists()


def test_acquire_nightly_lock_rejects_live_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lock_path = tmp_path / "nightly_massive.lock.json"
    first_handle = acquire_nightly_lock(lock_path=lock_path, command_name="nightly-massive")

    monkeypatch.setattr(
        "app.market_data.nightly_massive._read_pid_command",
        lambda pid: "python app/main.py nightly-massive",
    )

    with pytest.raises(RuntimeError, match="nightly lock is busy"):
        acquire_nightly_lock(lock_path=lock_path, command_name="nightly-massive")

    first_handle.lock_path.unlink(missing_ok=True)


def test_write_nightly_massive_status_reports_readiness_and_live_runner(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")
    raw_root.mkdir(parents=True, exist_ok=True)
    staged_root.mkdir(parents=True, exist_ok=True)
    (raw_root / "sample.csv.gz").write_bytes(b"raw")
    (staged_root / "sample.txt").write_text("stage\n", encoding="utf-8")

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO import_runs (
                import_batch_id,
                source,
                timeframe,
                input_path,
                status,
                started_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "massive-flatfile-marketdate-2024-11-04",
                "massive_tick_bars",
                "1d",
                "input",
                "completed",
                "2024-11-05T00:00:00Z",
            ),
        )

    report_root = log_root / "nightly_massive_reports"
    report_root.mkdir(parents=True, exist_ok=True)
    (report_root / "20241105000000.json").write_text(
        json.dumps(
            {
                "command_name": "nightly-massive",
                "started_at": "2024-11-05T00:00:00Z",
                "completed_at": "2024-11-05T00:10:00Z",
                "status": "completed",
                "failure_reason": None,
                "pipeline_mode": "one_ahead_prefetch_v1",
                "current_trade_date": "2024-11-04",
                "prefetch_trade_date": "2024-11-05",
                "prefetch_state": "running",
                "queued_trade_dates": ["2024-11-04"],
                "date_results": [{"trade_date": "2024-11-04", "status": "completed"}],
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "app.market_data.nightly_massive._read_pid_command",
        lambda pid: "python app/main.py nightly-massive",
    )

    lock_handle = acquire_nightly_lock(lock_path=state_root / "nightly_massive.lock.json", command_name="nightly-massive")
    try:
        status = write_nightly_massive_status(
            db_path=str(db_path),
            raw_root=str(raw_root),
            staged_root=str(staged_root),
            log_root=str(log_root),
            state_root=str(state_root),
            semantic_lane="marketdate",
            import_batch_prefix="massive-flatfile-marketdate",
            min_free_gb=100,
            target_trading_days=2,
            today=date(2024, 11, 6),
        )
    finally:
        lock_handle.lock_path.unlink(missing_ok=True)

    assert status["runner"]["active"] is True
    assert status["runner"]["current_trade_date"] == "2024-11-04"
    assert status["runner"]["prefetch_trade_date"] == "2024-11-05"
    assert status["runner"]["prefetch_state"] == "running"
    assert status["readiness"]["ready"] is False
    assert status["readiness"]["completed_recent_trading_days"] == 1
    assert status["readiness"]["missing_trade_dates"] == ["2024-11-05"]
    assert status["latest_run"]["status"] == "completed"
    assert status["disk"]["raw_root_bytes"] > 0
    persisted = json.loads((state_root / "nightly_massive_status.json").read_text(encoding="utf-8"))
    assert persisted["status_version"] == 1


def test_build_nightly_massive_status_readiness_matches_shared_missing_queue(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    init_db(str(db_path), "app/db/schema.sql")

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO import_runs (
                import_batch_id,
                source,
                timeframe,
                input_path,
                status,
                started_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "massive-flatfile-marketdate-2024-11-04",
                "massive_tick_bars",
                "1d",
                "input",
                "completed",
                "2024-11-05T00:00:00Z",
            ),
        )

    queue = build_missing_massive_download_queue(
        db_path=str(db_path),
        import_batch_prefix="massive-flatfile-marketdate",
        remote_root="s3massive:flatfiles/us_stocks_sip/trades_v1",
        target_trading_days=3,
        today=date(2024, 11, 6),
    )
    status = build_nightly_massive_status(
        db_path=str(db_path),
        raw_root=str(tmp_path / "raw"),
        staged_root=str(tmp_path / "staged"),
        log_root=str(tmp_path / "logs"),
        state_root=str(tmp_path / "state"),
        semantic_lane="marketdate",
        import_batch_prefix="massive-flatfile-marketdate",
        target_trading_days=3,
        today=date(2024, 11, 6),
    )

    assert status["readiness"]["missing_trade_dates"] == [request.trade_date for request in queue]


def test_build_nightly_massive_status_can_reuse_cached_directory_sizes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    state_root = tmp_path / "state"
    state_root.mkdir(parents=True, exist_ok=True)
    init_db(str(db_path), "app/db/schema.sql")
    (state_root / "nightly_massive_status.json").write_text(
        json.dumps(
            {
                "disk": {
                    "raw_root_bytes": 123,
                    "staged_root_bytes": 456,
                }
            }
        )
        + "\n",
        encoding="utf-8",
    )

    def fail_directory_walk(path: Path) -> int:
        raise AssertionError("directory size walk should be skipped")

    monkeypatch.setattr("app.market_data.nightly_massive._directory_size_bytes", fail_directory_walk)

    status = build_nightly_massive_status(
        db_path=str(db_path),
        raw_root=str(tmp_path / "raw"),
        staged_root=str(tmp_path / "staged"),
        log_root=str(tmp_path / "logs"),
        state_root=str(state_root),
        semantic_lane="marketdate",
        import_batch_prefix="massive-flatfile-marketdate",
        target_trading_days=1,
        today=date(2024, 11, 6),
        recalculate_directory_sizes=False,
    )

    assert status["disk"]["raw_root_bytes"] == 123
    assert status["disk"]["staged_root_bytes"] == 456


def test_build_nightly_massive_status_includes_bootstrap_report_history(tmp_path: Path) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    log_root = tmp_path / "logs"
    init_db(str(db_path), "app/db/schema.sql")

    bootstrap_root = log_root / "bootstrap_massive_reports"
    bootstrap_root.mkdir(parents=True, exist_ok=True)
    (bootstrap_root / "20241106000000.json").write_text(
        json.dumps(
            {
                "command_name": "bootstrap-massive-backfill",
                "started_at": "2024-11-06T00:00:00Z",
                "completed_at": "2024-11-06T00:20:00Z",
                "status": "completed_with_failures",
                "failure_reason": "1 trade date(s) failed",
                "queued_trade_dates": ["2024-11-01", "2024-11-04"],
                "date_results": [
                    {"trade_date": "2024-11-01", "status": "failed"},
                    {"trade_date": "2024-11-04", "status": "completed"},
                ],
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    status = build_nightly_massive_status(
        db_path=str(db_path),
        raw_root=str(tmp_path / "raw"),
        staged_root=str(tmp_path / "staged"),
        log_root=str(log_root),
        state_root=str(tmp_path / "state"),
        semantic_lane="marketdate",
        import_batch_prefix="massive-flatfile-marketdate",
        target_trading_days=1,
        today=date(2024, 11, 6),
    )

    assert status["latest_run"]["command_name"] == "bootstrap-massive-backfill"
    assert status["latest_run"]["failure_count"] == 1
    assert status["recent_runs"][0]["success_count"] == 1


def test_run_bootstrap_massive_backfill_continues_after_per_date_failure_and_writes_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")

    monkeypatch.setattr(
        "app.market_data.nightly_massive.list_missing_readiness_dates",
        lambda **_: ["2024-10-31", "2024-11-01"],
    )
    monkeypatch.setattr(
        "app.market_data.nightly_massive._record_disk_check",
        lambda report, path, min_free_gb, reason: report["disk_checks"].append({"reason": reason}),
    )
    monkeypatch.setattr(
        "app.market_data.nightly_massive._download_trade_date",
        lambda remote_path, raw_path: raw_path.write_bytes(b"raw"),
    )

    def fake_stage(*, input_path: str, output_dir: str, semantic_lane: str, market_hours_only: bool) -> dict[str, object]:
        staged_path = Path(output_dir)
        staged_path.mkdir(parents=True, exist_ok=True)
        (staged_path / "manifest.json").write_text("{}\n", encoding="utf-8")
        (staged_path / "_COMPLETE").write_text("done\n", encoding="utf-8")
        return {}

    def fake_import(*, input_dir: str, db_path: str, schema_path: str, import_batch_id: str, source: str) -> None:
        if import_batch_id.endswith("2024-10-31"):
            raise RuntimeError("forced bootstrap import failure")

    monkeypatch.setattr("app.market_data.nightly_massive.stream_ticks_to_daily_bars", fake_stage)
    monkeypatch.setattr("app.market_data.nightly_massive._run_import_quietly", fake_import)

    report = run_bootstrap_massive_backfill(
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        raw_root=str(raw_root),
        staged_root=str(staged_root),
        log_root=str(log_root),
        state_root=str(state_root),
        import_batch_prefix="massive-flatfile-marketdate",
        readiness_trading_days=60,
        today=date(2024, 11, 6),
    )

    assert report["status"] == "completed_with_failures"
    assert [row["trade_date"] for row in report["date_results"]] == ["2024-10-31", "2024-11-01"]
    assert "bootstrap_massive_reports" in report["report_path"]
    status = json.loads((state_root / "nightly_massive_status.json").read_text(encoding="utf-8"))
    assert status["latest_run"]["command_name"] == "bootstrap-massive-backfill"
    assert status["latest_run"]["status"] == "completed_with_failures"


def test_run_bootstrap_massive_backfill_respects_shared_lock(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "stock_data.sqlite3"
    raw_root = tmp_path / "raw"
    staged_root = tmp_path / "staged"
    log_root = tmp_path / "logs"
    state_root = tmp_path / "state"
    init_db(str(db_path), "app/db/schema.sql")

    monkeypatch.setattr(
        "app.market_data.nightly_massive._read_pid_command",
        lambda pid: "python app/main.py nightly-massive",
    )

    lock_handle = acquire_nightly_lock(lock_path=state_root / "nightly_massive.lock.json", command_name="nightly-massive")
    try:
        report = run_bootstrap_massive_backfill(
            db_path=str(db_path),
            schema_path="app/db/schema.sql",
            raw_root=str(raw_root),
            staged_root=str(staged_root),
            log_root=str(log_root),
            state_root=str(state_root),
            import_batch_prefix="massive-flatfile-marketdate",
            today=date(2024, 11, 6),
        )
    finally:
        lock_handle.lock_path.unlink(missing_ok=True)

    assert report["status"] == "lock_busy"
