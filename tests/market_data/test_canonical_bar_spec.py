from __future__ import annotations

import json
import shutil
from pathlib import Path

import app.market_data as market_data

from app.market_data.canonical_bar_spec import CanonicalBarSpec, canonical_bar_spec_from_payload
from app.market_data.artifacts import get_canonical_bar_set_manifest, get_import_run_manifest
from app.market_data.import_runner import run_import


def test_canonical_bar_spec_exposes_stable_id_hash_and_payload() -> None:
    spec = CanonicalBarSpec(timeframe="1d", source="massive_csv")
    spec_from_payload = canonical_bar_spec_from_payload(spec.payload)

    assert spec.canonical_bar_spec_id.startswith("cbspec_")
    assert len(spec.content_hash) == 64
    assert spec.version == "v1"
    assert spec.payload == {
        "adjustment_input_field": "none",
        "adjustment_source_semantics": "none_raw",
        "canonical_price_basis": "raw",
        "source": "massive_csv",
        "timeframe": "1d",
        "volume_adjustment_rule": "none",
    }
    assert spec_from_payload == spec
    assert market_data.CanonicalBarSpec is CanonicalBarSpec


def test_market_data_manifests_use_canonical_bar_spec_object_consistently(tmp_path: Path) -> None:
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    fixture_path = Path("tests/fixtures/valid_daily.csv")
    shutil.copy(fixture_path, input_dir / fixture_path.name)

    db_path = tmp_path / "stock_data.sqlite3"
    run_import(
        input_dir=str(input_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="test-canonical-bar-spec-001",
    )

    import_run_manifest = get_import_run_manifest(str(db_path), "test-canonical-bar-spec-001")
    canonical_manifest = get_canonical_bar_set_manifest(
        str(db_path),
        import_run_manifest["canonical_bar_set_content_hash"],
    )
    expected_spec = CanonicalBarSpec(
        timeframe=import_run_manifest["canonical_bar_spec"]["timeframe"],
        source=import_run_manifest["canonical_bar_spec"]["source"],
        version=import_run_manifest["canonical_bar_spec_version"],
    )

    assert import_run_manifest["canonical_bar_spec_id"] == expected_spec.canonical_bar_spec_id
    assert import_run_manifest["canonical_bar_spec_content_hash"] == expected_spec.content_hash
    assert canonical_manifest["canonical_bar_spec_id"] == expected_spec.canonical_bar_spec_id
    assert canonical_manifest["canonical_bar_spec_content_hash"] == expected_spec.content_hash
    assert json.dumps(import_run_manifest["canonical_bar_spec"], sort_keys=True) == json.dumps(expected_spec.payload, sort_keys=True)
