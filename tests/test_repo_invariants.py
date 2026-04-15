from __future__ import annotations

import app.market_data as market_data

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = REPO_ROOT / "app"
LEGACY_SHIM_DIRS = (
    APP_ROOT / "pipeline",
    APP_ROOT / "retrieval",
    APP_ROOT / "services",
)


def test_app_code_does_not_import_from_scripts() -> None:
    violations: list[str] = []
    for path in APP_ROOT.rglob("*.py"):
        content = path.read_text(encoding="utf-8")
        if "from scripts." in content or "import scripts." in content:
            violations.append(str(path.relative_to(REPO_ROOT)))
    assert violations == []


def test_legacy_shim_packages_do_not_contain_python_modules() -> None:
    legacy_modules: list[str] = []
    for directory in LEGACY_SHIM_DIRS:
        if not directory.exists():
            continue
        for path in directory.rglob("*.py"):
            legacy_modules.append(str(path.relative_to(REPO_ROOT)))
    assert legacy_modules == []


def test_repo_does_not_import_legacy_market_data_lineage_module() -> None:
    violations: list[str] = []
    forbidden_reference = "app.market_data." + "lineage_registry"
    for path in REPO_ROOT.rglob("*.py"):
        relative_path = path.relative_to(REPO_ROOT)
        if relative_path.parts and relative_path.parts[0].startswith("."):
            continue
        content = path.read_text(encoding="utf-8")
        if forbidden_reference in content:
            violations.append(str(relative_path))
    assert violations == []


def test_market_data_package_exports_stage_specific_artifact_root_name() -> None:
    assert "get_market_data_artifact_root" in market_data.__all__


def test_market_data_package_does_not_export_whole_submodules() -> None:
    assert "artifact_retrieval" not in market_data.__all__
    assert "ingest" not in market_data.__all__
    assert "retrieval" not in market_data.__all__
