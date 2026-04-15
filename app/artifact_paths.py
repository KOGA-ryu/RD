from __future__ import annotations

from pathlib import Path


def get_artifact_base_dir(db_path: str) -> Path:
    return Path(db_path).resolve().parent


def get_artifact_root(db_path: str, root_name: str) -> Path:
    return get_artifact_base_dir(db_path) / root_name


def get_artifact_glob(db_path: str, relative_pattern: str) -> str:
    return str(get_artifact_base_dir(db_path) / relative_pattern)


__all__ = [
    "get_artifact_base_dir",
    "get_artifact_glob",
    "get_artifact_root",
]
