from __future__ import annotations

from pathlib import Path

import app.main as main_module


def test_main_uses_canonical_market_data_runner_and_default_paths(
    tmp_path: Path,
    monkeypatch,
) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    db_path = tmp_path / "data" / "stock_data.sqlite3"
    observed: dict[str, str] = {}

    def fake_run_import(
        *,
        input_dir: str,
        db_path: str,
        schema_path: str,
    ) -> None:
        observed["input_dir"] = input_dir
        observed["db_path"] = db_path
        observed["schema_path"] = schema_path

    monkeypatch.setattr(main_module, "DEFAULT_DB_PATH", str(db_path))
    monkeypatch.setattr(main_module, "DEFAULT_SCHEMA_PATH", "app/db/schema.sql")
    monkeypatch.setattr(main_module, "run_import", fake_run_import)
    monkeypatch.setattr(main_module.sys, "argv", ["main.py", str(input_dir)])

    main_module.main()

    assert observed == {
        "input_dir": str(input_dir),
        "db_path": str(db_path),
        "schema_path": "app/db/schema.sql",
    }
    assert db_path.parent.exists()
