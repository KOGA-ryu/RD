from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import signal
import socket
import sqlite3
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
import resource

from app.db.init_db import init_db
from app.market_data.artifacts import get_artifact_root as get_market_data_artifact_root
from app.market_data.import_runner import run_import
from app.market_data.market_calendar import list_recent_trading_days, market_today
from app.market_data.tick_staging import stream_ticks_to_daily_bars


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_ROOT = os.environ.get("RAW_ROOT", "/Users/kogaryu/dev/rudedude_data/raw/massive")
DEFAULT_STAGED_ROOT = os.environ.get("STAGED_ROOT", "/Users/kogaryu/dev/rudedude_data/staged")
DEFAULT_LOG_ROOT = os.environ.get("LOG_ROOT", "/Users/kogaryu/dev/rudedude_data/logs")
DEFAULT_REMOTE_ROOT = os.environ.get("REMOTE_ROOT", "s3massive:flatfiles/us_stocks_sip/trades_v1")
DEFAULT_SEMANTIC_LANE = os.environ.get("SEMANTIC_LANE", "marketdate")
DEFAULT_MARKET_HOURS_ONLY = os.environ.get("MARKET_HOURS_ONLY", "false").lower() == "true"
DEFAULT_RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "7"))
DEFAULT_BACKLOG_TRADING_DAYS = int(os.environ.get("BACKLOG_TRADING_DAYS", "10"))
DEFAULT_READINESS_TRADING_DAYS = int(os.environ.get("READINESS_TRADING_DAYS", "60"))
DEFAULT_MIN_FREE_GB = float(os.environ.get("MIN_FREE_GB", "100"))
DEFAULT_STATE_ROOT = os.environ.get("STATE_ROOT", str(Path(DEFAULT_LOG_ROOT).parent / "state"))
DEFAULT_PREFETCH_ENABLED = os.environ.get("PREFETCH_ENABLED", "true").lower() == "true"
DEFAULT_COMMAND_NAME = "nightly-massive"
DEFAULT_BOOTSTRAP_COMMAND_NAME = "bootstrap-massive-backfill"
LOCK_FILENAME = "nightly_massive.lock.json"
STATUS_FILENAME = "nightly_massive_status.json"
NIGHTLY_REPORT_DIRNAME = "nightly_massive_reports"
BOOTSTRAP_REPORT_DIRNAME = "bootstrap_massive_reports"
PRECHECK_REPORT_DIRNAME = "nightly_massive_prechecks"
STATUS_VERSION = 1
RAW_COMPLETE_MARKER_SUFFIX = ".complete.json"
MIN_SAFE_FD_SOFT_LIMIT = 1024
RAW_QUARANTINE_DIRNAME = "_quarantine_unmarked"
STAGED_QUARANTINE_DIRNAME = "_quarantine_incomplete"


@dataclass(frozen=True)
class LockHandle:
    lock_path: Path
    payload: dict[str, object]


@dataclass
class PrefetchDownload:
    trade_date: str
    remote_path: str
    raw_path: Path
    thread: threading.Thread
    started_at: str
    completed_at: str | None = None
    error_type: str | None = None
    error_message: str | None = None

    @property
    def state(self) -> str:
        if self.thread.is_alive():
            return "running"
        if self.error_type is not None:
            return "failed"
        return "completed"


@dataclass(frozen=True)
class MassiveDownloadRequest:
    trade_date: str
    import_batch_id: str
    remote_path: str


def run_nightly_massive(
    *,
    db_path: str,
    schema_path: str,
    raw_root: str = DEFAULT_RAW_ROOT,
    staged_root: str = DEFAULT_STAGED_ROOT,
    log_root: str = DEFAULT_LOG_ROOT,
    remote_root: str = DEFAULT_REMOTE_ROOT,
    semantic_lane: str = DEFAULT_SEMANTIC_LANE,
    market_hours_only: bool = DEFAULT_MARKET_HOURS_ONLY,
    import_batch_prefix: str | None = None,
    retention_days: int = DEFAULT_RETENTION_DAYS,
    backlog_trading_days: int = DEFAULT_BACKLOG_TRADING_DAYS,
    min_free_gb: float = DEFAULT_MIN_FREE_GB,
    prefetch_enabled: bool = DEFAULT_PREFETCH_ENABLED,
    state_root: str | None = None,
    command_name: str = DEFAULT_COMMAND_NAME,
    today: date | None = None,
) -> dict[str, object]:
    return _run_massive_ingest(
        db_path=db_path,
        schema_path=schema_path,
        raw_root=raw_root,
        staged_root=staged_root,
        log_root=log_root,
        remote_root=remote_root,
        semantic_lane=semantic_lane,
        market_hours_only=market_hours_only,
        import_batch_prefix=import_batch_prefix,
        retention_days=retention_days,
        backlog_trading_days=backlog_trading_days,
        min_free_gb=min_free_gb,
        prefetch_enabled=prefetch_enabled,
        state_root=state_root,
        command_name=command_name,
        report_artifact_type="nightly_massive_run",
        report_dirname=NIGHTLY_REPORT_DIRNAME,
        today=today,
    )


def run_bootstrap_massive_backfill(
    *,
    db_path: str,
    schema_path: str,
    raw_root: str = DEFAULT_RAW_ROOT,
    staged_root: str = DEFAULT_STAGED_ROOT,
    log_root: str = DEFAULT_LOG_ROOT,
    remote_root: str = DEFAULT_REMOTE_ROOT,
    semantic_lane: str = DEFAULT_SEMANTIC_LANE,
    market_hours_only: bool = DEFAULT_MARKET_HOURS_ONLY,
    import_batch_prefix: str | None = None,
    retention_days: int = DEFAULT_RETENTION_DAYS,
    readiness_trading_days: int = DEFAULT_READINESS_TRADING_DAYS,
    min_free_gb: float = DEFAULT_MIN_FREE_GB,
    prefetch_enabled: bool = DEFAULT_PREFETCH_ENABLED,
    state_root: str | None = None,
    command_name: str = DEFAULT_BOOTSTRAP_COMMAND_NAME,
    today: date | None = None,
) -> dict[str, object]:
    return _run_massive_ingest(
        db_path=db_path,
        schema_path=schema_path,
        raw_root=raw_root,
        staged_root=staged_root,
        log_root=log_root,
        remote_root=remote_root,
        semantic_lane=semantic_lane,
        market_hours_only=market_hours_only,
        import_batch_prefix=import_batch_prefix,
        retention_days=retention_days,
        backlog_trading_days=readiness_trading_days,
        min_free_gb=min_free_gb,
        prefetch_enabled=prefetch_enabled,
        state_root=state_root,
        command_name=command_name,
        report_artifact_type="bootstrap_massive_backfill_run",
        report_dirname=BOOTSTRAP_REPORT_DIRNAME,
        queue_trade_dates_fn=list_missing_readiness_dates,
        today=today,
    )


def run_nightly_massive_precheck(
    *,
    db_path: str,
    raw_root: str = DEFAULT_RAW_ROOT,
    staged_root: str = DEFAULT_STAGED_ROOT,
    log_root: str = DEFAULT_LOG_ROOT,
    semantic_lane: str = DEFAULT_SEMANTIC_LANE,
    import_batch_prefix: str | None = None,
    backlog_trading_days: int = DEFAULT_BACKLOG_TRADING_DAYS,
    target_trading_days: int = DEFAULT_READINESS_TRADING_DAYS,
    mode: str = "nightly",
    today: date | None = None,
) -> dict[str, object]:
    _load_repo_env_file()

    import_batch_prefix = import_batch_prefix or f"massive-flatfile-{semantic_lane}"
    queue_trade_dates = _queue_trade_dates_for_mode(
        mode=mode,
        db_path=db_path,
        import_batch_prefix=import_batch_prefix,
        backlog_trading_days=backlog_trading_days,
        target_trading_days=target_trading_days,
        today=today,
    )
    precheck = _build_run_precheck(
        db_path=db_path,
        raw_root=Path(raw_root),
        staged_root=Path(staged_root),
        log_root=Path(log_root),
        semantic_lane=semantic_lane,
        import_batch_prefix=import_batch_prefix,
        queued_trade_dates=queue_trade_dates,
        mode=mode,
        today=today,
    )
    report_root = Path(log_root) / PRECHECK_REPORT_DIRNAME
    report_root.mkdir(parents=True, exist_ok=True)
    report_path = report_root / f"{precheck['generated_at'].replace(':', '').replace('-', '')}-{mode}.json"
    precheck["report_path"] = str(report_path)
    _write_report(report_path, precheck)
    return precheck


def build_nightly_massive_status(
    *,
    db_path: str,
    raw_root: str = DEFAULT_RAW_ROOT,
    staged_root: str = DEFAULT_STAGED_ROOT,
    log_root: str = DEFAULT_LOG_ROOT,
    state_root: str | None = None,
    semantic_lane: str = DEFAULT_SEMANTIC_LANE,
    import_batch_prefix: str | None = None,
    min_free_gb: float = DEFAULT_MIN_FREE_GB,
    target_trading_days: int = DEFAULT_READINESS_TRADING_DAYS,
    today: date | None = None,
    recalculate_directory_sizes: bool = True,
) -> dict[str, object]:
    _load_repo_env_file()

    import_batch_prefix = import_batch_prefix or f"massive-flatfile-{semantic_lane}"
    raw_root_path = Path(raw_root)
    staged_root_path = Path(staged_root)
    log_root_path = Path(log_root)
    state_root_path = Path(state_root or DEFAULT_STATE_ROOT)
    lock_path = state_root_path / LOCK_FILENAME
    previous_status = _read_json_file(state_root_path / STATUS_FILENAME)
    recent_runs = _load_recent_run_summaries(log_root_path)
    readiness = _build_readiness_snapshot(
        db_path=db_path,
        import_batch_prefix=import_batch_prefix,
        target_trading_days=target_trading_days,
        today=today,
    )
    lock_payload = _read_json_file(lock_path)
    runner_active = lock_path.exists() and not _lock_is_stale(lock_payload)
    fd_limit_soft, fd_limit_hard = _read_fd_limits()
    latest_run = recent_runs[0] if recent_runs else None
    status = {
        "artifact_type": "nightly_massive_status",
        "status_version": STATUS_VERSION,
        "generated_at": _utc_now(),
        "db_path": db_path,
        "fd_limit_soft": fd_limit_soft,
        "fd_limit_hard": fd_limit_hard,
        "precheck_status": None if latest_run is None else latest_run.get("precheck_status"),
        "precheck_report_path": None if latest_run is None else latest_run.get("precheck_report_path"),
        "runner": {
            "active": runner_active,
            "lock_path": str(lock_path),
            "lock_payload": lock_payload if runner_active else None,
        },
        "disk": {
            "free_gb": _disk_snapshot(_disk_usage_anchor(raw_root_path))["free_gb"],
            "min_free_gb": min_free_gb,
            "raw_root_bytes": _resolve_directory_size_bytes(
                path=raw_root_path,
                previous_status=previous_status,
                key="raw_root_bytes",
                recalculate=recalculate_directory_sizes,
            ),
            "staged_root_bytes": _resolve_directory_size_bytes(
                path=staged_root_path,
                previous_status=previous_status,
                key="staged_root_bytes",
                recalculate=recalculate_directory_sizes,
            ),
        },
        "latest_run": latest_run,
        "recent_runs": recent_runs,
        "pipeline_mode": None if latest_run is None else latest_run.get("pipeline_mode"),
        "readiness": readiness,
    }
    if runner_active and isinstance(latest_run, dict):
        status["runner"]["current_trade_date"] = latest_run.get("current_trade_date")
        status["runner"]["prefetch_trade_date"] = latest_run.get("prefetch_trade_date")
        status["runner"]["prefetch_state"] = latest_run.get("prefetch_state")
    else:
        status["runner"]["current_trade_date"] = None
        status["runner"]["prefetch_trade_date"] = None
        status["runner"]["prefetch_state"] = None

    return status


def write_nightly_massive_status(
    *,
    db_path: str,
    raw_root: str = DEFAULT_RAW_ROOT,
    staged_root: str = DEFAULT_STAGED_ROOT,
    log_root: str = DEFAULT_LOG_ROOT,
    state_root: str | None = None,
    semantic_lane: str = DEFAULT_SEMANTIC_LANE,
    import_batch_prefix: str | None = None,
    min_free_gb: float = DEFAULT_MIN_FREE_GB,
    target_trading_days: int = DEFAULT_READINESS_TRADING_DAYS,
    today: date | None = None,
    recalculate_directory_sizes: bool = True,
) -> dict[str, object]:
    state_root_path = Path(state_root or DEFAULT_STATE_ROOT)
    state_root_path.mkdir(parents=True, exist_ok=True)
    status = build_nightly_massive_status(
        db_path=db_path,
        raw_root=raw_root,
        staged_root=staged_root,
        log_root=log_root,
        state_root=str(state_root_path),
        semantic_lane=semantic_lane,
        import_batch_prefix=import_batch_prefix,
        min_free_gb=min_free_gb,
        target_trading_days=target_trading_days,
        today=today,
        recalculate_directory_sizes=recalculate_directory_sizes,
    )
    status_path = state_root_path / STATUS_FILENAME
    status_path.write_text(json.dumps(status, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return status


def _run_massive_ingest(
    *,
    db_path: str,
    schema_path: str,
    raw_root: str,
    staged_root: str,
    log_root: str,
    remote_root: str,
    semantic_lane: str,
    market_hours_only: bool,
    import_batch_prefix: str | None,
    retention_days: int,
    backlog_trading_days: int,
    min_free_gb: float,
    prefetch_enabled: bool,
    state_root: str | None,
    command_name: str,
    report_artifact_type: str,
    report_dirname: str,
    queue_trade_dates_fn=None,
    today: date | None = None,
) -> dict[str, object]:
    _load_repo_env_file()

    queue_trade_dates_fn = queue_trade_dates_fn or list_missing_backlog_dates
    import_batch_prefix = import_batch_prefix or f"massive-flatfile-{semantic_lane}"
    raw_root_path = Path(raw_root)
    staged_root_path = Path(staged_root)
    log_root_path = Path(log_root)
    state_root_path = Path(state_root or DEFAULT_STATE_ROOT)
    report_root = log_root_path / report_dirname
    lock_path = state_root_path / LOCK_FILENAME

    for path in (raw_root_path, staged_root_path, log_root_path, state_root_path, report_root):
        path.mkdir(parents=True, exist_ok=True)

    started_at = _utc_now()
    report = {
        "artifact_type": report_artifact_type,
        "command_name": command_name,
        "status": "running",
        "started_at": started_at,
        "completed_at": None,
        "db_path": db_path,
        "raw_root": str(raw_root_path),
        "staged_root": str(staged_root_path),
        "log_root": str(log_root_path),
        "state_root": str(state_root_path),
        "lock_path": str(lock_path),
        "remote_root": remote_root,
        "semantic_lane": semantic_lane,
        "market_hours_only": market_hours_only,
        "import_batch_prefix": import_batch_prefix,
        "retention_days": retention_days,
        "backlog_trading_days": backlog_trading_days,
        "min_free_gb": min_free_gb,
        "host": socket.gethostname(),
        "pid": os.getpid(),
        "disk_before_prune": None,
        "disk_after_prune": None,
        "disk_checks": [],
        "prune_actions": [],
        "queued_trade_dates": [],
        "date_results": [],
        "failure_reason": None,
        "report_path": None,
        "lock_payload": None,
        "fd_limit_soft": None,
        "fd_limit_hard": None,
        "precheck_status": None,
        "precheck_report_path": None,
        "precheck_summary": None,
        "last_synced_at": started_at,
        "pipeline_mode": "one_ahead_prefetch_v1" if prefetch_enabled else "serial_v1",
        "prefetch_enabled": prefetch_enabled,
        "prefetch_events": [],
        "prefetch_failures": [],
        "current_trade_date": None,
        "prefetch_trade_date": None,
        "prefetch_state": None,
        "quarantine_actions": [],
        "retry_resets": [],
    }
    report_path = report_root / f"{started_at.replace(':', '').replace('-', '')}.json"
    report["report_path"] = str(report_path)

    lock_handle: LockHandle | None = None
    prefetch: PrefetchDownload | None = None
    process_started_epoch = time.time()
    try:
        init_db(db_path, schema_path)
        lock_handle = acquire_nightly_lock(lock_path=lock_path, command_name=command_name)
        report["lock_payload"] = lock_handle.payload
        _sync_report_and_status(
            report=report,
            report_path=report_path,
            db_path=db_path,
            raw_root=raw_root,
            staged_root=staged_root,
            log_root=log_root,
            state_root=str(state_root_path),
            semantic_lane=semantic_lane,
            import_batch_prefix=import_batch_prefix,
            min_free_gb=min_free_gb,
            today=today,
        )

        report["disk_before_prune"] = _disk_snapshot(raw_root_path)
        prune_actions = prune_successful_days(
            db_path=db_path,
            raw_root=str(raw_root_path),
            staged_root=str(staged_root_path),
            semantic_lane=semantic_lane,
            import_batch_prefix=import_batch_prefix,
            retention_days=retention_days,
            today=today,
        )
        report["prune_actions"] = prune_actions
        report["disk_after_prune"] = _disk_snapshot(raw_root_path)

        _record_disk_check(report, raw_root_path, min_free_gb, "post_prune_preflight")
        _sync_report_and_status(
            report=report,
            report_path=report_path,
            db_path=db_path,
            raw_root=raw_root,
            staged_root=staged_root,
            log_root=log_root,
            state_root=str(state_root_path),
            semantic_lane=semantic_lane,
            import_batch_prefix=import_batch_prefix,
            min_free_gb=min_free_gb,
            today=today,
        )

        queued_trade_dates = queue_trade_dates_fn(
            db_path=db_path,
            import_batch_prefix=import_batch_prefix,
            backlog_trading_days=backlog_trading_days,
            today=today,
        )
        queue_requests = _build_massive_download_requests_for_trade_dates(
            trade_dates=queued_trade_dates,
            db_path=db_path,
            import_batch_prefix=import_batch_prefix,
            remote_root=remote_root,
        )
        report["queued_trade_dates"] = queued_trade_dates

        precheck = run_nightly_massive_precheck(
            db_path=db_path,
            raw_root=raw_root,
            staged_root=staged_root,
            log_root=log_root,
            semantic_lane=semantic_lane,
            import_batch_prefix=import_batch_prefix,
            backlog_trading_days=backlog_trading_days,
            target_trading_days=backlog_trading_days,
            mode="bootstrap" if command_name == DEFAULT_BOOTSTRAP_COMMAND_NAME else "nightly",
            today=today,
        )
        report["fd_limit_soft"] = precheck["fd_limit_soft"]
        report["fd_limit_hard"] = precheck["fd_limit_hard"]
        report["precheck_status"] = precheck["status"]
        report["precheck_report_path"] = precheck["report_path"]
        report["precheck_summary"] = precheck

        _sync_report_and_status(
            report=report,
            report_path=report_path,
            db_path=db_path,
            raw_root=raw_root,
            staged_root=staged_root,
            log_root=log_root,
            state_root=str(state_root_path),
            semantic_lane=semantic_lane,
            import_batch_prefix=import_batch_prefix,
            min_free_gb=min_free_gb,
            today=today,
        )

        if precheck["fatal_blockers"]:
            report["status"] = "blocked_precheck"
            report["failure_reason"] = "; ".join(precheck["fatal_blockers"])
            return report

        report["quarantine_actions"] = _apply_precheck_remediations(
            precheck=precheck,
            raw_root=raw_root_path,
            staged_root=staged_root_path,
            semantic_lane=semantic_lane,
        )
        _sync_report_and_status(
            report=report,
            report_path=report_path,
            db_path=db_path,
            raw_root=raw_root,
            staged_root=staged_root,
            log_root=log_root,
            state_root=str(state_root_path),
            semantic_lane=semantic_lane,
            import_batch_prefix=import_batch_prefix,
            min_free_gb=min_free_gb,
            today=today,
        )

        if not queue_requests:
            report["status"] = "no_work"
            return report

        _cleanup_stale_raw_part_files(
            raw_root=raw_root_path,
            trade_dates=[request.trade_date for request in queue_requests],
            process_started_epoch=process_started_epoch,
        )

        if prefetch_enabled:
            prefetch = _start_prefetch_for_request(
                request=queue_requests[0],
                raw_root=raw_root_path,
                min_free_gb=min_free_gb,
                report=report,
            )
            _sync_report_and_status(
                report=report,
                report_path=report_path,
                db_path=db_path,
                raw_root=raw_root,
                staged_root=staged_root,
                log_root=log_root,
                state_root=str(state_root_path),
                semantic_lane=semantic_lane,
                import_batch_prefix=import_batch_prefix,
                min_free_gb=min_free_gb,
                today=today,
            )

        def sync_progress() -> None:
            _sync_report_and_status(
                report=report,
                report_path=report_path,
                db_path=db_path,
                raw_root=raw_root,
                staged_root=staged_root,
                log_root=log_root,
                state_root=str(state_root_path),
                semantic_lane=semantic_lane,
                import_batch_prefix=import_batch_prefix,
                min_free_gb=min_free_gb,
                today=today,
            )

        for index, request in enumerate(queue_requests):
            next_request = queue_requests[index + 1] if index + 1 < len(queue_requests) else None
            date_result, prefetch = _process_trade_date(
                request=request,
                db_path=db_path,
                schema_path=schema_path,
                raw_root=raw_root_path,
                staged_root=staged_root_path,
                semantic_lane=semantic_lane,
                market_hours_only=market_hours_only,
                min_free_gb=min_free_gb,
                report=report,
                prefetch_enabled=prefetch_enabled,
                current_prefetch=prefetch,
                next_request=next_request,
                sync_progress=sync_progress,
            )
            report["date_results"].append(date_result)
            sync_progress()

        failures = [row for row in report["date_results"] if row["status"] == "failed"]
        report["status"] = "completed_with_failures" if failures else "completed"
        if failures:
            report["failure_reason"] = f"{len(failures)} trade date(s) failed"
        return report
    except LockBusyError as exc:
        report["status"] = "lock_busy"
        report["failure_reason"] = str(exc)
        return report
    except LowDiskError as exc:
        report["status"] = "failed_low_disk"
        report["failure_reason"] = str(exc)
        return report
    except Exception as exc:
        report["status"] = "failed"
        report["failure_reason"] = str(exc)
        return report
    finally:
        if prefetch is not None:
            _wait_for_prefetch(prefetch, report=report)
        _set_prefetch_state(report, None)
        report["current_trade_date"] = None
        report["completed_at"] = _utc_now()
        _write_report(report_path, report)
        if lock_handle is not None:
            release_nightly_lock(lock_handle)
        write_nightly_massive_status(
            db_path=db_path,
            raw_root=raw_root,
            staged_root=staged_root,
            log_root=log_root,
            state_root=str(state_root_path),
            semantic_lane=semantic_lane,
            import_batch_prefix=import_batch_prefix,
            min_free_gb=min_free_gb,
            today=today,
        )


def list_missing_backlog_dates(
    *,
    db_path: str,
    import_batch_prefix: str,
    backlog_trading_days: int,
    today: date | None = None,
) -> list[str]:
    return [
        request.trade_date
        for request in build_missing_massive_download_queue(
            db_path=db_path,
            import_batch_prefix=import_batch_prefix,
            remote_root=DEFAULT_REMOTE_ROOT,
            target_trading_days=backlog_trading_days,
            today=today,
        )
    ]


def list_missing_readiness_dates(
    *,
    db_path: str,
    import_batch_prefix: str,
    backlog_trading_days: int,
    today: date | None = None,
) -> list[str]:
    return list_missing_backlog_dates(
        db_path=db_path,
        import_batch_prefix=import_batch_prefix,
        backlog_trading_days=backlog_trading_days,
        today=today,
    )


def build_missing_massive_download_queue(
    *,
    db_path: str,
    import_batch_prefix: str,
    remote_root: str,
    target_trading_days: int,
    today: date | None = None,
) -> list[MassiveDownloadRequest]:
    trade_dates = list_recent_trading_days(
        target_trading_days,
        exclusive_end_date=today or market_today(),
    )
    return _build_massive_download_requests_for_trade_dates(
        trade_dates=[trade_date.isoformat() for trade_date in trade_dates],
        db_path=db_path,
        import_batch_prefix=import_batch_prefix,
        remote_root=remote_root,
    )


def prune_successful_days(
    *,
    db_path: str,
    raw_root: str,
    staged_root: str,
    semantic_lane: str,
    import_batch_prefix: str,
    retention_days: int,
    today: date | None = None,
) -> list[dict[str, object]]:
    raw_root_path = Path(raw_root)
    lane_root = Path(staged_root) / semantic_lane
    if not lane_root.exists():
        return []

    cutoff_date = (today or market_today()) - timedelta(days=retention_days)
    actions: list[dict[str, object]] = []
    for staged_dir in sorted(lane_root.iterdir()):
        if not staged_dir.is_dir():
            continue
        try:
            trade_date = date.fromisoformat(staged_dir.name)
        except ValueError:
            continue
        if trade_date >= cutoff_date:
            continue
        if not stage_dir_is_complete(staged_dir):
            continue

        trade_date_text = trade_date.isoformat()
        import_batch_id = f"{import_batch_prefix}-{trade_date_text}"
        if not import_batch_completed(db_path, import_batch_id):
            continue

        raw_path = raw_root_path / f"{trade_date_text}.csv.gz"
        action = {
            "trade_date": trade_date_text,
            "import_batch_id": import_batch_id,
            "raw_deleted": False,
            "staged_deleted": False,
        }
        if raw_path.exists():
            raw_path.unlink()
            action["raw_deleted"] = True
        _raw_complete_marker_path(raw_path).unlink(missing_ok=True)
        shutil.rmtree(staged_dir)
        action["staged_deleted"] = True
        actions.append(action)
    return actions


def acquire_nightly_lock(*, lock_path: Path, command_name: str) -> LockHandle:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "pid": os.getpid(),
        "host": socket.gethostname(),
        "command_name": command_name,
        "started_at": _utc_now(),
    }
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            existing_payload = _read_json_file(lock_path)
            if _lock_is_stale(existing_payload):
                lock_path.unlink(missing_ok=True)
                continue
            raise LockBusyError(f"nightly lock is busy: {lock_path}")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
        return LockHandle(lock_path=lock_path, payload=payload)


def release_nightly_lock(lock_handle: LockHandle) -> None:
    lock_handle.lock_path.unlink(missing_ok=True)


class LockBusyError(RuntimeError):
    pass


class LowDiskError(RuntimeError):
    pass


def import_batch_completed(db_path: str, import_batch_id: str) -> bool:
    return _get_import_batch_status(db_path, import_batch_id) == "completed"


def _get_import_batch_status(db_path: str, import_batch_id: str) -> str | None:
    try:
        conn = sqlite3.connect(db_path)
    except sqlite3.Error:
        return None
    try:
        row = conn.execute(
            "SELECT status FROM import_runs WHERE import_batch_id = ? ORDER BY started_at DESC LIMIT 1",
            (import_batch_id,),
        ).fetchone()
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    return None if row is None else str(row[0])


def stage_dir_is_complete(stage_dir: Path) -> bool:
    return (stage_dir / "manifest.json").exists() and (stage_dir / "_COMPLETE").exists()


def stage_dir_has_any_entries(stage_dir: Path) -> bool:
    return any(stage_dir.iterdir()) if stage_dir.exists() else False


def _process_trade_date(
    *,
    request: MassiveDownloadRequest,
    db_path: str,
    schema_path: str,
    raw_root: Path,
    staged_root: Path,
    semantic_lane: str,
    market_hours_only: bool,
    min_free_gb: float,
    report: dict[str, object],
    prefetch_enabled: bool,
    current_prefetch: PrefetchDownload | None,
    next_request: MassiveDownloadRequest | None,
    sync_progress: Callable[[], None] | None,
) -> tuple[dict[str, object], PrefetchDownload | None]:
    trade_date = request.trade_date
    raw_path = raw_root / f"{trade_date}.csv.gz"
    staged_dir = staged_root / semantic_lane / trade_date
    import_batch_id = request.import_batch_id
    remote_path = request.remote_path
    result = {
        "trade_date": trade_date,
        "raw_path": str(raw_path),
        "staged_dir": str(staged_dir),
        "import_batch_id": import_batch_id,
        "remote_path": remote_path,
        "status": "running",
        "started_at": _utc_now(),
        "completed_at": None,
        "download": "not_needed",
        "download_mode": None,
        "download_wait_seconds": None,
        "download_duration_seconds": None,
        "staging": "not_started",
        "staging_duration_seconds": None,
        "import": "not_started",
        "import_duration_seconds": None,
        "total_duration_seconds": None,
        "error_type": None,
        "error_message": None,
    }
    total_started = time.perf_counter()
    report["current_trade_date"] = trade_date
    if sync_progress is not None:
        sync_progress()

    try:
        existing_status = _get_import_batch_status(db_path, import_batch_id)
        if existing_status == "failed":
            reset_action = _reset_failed_import_batch(db_path=db_path, import_batch_id=import_batch_id)
            if reset_action is not None:
                report["retry_resets"].append(reset_action)
                if sync_progress is not None:
                    sync_progress()
            existing_status = None

        if existing_status == "completed":
            result["status"] = "skipped_completed"
            result["download"] = "skipped_existing"
            result["download_mode"] = "skipped_existing"
            result["staging"] = "skipped_existing"
            result["import"] = "skipped_completed"
            return result, current_prefetch

        download_mode, download_wait_seconds, download_duration_seconds, current_prefetch = _ensure_raw_file_available(
            trade_date=trade_date,
            raw_path=raw_path,
            remote_path=remote_path,
            raw_root=raw_root,
            min_free_gb=min_free_gb,
            report=report,
            current_prefetch=current_prefetch,
        )
        result["download_mode"] = download_mode
        result["download_wait_seconds"] = download_wait_seconds
        result["download_duration_seconds"] = download_duration_seconds
        if download_mode == "skipped_existing":
            result["download"] = "skipped_existing"
        else:
            result["download"] = "completed"

        if prefetch_enabled and next_request is not None and current_prefetch is None:
            current_prefetch = _start_prefetch_for_request(
                request=next_request,
                raw_root=raw_root,
                min_free_gb=min_free_gb,
                report=report,
            )
            if sync_progress is not None:
                sync_progress()

        staged_dir.mkdir(parents=True, exist_ok=True)
        if stage_dir_is_complete(staged_dir):
            result["staging"] = "skipped_existing"
        elif stage_dir_has_any_entries(staged_dir):
            raise RuntimeError(f"staged directory exists without completion markers: {staged_dir}")
        else:
            staging_started = time.perf_counter()
            stream_ticks_to_daily_bars(
                input_path=str(raw_path),
                output_dir=str(staged_dir),
                semantic_lane=semantic_lane,
                market_hours_only=market_hours_only,
            )
            result["staging_duration_seconds"] = round(time.perf_counter() - staging_started, 3)
            result["staging"] = "completed"

        if import_batch_completed(db_path, import_batch_id):
            result["import"] = "skipped_completed"
        else:
            import_started = time.perf_counter()
            _run_import_quietly(
                input_dir=str(staged_dir),
                db_path=db_path,
                schema_path=schema_path,
                import_batch_id=import_batch_id,
                source="massive_tick_bars",
            )
            result["import_duration_seconds"] = round(time.perf_counter() - import_started, 3)
            result["import"] = "completed"

        result["status"] = "completed"
        return result, current_prefetch
    except Exception as exc:
        result["status"] = "failed"
        result["error_type"] = type(exc).__name__
        result["error_message"] = str(exc)
        return result, current_prefetch
    finally:
        result["completed_at"] = _utc_now()
        result["total_duration_seconds"] = round(time.perf_counter() - total_started, 3)


def _download_trade_date(*, remote_path: str, raw_path: Path) -> None:
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("rclone") is None:
        raise RuntimeError("rclone is required but not installed")
    temp_path = raw_path.with_name(f"{raw_path.name}.part")
    temp_path.unlink(missing_ok=True)
    completed = subprocess.run(
        ["rclone", "copyto", remote_path, str(temp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        temp_path.unlink(missing_ok=True)
        stderr = completed.stderr.strip() or completed.stdout.strip() or "rclone copyto failed"
        raise RuntimeError(stderr)
    temp_path.replace(raw_path)
    _write_raw_complete_marker(raw_path=raw_path, remote_path=remote_path)


def _ensure_raw_file_available(
    *,
    trade_date: str,
    raw_path: Path,
    remote_path: str,
    raw_root: Path,
    min_free_gb: float,
    report: dict[str, object],
    current_prefetch: PrefetchDownload | None,
) -> tuple[str, float | None, float | None, PrefetchDownload | None]:
    if current_prefetch is not None and current_prefetch.trade_date == trade_date:
        wait_started = time.perf_counter()
        _wait_for_prefetch(current_prefetch, report=report)
        wait_seconds = round(time.perf_counter() - wait_started, 3)
        if _raw_file_is_complete(raw_path):
            return "prefetched", wait_seconds, None, None
        raw_path.unlink(missing_ok=True)
        _raw_complete_marker_path(raw_path).unlink(missing_ok=True)
        _record_disk_check(report, raw_root, min_free_gb, f"pre_download_retry_{trade_date}")
        download_started = time.perf_counter()
        _download_trade_date(remote_path=remote_path, raw_path=raw_path)
        return "retry_after_prefetch_failure", wait_seconds, round(time.perf_counter() - download_started, 3), None

    if _raw_file_is_complete(raw_path):
        return "skipped_existing", None, None, current_prefetch

    raw_path.unlink(missing_ok=True)
    _raw_complete_marker_path(raw_path).unlink(missing_ok=True)
    _record_disk_check(report, raw_root, min_free_gb, f"pre_download_{trade_date}")
    download_started = time.perf_counter()
    _download_trade_date(remote_path=remote_path, raw_path=raw_path)
    return "synchronous", None, round(time.perf_counter() - download_started, 3), current_prefetch


def _start_prefetch_for_request(
    *,
    request: MassiveDownloadRequest,
    raw_root: Path,
    min_free_gb: float,
    report: dict[str, object],
) -> PrefetchDownload | None:
    trade_date = request.trade_date
    raw_path = raw_root / f"{trade_date}.csv.gz"
    if _raw_file_is_complete(raw_path):
        return None

    _record_disk_check(report, raw_root, min_free_gb, f"pre_prefetch_{trade_date}")
    remote_path = request.remote_path
    raw_path.unlink(missing_ok=True)
    _raw_complete_marker_path(raw_path).unlink(missing_ok=True)
    started_at = _utc_now()
    prefetch = PrefetchDownload(
        trade_date=trade_date,
        remote_path=remote_path,
        raw_path=raw_path,
        thread=threading.Thread(target=lambda: None),
        started_at=started_at,
    )
    prefetch.thread = threading.Thread(
        target=_run_prefetch_download,
        args=(prefetch,),
        daemon=True,
    )
    prefetch.thread.start()
    report["prefetch_events"].append(
        {
            "trade_date": trade_date,
            "event": "started",
            "started_at": started_at,
            "remote_path": remote_path,
            "raw_path": str(raw_path),
        }
    )
    _set_prefetch_state(report, prefetch)
    return prefetch


def _run_prefetch_download(prefetch: PrefetchDownload) -> None:
    try:
        _download_trade_date(remote_path=prefetch.remote_path, raw_path=prefetch.raw_path)
    except Exception as exc:
        prefetch.error_type = type(exc).__name__
        prefetch.error_message = str(exc)
    finally:
        prefetch.completed_at = _utc_now()


def _wait_for_prefetch(prefetch: PrefetchDownload, *, report: dict[str, object]) -> None:
    prefetch.thread.join()
    report["prefetch_events"].append(
        {
            "trade_date": prefetch.trade_date,
            "event": "completed" if prefetch.error_type is None else "failed",
            "started_at": prefetch.started_at,
            "completed_at": prefetch.completed_at,
            "remote_path": prefetch.remote_path,
            "raw_path": str(prefetch.raw_path),
            "error_type": prefetch.error_type,
            "error_message": prefetch.error_message,
        }
    )
    if prefetch.error_type is not None:
        report["prefetch_failures"].append(
            {
                "trade_date": prefetch.trade_date,
                "error_type": prefetch.error_type,
                "error_message": prefetch.error_message,
                "started_at": prefetch.started_at,
                "completed_at": prefetch.completed_at,
            }
        )
    _set_prefetch_state(report, None)


def _set_prefetch_state(report: dict[str, object], prefetch: PrefetchDownload | None) -> None:
    if prefetch is None:
        report["prefetch_trade_date"] = None
        report["prefetch_state"] = None
        return
    report["prefetch_trade_date"] = prefetch.trade_date
    report["prefetch_state"] = prefetch.state


def _cleanup_stale_raw_part_files(
    *,
    raw_root: Path,
    trade_dates: list[str],
    process_started_epoch: float,
) -> None:
    for trade_date in trade_dates:
        part_path = (raw_root / f"{trade_date}.csv.gz").with_name(f"{trade_date}.csv.gz.part")
        try:
            if part_path.exists() and part_path.stat().st_mtime < process_started_epoch:
                part_path.unlink()
        except FileNotFoundError:
            continue


def _run_import_quietly(
    *,
    input_dir: str,
    db_path: str,
    schema_path: str,
    import_batch_id: str,
    source: str,
) -> None:
    with contextlib.redirect_stdout(io.StringIO()):
        run_import(
            input_dir=input_dir,
            db_path=db_path,
            schema_path=schema_path,
            import_batch_id=import_batch_id,
            source=source,
        )


def _remote_path_for_date(remote_root: str, trade_date: str) -> str:
    year = trade_date[0:4]
    month = trade_date[5:7]
    return f"{remote_root}/{year}/{month}/{trade_date}.csv.gz"


def _build_massive_download_requests_for_trade_dates(
    *,
    trade_dates: list[str],
    db_path: str,
    import_batch_prefix: str,
    remote_root: str,
) -> list[MassiveDownloadRequest]:
    requests: list[MassiveDownloadRequest] = []
    for trade_date in trade_dates:
        import_batch_id = f"{import_batch_prefix}-{trade_date}"
        if import_batch_completed(db_path, import_batch_id):
            continue
        requests.append(
            MassiveDownloadRequest(
                trade_date=trade_date,
                import_batch_id=import_batch_id,
                remote_path=_remote_path_for_date(remote_root, trade_date),
            )
        )
    return requests


def _record_disk_check(
    report: dict[str, object],
    path: Path,
    min_free_gb: float,
    reason: str,
) -> None:
    snapshot = _disk_snapshot(path)
    snapshot["reason"] = reason
    report["disk_checks"].append(snapshot)
    if snapshot["free_gb"] < min_free_gb:
        raise LowDiskError(
            f"free disk below threshold after {reason}: {snapshot['free_gb']:.2f} GiB < {min_free_gb:.2f} GiB"
        )


def _disk_snapshot(path: Path) -> dict[str, object]:
    usage = shutil.disk_usage(_disk_usage_anchor(path))
    gib = 1024 ** 3
    return {
        "path": str(path),
        "total_gb": usage.total / gib,
        "used_gb": usage.used / gib,
        "free_gb": usage.free / gib,
    }


def _disk_usage_anchor(path: Path) -> Path:
    if path.exists():
        return path
    parent = path.parent
    return parent if parent.exists() else REPO_ROOT


def _directory_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for file_path in path.rglob("*"):
        if file_path.is_file():
            total += file_path.stat().st_size
    return total


def _resolve_directory_size_bytes(
    *,
    path: Path,
    previous_status: dict[str, object],
    key: str,
    recalculate: bool,
) -> int:
    if recalculate:
        return _directory_size_bytes(path)

    disk = previous_status.get("disk")
    if isinstance(disk, dict):
        value = disk.get(key)
        if isinstance(value, int):
            return value
    return _directory_size_bytes(path)


def _read_fd_limits() -> tuple[int, int]:
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    return int(soft), int(hard)


def _queue_trade_dates_for_mode(
    *,
    mode: str,
    db_path: str,
    import_batch_prefix: str,
    backlog_trading_days: int,
    target_trading_days: int,
    today: date | None,
) -> list[str]:
    if mode == "bootstrap":
        return list_missing_readiness_dates(
            db_path=db_path,
            import_batch_prefix=import_batch_prefix,
            backlog_trading_days=target_trading_days,
            today=today,
        )
    return list_missing_backlog_dates(
        db_path=db_path,
        import_batch_prefix=import_batch_prefix,
        backlog_trading_days=backlog_trading_days,
        today=today,
    )


def _build_run_precheck(
    *,
    db_path: str,
    raw_root: Path,
    staged_root: Path,
    log_root: Path,
    semantic_lane: str,
    import_batch_prefix: str,
    queued_trade_dates: list[str],
    mode: str,
    today: date | None,
) -> dict[str, object]:
    fd_limit_soft, fd_limit_hard = _read_fd_limits()
    raw_without_marker = sorted(p.name for p in raw_root.glob("*.csv.gz") if not _raw_complete_marker_path(p).exists())
    marker_without_raw = sorted(
        p.name for p in raw_root.glob(f"*{RAW_COMPLETE_MARKER_SUFFIX}") if not (raw_root / p.name.removesuffix(RAW_COMPLETE_MARKER_SUFFIX)).exists()
    )
    raw_part_files = sorted(p.name for p in raw_root.glob("*.part"))
    lane_root = staged_root / semantic_lane
    incomplete_staged_dirs = sorted(
        p.name for p in lane_root.iterdir() if p.is_dir() and not stage_dir_is_complete(p)
    ) if lane_root.exists() else []
    complete_staged_without_completed_import = sorted(
        p.name
        for p in lane_root.iterdir()
        if p.is_dir()
        and stage_dir_is_complete(p)
        and not import_batch_completed(db_path, f"{import_batch_prefix}-{p.name}")
    ) if lane_root.exists() else []

    duplicate_import_batch_ids = _list_duplicate_import_batch_ids(db_path)
    failed_import_batches_in_scope: list[dict[str, object]] = []
    running_import_batches_in_scope: list[dict[str, object]] = []
    retry_reset_candidates: list[str] = []
    for trade_date in queued_trade_dates:
        import_batch_id = f"{import_batch_prefix}-{trade_date}"
        status = _get_import_batch_status(db_path, import_batch_id)
        if status == "failed":
            failed_import_batches_in_scope.append({"trade_date": trade_date, "import_batch_id": import_batch_id, "status": status})
            retry_reset_candidates.append(trade_date)
        elif status == "running":
            running_import_batches_in_scope.append({"trade_date": trade_date, "import_batch_id": import_batch_id, "status": status})

    fatal_blockers: list[str] = []
    if fd_limit_soft < MIN_SAFE_FD_SOFT_LIMIT:
        fatal_blockers.append(
            f"fd soft limit too low: {fd_limit_soft} < {MIN_SAFE_FD_SOFT_LIMIT}"
        )
    if duplicate_import_batch_ids:
        fatal_blockers.append("duplicate import_batch_id rows detected")
    if running_import_batches_in_scope:
        fatal_blockers.append("queued trade dates already have running import batches")

    warnings: list[str] = []
    if raw_without_marker:
        warnings.append(f"{len(raw_without_marker)} unmarked raw file(s) will be quarantined")
    if marker_without_raw:
        warnings.append(f"{len(marker_without_raw)} orphan raw completion marker(s) will be removed")
    if raw_part_files:
        warnings.append(f"{len(raw_part_files)} raw .part file(s) will be removed")
    if incomplete_staged_dirs:
        warnings.append(f"{len(incomplete_staged_dirs)} incomplete staged dir(s) will be quarantined")
    if failed_import_batches_in_scope:
        warnings.append(f"{len(failed_import_batches_in_scope)} failed deterministic batch(es) will be reset before retry")

    return {
        "artifact_type": "nightly_massive_precheck",
        "generated_at": _utc_now(),
        "mode": mode,
        "db_path": db_path,
        "raw_root": str(raw_root),
        "staged_root": str(staged_root),
        "log_root": str(log_root),
        "semantic_lane": semantic_lane,
        "import_batch_prefix": import_batch_prefix,
        "queued_trade_dates": queued_trade_dates,
        "fd_limit_soft": fd_limit_soft,
        "fd_limit_hard": fd_limit_hard,
        "raw_without_marker": raw_without_marker,
        "marker_without_raw": marker_without_raw,
        "raw_part_files": raw_part_files,
        "incomplete_staged_dirs": incomplete_staged_dirs,
        "complete_staged_without_completed_import": complete_staged_without_completed_import,
        "failed_import_batches_in_scope": failed_import_batches_in_scope,
        "running_import_batches_in_scope": running_import_batches_in_scope,
        "duplicate_import_batch_ids": duplicate_import_batch_ids,
        "retry_reset_candidates": retry_reset_candidates,
        "quarantine_candidates": {
            "raw_without_marker": raw_without_marker,
            "incomplete_staged_dirs": incomplete_staged_dirs,
        },
        "fatal_blockers": fatal_blockers,
        "warnings": warnings,
        "status": "blocked" if fatal_blockers else "ok",
    }


def _list_duplicate_import_batch_ids(db_path: str) -> list[dict[str, object]]:
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    except sqlite3.Error:
        return []
    try:
        rows = conn.execute(
            """
            SELECT import_batch_id, COUNT(*) AS count
            FROM import_runs
            GROUP BY import_batch_id
            HAVING COUNT(*) > 1
            ORDER BY count DESC, import_batch_id ASC
            """
        ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()
    return [dict(row) for row in rows]


def _apply_precheck_remediations(
    *,
    precheck: dict[str, object],
    raw_root: Path,
    staged_root: Path,
    semantic_lane: str,
) -> list[dict[str, object]]:
    actions: list[dict[str, object]] = []
    raw_quarantine_root = raw_root / RAW_QUARANTINE_DIRNAME
    staged_quarantine_root = staged_root / STAGED_QUARANTINE_DIRNAME

    for raw_name in precheck.get("raw_without_marker", []):
        source = raw_root / str(raw_name)
        if source.exists():
            target = _quarantine_move(source, raw_quarantine_root)
            actions.append({"type": "quarantine_raw", "source": str(source), "target": str(target)})

    for marker_name in precheck.get("marker_without_raw", []):
        source = raw_root / str(marker_name)
        if source.exists():
            source.unlink()
            actions.append({"type": "remove_orphan_marker", "path": str(source)})

    for part_name in precheck.get("raw_part_files", []):
        source = raw_root / str(part_name)
        if source.exists():
            source.unlink()
            actions.append({"type": "remove_part_file", "path": str(source)})

    lane_root = staged_root / semantic_lane
    for dir_name in precheck.get("incomplete_staged_dirs", []):
        source = lane_root / str(dir_name)
        if source.exists():
            target = _quarantine_move(source, staged_quarantine_root)
            actions.append({"type": "quarantine_staged_dir", "source": str(source), "target": str(target)})

    return actions


def _quarantine_move(source: Path, quarantine_root: Path) -> Path:
    quarantine_root.mkdir(parents=True, exist_ok=True)
    target = quarantine_root / source.name
    if target.exists():
        target = quarantine_root / f"{source.name}.{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"
    source.replace(target)
    return target


def _reset_failed_import_batch(*, db_path: str, import_batch_id: str) -> dict[str, object] | None:
    if _get_import_batch_status(db_path, import_batch_id) != "failed":
        return None

    deleted = {
        "import_batch_id": import_batch_id,
        "price_bars_deleted": 0,
        "rejected_rows_deleted": 0,
        "import_runs_deleted": 0,
        "artifact_paths_removed": [],
    }
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("BEGIN")
        for table_name in ("price_bars", "rejected_rows", "import_runs"):
            cursor = conn.execute(f"DELETE FROM {table_name} WHERE import_batch_id = ?", (import_batch_id,))
            deleted[f"{table_name}_deleted"] = int(cursor.rowcount)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    artifact_root = get_market_data_artifact_root(db_path)
    for artifact_path in (
        artifact_root / "import_runs" / import_batch_id,
        artifact_root / "rejected_raw_row_logs" / import_batch_id,
    ):
        if artifact_path.exists():
            shutil.rmtree(artifact_path)
            deleted["artifact_paths_removed"].append(str(artifact_path))
    return deleted


def _build_readiness_snapshot(
    *,
    db_path: str,
    import_batch_prefix: str,
    target_trading_days: int,
    today: date | None,
) -> dict[str, object]:
    trade_dates = list_recent_trading_days(
        target_trading_days,
        exclusive_end_date=today or market_today(),
    )
    queue_requests = _build_massive_download_requests_for_trade_dates(
        trade_dates=[trade_date.isoformat() for trade_date in trade_dates],
        db_path=db_path,
        import_batch_prefix=import_batch_prefix,
        remote_root=DEFAULT_REMOTE_ROOT,
    )
    missing_trade_dates = [request.trade_date for request in queue_requests]
    missing_trade_dates_set = set(missing_trade_dates)
    completed_trade_dates = [
        trade_date.isoformat()
        for trade_date in trade_dates
        if trade_date.isoformat() not in missing_trade_dates_set
    ]

    return {
        "ready": len(missing_trade_dates) == 0 and len(trade_dates) == target_trading_days,
        "target_trading_days": target_trading_days,
        "completed_recent_trading_days": len(completed_trade_dates),
        "missing_trade_dates": missing_trade_dates,
        "window_start": None if not trade_dates else trade_dates[0].isoformat(),
        "window_end": None if not trade_dates else trade_dates[-1].isoformat(),
    }


def _load_recent_run_summaries(log_root: Path, limit: int = 10) -> list[dict[str, object]]:
    report_paths: list[Path] = []
    for dirname in (NIGHTLY_REPORT_DIRNAME, BOOTSTRAP_REPORT_DIRNAME):
        report_root = log_root / dirname
        if not report_root.exists():
            continue
        report_paths.extend(path for path in report_root.glob("*.json") if path.is_file())

    reports: list[dict[str, object]] = []
    for report_path in report_paths:
        report = _read_json_file(report_path)
        if not report:
            continue
        date_results = report.get("date_results")
        if not isinstance(date_results, list):
            date_results = []
        reports.append(
            {
                "command_name": report.get("command_name"),
                "started_at": report.get("started_at"),
                "completed_at": report.get("completed_at"),
                "status": report.get("status"),
                "failure_reason": report.get("failure_reason"),
                "queued_trade_dates": report.get("queued_trade_dates", []),
                "success_count": sum(1 for row in date_results if isinstance(row, dict) and row.get("status") == "completed"),
                "failure_count": sum(1 for row in date_results if isinstance(row, dict) and row.get("status") == "failed"),
                "pipeline_mode": report.get("pipeline_mode"),
                "current_trade_date": report.get("current_trade_date"),
                "prefetch_trade_date": report.get("prefetch_trade_date"),
                "prefetch_state": report.get("prefetch_state"),
                "precheck_status": report.get("precheck_status"),
                "precheck_report_path": report.get("precheck_report_path"),
                "report_path": str(report_path),
            }
        )

    reports.sort(
        key=lambda row: (
            row.get("started_at") or "",
            row.get("completed_at") or "",
            row.get("report_path") or "",
        ),
        reverse=True,
    )
    return reports[:limit]


def _sync_report_and_status(
    *,
    report: dict[str, object],
    report_path: Path,
    db_path: str,
    raw_root: str,
    staged_root: str,
    log_root: str,
    state_root: str,
    semantic_lane: str,
    import_batch_prefix: str,
    min_free_gb: float,
    today: date | None,
) -> None:
    _write_report(report_path, report)
    write_nightly_massive_status(
        db_path=db_path,
        raw_root=raw_root,
        staged_root=staged_root,
        log_root=log_root,
        state_root=state_root,
        semantic_lane=semantic_lane,
        import_batch_prefix=import_batch_prefix,
        min_free_gb=min_free_gb,
        today=today,
        recalculate_directory_sizes=False,
    )


def _read_json_file(path: Path) -> dict[str, object]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def _lock_is_stale(payload: dict[str, object]) -> bool:
    pid = payload.get("pid")
    command_name = payload.get("command_name")
    if not isinstance(pid, int) or not isinstance(command_name, str):
        return True
    running_command = _read_pid_command(pid)
    return running_command is None or command_name not in running_command


def _read_pid_command(pid: int) -> str | None:
    try:
        completed = subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    command = completed.stdout.strip()
    return command or None


def _write_report(report_path: Path, report: dict[str, object]) -> None:
    report["last_synced_at"] = _utc_now()
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _raw_complete_marker_path(raw_path: Path) -> Path:
    return raw_path.with_name(f"{raw_path.name}{RAW_COMPLETE_MARKER_SUFFIX}")


def _raw_file_is_complete(raw_path: Path) -> bool:
    if not raw_path.exists():
        return False
    marker = _read_json_file(_raw_complete_marker_path(raw_path))
    size_bytes = marker.get("size_bytes")
    return isinstance(size_bytes, int) and size_bytes == raw_path.stat().st_size


def _write_raw_complete_marker(*, raw_path: Path, remote_path: str) -> None:
    marker_path = _raw_complete_marker_path(raw_path)
    payload = {
        "artifact_type": "raw_massive_download",
        "completed_at": _utc_now(),
        "remote_path": remote_path,
        "raw_path": str(raw_path),
        "size_bytes": raw_path.stat().st_size,
    }
    marker_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _load_repo_env_file() -> None:
    env_path = REPO_ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key, value)


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "DEFAULT_BACKLOG_TRADING_DAYS",
    "DEFAULT_BOOTSTRAP_COMMAND_NAME",
    "DEFAULT_LOG_ROOT",
    "DEFAULT_MARKET_HOURS_ONLY",
    "DEFAULT_MIN_FREE_GB",
    "DEFAULT_RAW_ROOT",
    "DEFAULT_READINESS_TRADING_DAYS",
    "DEFAULT_REMOTE_ROOT",
    "DEFAULT_RETENTION_DAYS",
    "DEFAULT_SEMANTIC_LANE",
    "DEFAULT_STAGED_ROOT",
    "DEFAULT_STATE_ROOT",
    "acquire_nightly_lock",
    "build_missing_massive_download_queue",
    "build_nightly_massive_status",
    "import_batch_completed",
    "list_missing_backlog_dates",
    "list_missing_readiness_dates",
    "prune_successful_days",
    "release_nightly_lock",
    "run_bootstrap_massive_backfill",
    "run_nightly_massive",
    "run_nightly_massive_precheck",
    "stage_dir_has_any_entries",
    "stage_dir_is_complete",
    "write_nightly_massive_status",
]
