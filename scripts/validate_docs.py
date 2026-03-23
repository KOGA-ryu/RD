#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import re
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]
DOC_EXTENSIONS = {".md"}
REQUIRED_METADATA_KEYS = [
    "status",
    "canonical_for",
    "supersedes",
    "superseded_by",
    "last_updated",
    "owner",
]
VALID_STATUS = {"active", "draft", "superseded", "archived"}
VALID_OWNER = {"codex", "user", "shared"}
ACTIVE_FOLDER_NAMES = {"active"}
LIFECYCLE_STATUS_BY_FOLDER = {
    "active": {"active"},
    "completed": {"active", "archived"},
    "resolved": {"active", "archived"},
    "superseded": {"superseded"},
    "accepted": {"active", "archived"},
    "archived": {"archived"},
}
SKIP_DIR_NAMES = {".git", ".venv", ".pytest_cache", "__pycache__"}
RESERVED_STUB_CANONICALS = {
    "endgame_stub",
    "artifact_lineage_stub",
    "dataset_builder_stub",
}
RESERVED_STUB_MAX_BODY_LINES = 18


def main() -> int:
    errors: list[str] = []
    markdown_files = collect_markdown_files()
    errors.extend(validate_unique_canonical_subjects(markdown_files))

    for path in markdown_files:
        errors.extend(validate_metadata(path))
        errors.extend(validate_links(path))
        errors.extend(validate_active_folder_status(path))
        errors.extend(validate_lifecycle_folder_status(path))
        errors.extend(validate_reserved_stub_shallowness(path))

    if errors:
        for error in errors:
            print(error)
        print(f"\nvalidation failed: {len(errors)} issue(s)")
        return 1

    print(f"validation passed: {len(markdown_files)} markdown file(s) checked")
    return 0


def collect_markdown_files() -> list[Path]:
    files: list[Path] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in DOC_EXTENSIONS:
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        files.append(path)
    files.sort()
    return files


def validate_metadata(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    relative = rel(path)
    metadata: dict[str, str] = {}

    for line in lines[:6]:
        if not line.startswith("- "):
            break
        if ":" not in line:
            continue
        key, value = line[2:].split(":", 1)
        metadata[key.strip()] = value.strip()

    errors: list[str] = []
    missing = [key for key in REQUIRED_METADATA_KEYS if key not in metadata]
    if missing:
        errors.append(f"{relative}: missing metadata keys: {', '.join(missing)}")
        return errors

    if metadata["status"] not in VALID_STATUS:
        errors.append(f"{relative}: invalid status `{metadata['status']}`")
    if metadata["owner"] not in VALID_OWNER:
        errors.append(f"{relative}: invalid owner `{metadata['owner']}`")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", metadata["last_updated"]):
        errors.append(f"{relative}: invalid last_updated `{metadata['last_updated']}`")

    return errors


def validate_links(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    relative = rel(path)
    errors: list[str] = []

    if "/Users/" in text:
        errors.append(f"{relative}: contains machine-local absolute path")

    markdown_links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", text)
    for link in markdown_links:
        if is_external_link(link) or link.startswith("#"):
            continue
        if link.startswith("/"):
            errors.append(f"{relative}: contains absolute repo-hostile link `{link}`")
            continue
        target = resolve_link(path, link)
        if target is None:
            continue
        if not target.exists():
            errors.append(f"{relative}: broken repo-relative link `{link}`")
            continue
        if canonical_doc_links_to_superseded(path, link):
            errors.append(f"{relative}: canonical doc links to superseded doc `{link}`")

    return errors


def validate_active_folder_status(path: Path) -> list[str]:
    if not any(part in ACTIVE_FOLDER_NAMES for part in path.parts):
        return []

    status = read_metadata_value(path, "status")
    if status != "active":
        return [f"{rel(path)}: file in active folder must have `status: active`, found `{status}`"]
    return []


def validate_lifecycle_folder_status(path: Path) -> list[str]:
    status = read_metadata_value(path, "status")
    for part in path.parts:
        if part not in LIFECYCLE_STATUS_BY_FOLDER:
            continue
        allowed = LIFECYCLE_STATUS_BY_FOLDER[part]
        if status not in allowed:
            return [f"{rel(path)}: file in `{part}/` has invalid status `{status}`"]
    return []


def validate_reserved_stub_shallowness(path: Path) -> list[str]:
    canonical_for = read_metadata_value(path, "canonical_for")
    if canonical_for not in RESERVED_STUB_CANONICALS:
        return []

    lines = path.read_text(encoding="utf-8").splitlines()
    body_lines = lines[7:] if len(lines) > 7 else []
    meaningful = [line for line in body_lines if line.strip()]
    if len(meaningful) > RESERVED_STUB_MAX_BODY_LINES:
        return [f"{rel(path)}: reserved stub appears over-authored ({len(meaningful)} body lines)"]
    return []


def validate_unique_canonical_subjects(markdown_files: list[Path]) -> list[str]:
    owners: dict[str, list[str]] = {}
    for path in markdown_files:
        canonical_for = read_metadata_value(path, "canonical_for")
        status = read_metadata_value(path, "status")
        if not canonical_for or canonical_for == "none" or status != "active":
            continue
        owners.setdefault(canonical_for, []).append(rel(path))

    errors: list[str] = []
    for canonical_for, paths in sorted(owners.items()):
        if len(paths) > 1:
            errors.append(
                f"duplicate canonical_for `{canonical_for}` across: {', '.join(paths)}"
            )
    return errors


def canonical_doc_links_to_superseded(path: Path, link: str) -> bool:
    status = read_metadata_value(path, "status")
    canonical_for = read_metadata_value(path, "canonical_for")
    if status != "active" or canonical_for == "none":
        return False

    target = resolve_link(path, link)
    if target is None or not target.exists() or not target.is_file():
        return False

    return read_metadata_value(target, "status") == "superseded"


def resolve_link(path: Path, link: str) -> Path | None:
    clean_link = link.split("#", 1)[0]
    if not clean_link:
        return None
    return (path.parent / clean_link).resolve()


def read_metadata_value(path: Path, key: str) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    prefix = f"- {key}:"
    for line in lines[:6]:
        if line.startswith(prefix):
            return line.split(":", 1)[1].strip()
    return ""


def is_external_link(link: str) -> bool:
    return link.startswith("http://") or link.startswith("https://")


def rel(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


if __name__ == "__main__":
    raise SystemExit(main())
