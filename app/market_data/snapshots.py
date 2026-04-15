from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from app.market_data.artifacts import get_market_data_artifact_root


SNAPSHOT_VERSION = 1
SNAPSHOT_MANIFEST_FILENAME = "manifest.json"
SNAPSHOT_COMPLETE_FILENAME = "_COMPLETE"
SNAPSHOT_DB_FILENAME = "stock_data.sqlite3"
SNAPSHOT_ARTIFACT_DIRNAME = "market_data_artifacts"
WORKSPACE_MANIFEST_FILENAME = "workspace_manifest.json"
LATEST_POINTER_FILENAME = "latest.json"
DEFAULT_MARKET_SNAPSHOT_ROOT = os.environ.get("MARKET_SNAPSHOT_ROOT", "data/market_snapshots")
DEFAULT_MARKET_SNAPSHOT_CACHE_ROOT = os.environ.get("MARKET_SNAPSHOT_CACHE_ROOT", "data/market_snapshot_cache")
DEFAULT_ML_WORKSPACE_ROOT = os.environ.get("ML_WORKSPACE_ROOT", "data/ml_workspaces")


def export_market_snapshot(
    *,
    db_path: str,
    snapshot_root: str = DEFAULT_MARKET_SNAPSHOT_ROOT,
    log_root: str | None = None,
    source_report_path: str | None = None,
    skip_if_no_change: bool = False,
) -> dict[str, object]:
    db_path_obj = Path(db_path).resolve()
    if not db_path_obj.exists():
        raise FileNotFoundError(f"market snapshot export requires db_path to exist: {db_path_obj}")

    artifact_root = get_market_data_artifact_root(str(db_path_obj))
    if not artifact_root.exists():
        raise FileNotFoundError(f"market snapshot export requires market_data_artifacts to exist: {artifact_root}")

    snapshot_root_path = Path(snapshot_root).resolve()
    snapshot_root_path.mkdir(parents=True, exist_ok=True)
    latest_pointer_path = snapshot_root_path / LATEST_POINTER_FILENAME

    snapshot_state = _query_market_snapshot_state(str(db_path_obj))
    if source_report_path is None and log_root is not None:
        source_report_path = _latest_market_run_report_path(Path(log_root).resolve())

    current_pointer = _read_json_file(latest_pointer_path)
    previous_state = current_pointer.get("snapshot_state") if isinstance(current_pointer, dict) else None
    if skip_if_no_change and previous_state == snapshot_state:
        return {
            "artifact_type": "market_snapshot_export",
            "status": "no_change",
            "market_snapshot_id": current_pointer.get("market_snapshot_id"),
            "snapshot_dir": current_pointer.get("snapshot_dir"),
            "snapshot_root": str(snapshot_root_path),
            "snapshot_state": snapshot_state,
            "source_report_path": source_report_path,
        }

    exported_at = _utc_now()
    market_snapshot_id = f"msnap_{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"
    snapshot_dir = snapshot_root_path / market_snapshot_id
    if snapshot_dir.exists():
        raise FileExistsError(f"snapshot directory already exists: {snapshot_dir}")

    temp_dir = Path(tempfile.mkdtemp(prefix=f"{market_snapshot_id}.", dir=str(snapshot_root_path)))
    try:
        snapshot_db_path = temp_dir / SNAPSHOT_DB_FILENAME
        snapshot_artifact_dir = temp_dir / SNAPSHOT_ARTIFACT_DIRNAME
        _copy_sqlite_database(source_db_path=db_path_obj, snapshot_db_path=snapshot_db_path)
        shutil.copytree(artifact_root, snapshot_artifact_dir)

        manifest = {
            "artifact_type": "market_snapshot",
            "snapshot_version": SNAPSHOT_VERSION,
            "market_snapshot_id": market_snapshot_id,
            "exported_at": exported_at,
            "source_db_path": str(db_path_obj),
            "source_market_data_artifact_root": str(artifact_root),
            "source_report_path": source_report_path,
            "snapshot_state": snapshot_state,
            "db_filename": SNAPSHOT_DB_FILENAME,
            "db_sha256": _sha256_file(snapshot_db_path),
            "market_data_artifacts_dirname": SNAPSHOT_ARTIFACT_DIRNAME,
            "market_data_artifacts_inventory_hash": _directory_inventory_hash(snapshot_artifact_dir),
        }
        (temp_dir / SNAPSHOT_MANIFEST_FILENAME).write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        (temp_dir / SNAPSHOT_COMPLETE_FILENAME).write_text(f"{exported_at}\n", encoding="utf-8")
        temp_dir.replace(snapshot_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    latest_pointer = {
        "artifact_type": "market_snapshot_latest_pointer",
        "updated_at": exported_at,
        "market_snapshot_id": market_snapshot_id,
        "snapshot_dir": str(snapshot_dir),
        "snapshot_state": snapshot_state,
        "manifest_path": str(snapshot_dir / SNAPSHOT_MANIFEST_FILENAME),
    }
    _atomic_write_json(latest_pointer_path, latest_pointer)
    return {
        "artifact_type": "market_snapshot_export",
        "status": "exported",
        "market_snapshot_id": market_snapshot_id,
        "snapshot_dir": str(snapshot_dir),
        "snapshot_root": str(snapshot_root_path),
        "snapshot_state": snapshot_state,
        "source_report_path": source_report_path,
        "latest_pointer_path": str(latest_pointer_path),
    }


def sync_market_snapshot(
    *,
    source_snapshot_root: str,
    cache_root: str = DEFAULT_MARKET_SNAPSHOT_CACHE_ROOT,
    snapshot_id: str | None = None,
) -> dict[str, object]:
    cache_root_path = Path(cache_root).resolve()
    snapshots_root = cache_root_path / "snapshots"
    snapshots_root.mkdir(parents=True, exist_ok=True)
    latest_pointer_path = cache_root_path / LATEST_POINTER_FILENAME

    target_snapshot_id, remote_latest_pointer = _resolve_remote_snapshot_id(
        source_snapshot_root=source_snapshot_root,
        snapshot_id=snapshot_id,
    )
    local_latest_pointer = _read_json_file(latest_pointer_path)
    existing_snapshot_dir = snapshots_root / target_snapshot_id
    if (
        local_latest_pointer.get("market_snapshot_id") == target_snapshot_id
        and existing_snapshot_dir.exists()
        and verify_market_snapshot(snapshot_dir=str(existing_snapshot_dir))["status"] == "ok"
    ):
        return {
            "artifact_type": "market_snapshot_sync",
            "status": "no_change",
            "market_snapshot_id": target_snapshot_id,
            "snapshot_dir": str(existing_snapshot_dir),
            "cache_root": str(cache_root_path),
            "source_snapshot_root": source_snapshot_root,
        }

    temp_dir = Path(tempfile.mkdtemp(prefix=f"{target_snapshot_id}.", dir=str(snapshots_root)))
    try:
        _copy_snapshot_tree(
            source_snapshot_root=source_snapshot_root,
            snapshot_id=target_snapshot_id,
            destination_dir=temp_dir,
        )
        verification = verify_market_snapshot(snapshot_dir=str(temp_dir))
        if verification["status"] != "ok":
            raise RuntimeError(f"market snapshot sync verification failed: {verification['issues']}")
        if existing_snapshot_dir.exists():
            shutil.rmtree(existing_snapshot_dir)
        temp_dir.replace(existing_snapshot_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    latest_pointer = {
        "artifact_type": "market_snapshot_cache_latest_pointer",
        "updated_at": _utc_now(),
        "market_snapshot_id": target_snapshot_id,
        "snapshot_dir": str(existing_snapshot_dir),
        "source_snapshot_root": source_snapshot_root,
        "remote_latest_pointer": remote_latest_pointer,
    }
    _atomic_write_json(latest_pointer_path, latest_pointer)
    return {
        "artifact_type": "market_snapshot_sync",
        "status": "synced",
        "market_snapshot_id": target_snapshot_id,
        "snapshot_dir": str(existing_snapshot_dir),
        "cache_root": str(cache_root_path),
        "source_snapshot_root": source_snapshot_root,
        "latest_pointer_path": str(latest_pointer_path),
    }


def refresh_ml_workspace(
    *,
    cache_root: str = DEFAULT_MARKET_SNAPSHOT_CACHE_ROOT,
    workspace_root: str = DEFAULT_ML_WORKSPACE_ROOT,
    snapshot_id: str | None = None,
) -> dict[str, object]:
    cache_root_path = Path(cache_root).resolve()
    workspace_root_path = Path(workspace_root).resolve()
    snapshots_root = cache_root_path / "snapshots"
    workspaces_root = workspace_root_path / "workspaces"
    workspaces_root.mkdir(parents=True, exist_ok=True)

    target_snapshot_id = snapshot_id or _read_cached_snapshot_id(cache_root_path)
    snapshot_dir = snapshots_root / target_snapshot_id
    verification = verify_market_snapshot(snapshot_dir=str(snapshot_dir))
    if verification["status"] != "ok":
        raise RuntimeError(f"ml workspace refresh requires a verified snapshot: {verification['issues']}")

    workspace_dir = workspaces_root / target_snapshot_id
    workspace_manifest_path = workspace_dir / WORKSPACE_MANIFEST_FILENAME
    if workspace_manifest_path.exists():
        existing_manifest = _read_json_file(workspace_manifest_path)
        if existing_manifest.get("market_snapshot_id") == target_snapshot_id:
            latest_pointer = {
                "artifact_type": "ml_workspace_latest_pointer",
                "updated_at": _utc_now(),
                "market_snapshot_id": target_snapshot_id,
                "workspace_dir": str(workspace_dir),
            }
            _atomic_write_json(workspace_root_path / LATEST_POINTER_FILENAME, latest_pointer)
            return {
                "artifact_type": "ml_workspace_refresh",
                "status": "existing",
                "market_snapshot_id": target_snapshot_id,
                "workspace_dir": str(workspace_dir),
                "workspace_manifest_path": str(workspace_manifest_path),
            }

    temp_dir = Path(tempfile.mkdtemp(prefix=f"{target_snapshot_id}.", dir=str(workspaces_root)))
    try:
        shutil.copy2(snapshot_dir / SNAPSHOT_DB_FILENAME, temp_dir / SNAPSHOT_DB_FILENAME)
        shutil.copytree(snapshot_dir / SNAPSHOT_ARTIFACT_DIRNAME, temp_dir / SNAPSHOT_ARTIFACT_DIRNAME)
        workspace_manifest = {
            "artifact_type": "ml_workspace",
            "market_snapshot_id": target_snapshot_id,
            "refreshed_at": _utc_now(),
            "snapshot_dir": str(snapshot_dir),
            "db_path": str(temp_dir / SNAPSHOT_DB_FILENAME),
            "market_data_artifact_root": str(temp_dir / SNAPSHOT_ARTIFACT_DIRNAME),
        }
        workspace_manifest_path = temp_dir / WORKSPACE_MANIFEST_FILENAME
        workspace_manifest_path.write_text(
            json.dumps(workspace_manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        if workspace_dir.exists():
            shutil.rmtree(workspace_dir)
        temp_dir.replace(workspace_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    latest_pointer = {
        "artifact_type": "ml_workspace_latest_pointer",
        "updated_at": _utc_now(),
        "market_snapshot_id": target_snapshot_id,
        "workspace_dir": str(workspace_dir),
    }
    _atomic_write_json(workspace_root_path / LATEST_POINTER_FILENAME, latest_pointer)
    return {
        "artifact_type": "ml_workspace_refresh",
        "status": "refreshed",
        "market_snapshot_id": target_snapshot_id,
        "workspace_dir": str(workspace_dir),
        "workspace_manifest_path": str(workspace_dir / WORKSPACE_MANIFEST_FILENAME),
    }


def verify_market_snapshot(*, snapshot_dir: str) -> dict[str, object]:
    snapshot_dir_path = Path(snapshot_dir).resolve()
    issues: list[str] = []
    manifest_path = snapshot_dir_path / SNAPSHOT_MANIFEST_FILENAME
    manifest = _read_json_file(manifest_path)

    if not snapshot_dir_path.exists():
        issues.append(f"snapshot directory does not exist: {snapshot_dir_path}")
    if not manifest:
        issues.append(f"snapshot manifest is missing or unreadable: {manifest_path}")
        return {
            "artifact_type": "market_snapshot_verification",
            "status": "failed",
            "snapshot_dir": str(snapshot_dir_path),
            "issues": issues,
        }
    if not (snapshot_dir_path / SNAPSHOT_COMPLETE_FILENAME).exists():
        issues.append(f"snapshot completion marker is missing: {snapshot_dir_path / SNAPSHOT_COMPLETE_FILENAME}")

    db_path = snapshot_dir_path / str(manifest.get("db_filename", SNAPSHOT_DB_FILENAME))
    artifact_dir = snapshot_dir_path / str(manifest.get("market_data_artifacts_dirname", SNAPSHOT_ARTIFACT_DIRNAME))
    if not db_path.exists():
        issues.append(f"snapshot db is missing: {db_path}")
    elif manifest.get("db_sha256") != _sha256_file(db_path):
        issues.append("snapshot db hash does not match manifest")
    if not artifact_dir.exists():
        issues.append(f"snapshot artifact dir is missing: {artifact_dir}")
    elif manifest.get("market_data_artifacts_inventory_hash") != _directory_inventory_hash(artifact_dir):
        issues.append("snapshot market_data_artifacts inventory hash does not match manifest")

    return {
        "artifact_type": "market_snapshot_verification",
        "status": "ok" if not issues else "failed",
        "snapshot_dir": str(snapshot_dir_path),
        "market_snapshot_id": manifest.get("market_snapshot_id"),
        "issues": issues,
    }


def get_market_snapshot_state(db_path: str) -> dict[str, object]:
    return _query_market_snapshot_state(db_path)


def _query_market_snapshot_state(db_path: str) -> dict[str, object]:
    with sqlite3.connect(db_path) as conn:
        latest_completed = conn.execute(
            """
            SELECT import_batch_id, completed_at
            FROM import_runs
            WHERE status = 'completed'
            ORDER BY completed_at DESC, import_batch_id DESC
            LIMIT 1
            """
        ).fetchone()
        price_bar_count = int(conn.execute("SELECT COUNT(*) FROM price_bars").fetchone()[0])
        completed_import_count = int(
            conn.execute("SELECT COUNT(*) FROM import_runs WHERE status = 'completed'").fetchone()[0]
        )
    return {
        "latest_completed_import_batch_id": None if latest_completed is None else str(latest_completed[0]),
        "latest_completed_at": None if latest_completed is None else latest_completed[1],
        "price_bars_row_count": price_bar_count,
        "completed_import_runs": completed_import_count,
    }


def _latest_market_run_report_path(log_root: Path) -> str | None:
    candidate_paths = sorted((log_root / "nightly_massive_reports").glob("*.json"))
    candidate_paths.extend(sorted((log_root / "bootstrap_massive_reports").glob("*.json")))
    if not candidate_paths:
        return None
    latest_path = max(candidate_paths, key=lambda path: path.stat().st_mtime)
    return str(latest_path)


def _copy_sqlite_database(*, source_db_path: Path, snapshot_db_path: Path) -> None:
    snapshot_db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(source_db_path) as source_conn, sqlite3.connect(snapshot_db_path) as dest_conn:
        source_conn.backup(dest_conn)


def _sha256_file(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _directory_inventory_hash(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    for file_path in sorted(p for p in path.rglob("*") if p.is_file()):
        relative_path = file_path.relative_to(path).as_posix().encode("utf-8")
        digest.update(relative_path)
        digest.update(b"\0")
        digest.update(str(file_path.stat().st_size).encode("utf-8"))
        digest.update(b"\0")
        digest.update(_sha256_file(file_path).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def _atomic_write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=str(path.parent), encoding="utf-8", delete=False) as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
        temp_path = Path(handle.name)
    temp_path.replace(path)


def _read_json_file(path: Path) -> dict[str, object]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def _resolve_remote_snapshot_id(*, source_snapshot_root: str, snapshot_id: str | None) -> tuple[str, dict[str, object] | None]:
    if snapshot_id is not None:
        return snapshot_id, None
    if _is_remote_spec(source_snapshot_root):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir) / LATEST_POINTER_FILENAME
            _rsync_copy(
                source=_remote_join(source_snapshot_root, LATEST_POINTER_FILENAME),
                destination=temp_path,
            )
            latest_pointer = _read_json_file(temp_path)
    else:
        latest_pointer = _read_json_file(Path(source_snapshot_root) / LATEST_POINTER_FILENAME)
    target_snapshot_id = latest_pointer.get("market_snapshot_id")
    if not isinstance(target_snapshot_id, str) or not target_snapshot_id:
        raise RuntimeError(f"could not resolve latest market snapshot from {source_snapshot_root}")
    return target_snapshot_id, latest_pointer


def _copy_snapshot_tree(*, source_snapshot_root: str, snapshot_id: str, destination_dir: Path) -> None:
    source_snapshot = _remote_join(source_snapshot_root, snapshot_id) if _is_remote_spec(source_snapshot_root) else str(Path(source_snapshot_root) / snapshot_id)
    if _is_remote_spec(source_snapshot_root):
        _rsync_copy(source=f"{source_snapshot}/", destination=destination_dir)
        return

    source_snapshot_path = Path(source_snapshot)
    if not source_snapshot_path.exists():
        raise FileNotFoundError(f"snapshot source does not exist: {source_snapshot_path}")
    shutil.rmtree(destination_dir, ignore_errors=True)
    shutil.copytree(source_snapshot_path, destination_dir)


def _rsync_copy(*, source: str, destination: Path) -> None:
    rsync_bin = shutil.which("rsync")
    if rsync_bin is None:
        raise RuntimeError("rsync is required for remote market snapshot sync")
    destination.parent.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        [rsync_bin, "-a", source, str(destination)],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        stderr = completed.stderr.strip() or completed.stdout.strip() or "rsync failed"
        raise RuntimeError(stderr)


def _remote_join(base: str, *parts: str) -> str:
    return "/".join([base.rstrip("/"), *parts])


def _is_remote_spec(value: str) -> bool:
    return ":" in value and not value.startswith("/")


def _read_cached_snapshot_id(cache_root: Path) -> str:
    latest_pointer = _read_json_file(cache_root / LATEST_POINTER_FILENAME)
    snapshot_id = latest_pointer.get("market_snapshot_id")
    if not isinstance(snapshot_id, str) or not snapshot_id:
        raise RuntimeError(f"could not resolve latest cached market snapshot from {cache_root}")
    return snapshot_id


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "DEFAULT_MARKET_SNAPSHOT_CACHE_ROOT",
    "DEFAULT_MARKET_SNAPSHOT_ROOT",
    "DEFAULT_ML_WORKSPACE_ROOT",
    "export_market_snapshot",
    "get_market_snapshot_state",
    "refresh_ml_workspace",
    "sync_market_snapshot",
    "verify_market_snapshot",
]
