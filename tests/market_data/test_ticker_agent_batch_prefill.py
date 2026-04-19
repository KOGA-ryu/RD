from __future__ import annotations

import csv
import json
from pathlib import Path

from app.market_data.ticker_agent_batch_prefill import prefill_ticker_agent_batches_from_reference
from app.market_data.ticker_agent_batch_consolidation import consolidate_ticker_agent_batches
from app.market_data.ticker_agent_package_validation import EXPECTED_BATCH_HEADER, validate_ticker_agent_handoff_package
from app.market_data.ticker_agent_resolved_parquet_validation import validate_resolved_ticker_universe_parquet_v2


def test_prefill_ticker_agent_batches_from_reference_prefills_complete_only_rows(monkeypatch, tmp_path: Path) -> None:
    package_root = _write_seed_package(tmp_path / "package", {"batch_001": ["AAAU", "AAPL", "AAAA"]})
    _patch_reference_overlay(monkeypatch, snapshot_tag="snapshot_a")

    payload = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled"),
        reference_input_root=str(tmp_path / "ref"),
    )

    assert payload["valid"] is True
    summary = payload["summary"]
    assert summary["fully_prefilled_resolved_count"] == 1
    assert summary["fully_prefilled_unresolved_count"] == 1
    assert summary["untouched_row_count"] == 1
    assert summary["taxonomy_prefilled_common_stock_count"] == 0
    assert summary["taxonomy_prefill_skip_reasons"] == {"taxonomy_missing": 1}

    derived_root = Path(summary["output_package_root"])
    validation = validate_ticker_agent_handoff_package(package_root=str(derived_root))
    assert validation["valid"] is True

    rows = _read_csv_rows(derived_root / "agent_batches" / "csv_templates" / "batch_001.csv")
    row_by_ticker = {row["ticker"]: row for row in rows}
    assert row_by_ticker["AAAU"]["instrument_class"] == "etf"
    assert row_by_ticker["AAAU"]["sector_status"] == "not_applicable"
    assert row_by_ticker["AAAU"]["resolved_from"] == "generated"
    assert row_by_ticker["AAAU"]["manual_review_required"] == "false"
    assert row_by_ticker["AAAA"]["instrument_class"] == "unresolved"
    assert row_by_ticker["AAAA"]["manual_review_required"] == "true"
    assert row_by_ticker["AAAA"]["manual_review_reason"] == "reference_missing"
    assert row_by_ticker["AAAA"]["cik"] == ""
    assert row_by_ticker["AAPL"]["instrument_class"] == ""

    manifest = json.loads((derived_root / "agent_batches" / "batch_manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_package_fingerprint"]
    assert manifest["prefill_run_fingerprint"]
    assert manifest["reference_snapshot_fingerprint"]
    assert manifest["taxonomy_overlay_path"] is None


def test_prefill_ticker_agent_batches_from_reference_prefills_high_confidence_common_stock_and_adr(
    monkeypatch,
    tmp_path: Path,
) -> None:
    package_root = _write_seed_package(tmp_path / "package", {"batch_001": ["AAPL", "ABEV", "AAAU", "AAAA"]})
    overlay_path = _write_taxonomy_overlay(
        tmp_path / "taxonomy.csv",
        [
            _taxonomy_row(
                ticker="AAPL",
                exchange="NASDAQ",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
                sector="Information Technology",
                industry="Technology Hardware",
                subindustry="Consumer Electronics",
                default_research_universe_candidate="true",
            ),
            _taxonomy_row(
                ticker="ABEV",
                exchange="NYSE",
                instrument_class="adr",
                company_name="Ambev S.A. ADR",
                cik="",
                sector="Consumer Staples",
                industry="Beverages",
                subindustry="Brewers",
                default_research_universe_candidate="",
            ),
        ],
    )
    _patch_reference_overlay(monkeypatch, snapshot_tag="snapshot_taxonomy")

    payload = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled"),
        reference_input_root=str(tmp_path / "ref"),
        taxonomy_overlay_path=str(overlay_path),
    )

    assert payload["valid"] is True
    summary = payload["summary"]
    assert summary["taxonomy_prefilled_common_stock_count"] == 1
    assert summary["taxonomy_prefilled_adr_count"] == 1
    assert summary["taxonomy_prefill_skipped_count"] == 0

    rows = _read_csv_rows(Path(summary["output_package_root"]) / "agent_batches" / "csv_templates" / "batch_001.csv")
    row_by_ticker = {row["ticker"]: row for row in rows}

    assert row_by_ticker["AAPL"]["instrument_class"] == "common_stock"
    assert row_by_ticker["AAPL"]["sector"] == "Information Technology"
    assert row_by_ticker["AAPL"]["taxonomy_source"] == "curated_current_market_taxonomy"
    assert row_by_ticker["AAPL"]["default_research_universe_candidate"] == "true"
    assert row_by_ticker["AAPL"]["resolved_from"] == "generated"

    assert row_by_ticker["ABEV"]["instrument_class"] == "adr"
    assert row_by_ticker["ABEV"]["sector"] == "Consumer Staples"
    assert row_by_ticker["ABEV"]["default_research_universe_candidate"] == "false"
    assert row_by_ticker["ABEV"]["manual_review_required"] == "false"
    assert row_by_ticker["ABEV"]["manual_review_reason"] == ""

    assert row_by_ticker["AAAU"]["instrument_class"] == "etf"
    assert row_by_ticker["AAAA"]["instrument_class"] == "unresolved"

    aapl_provenance = json.loads(row_by_ticker["AAPL"]["source_provenance"])
    assert aapl_provenance["prefill_kind"] == "generated_identity_and_curated_taxonomy"
    assert aapl_provenance["taxonomy_overlay_row_key"] == "AAPL|NASDAQ"
    assert aapl_provenance["taxonomy_overlay_fingerprint"] == summary["taxonomy_overlay_fingerprint"]


def test_prefill_ticker_agent_batches_from_reference_uses_exchange_synonyms(monkeypatch, tmp_path: Path) -> None:
    package_root = _write_seed_package(tmp_path / "package", {"batch_001": ["AAPL"]})
    overlay_path = _write_taxonomy_overlay(
        tmp_path / "taxonomy.csv",
        [
            _taxonomy_row(
                ticker="AAPL",
                exchange="XNAS",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
                sector="Information Technology",
                industry="Technology Hardware",
                subindustry="Consumer Electronics",
                default_research_universe_candidate="true",
            )
        ],
    )
    _patch_reference_overlay(monkeypatch, snapshot_tag="snapshot_synonym")

    payload = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled"),
        reference_input_root=str(tmp_path / "ref"),
        taxonomy_overlay_path=str(overlay_path),
    )

    assert payload["valid"] is True
    rows = _read_csv_rows(Path(payload["summary"]["output_package_root"]) / "agent_batches" / "csv_templates" / "batch_001.csv")
    assert rows[0]["instrument_class"] == "common_stock"
    assert rows[0]["sector"] == "Information Technology"


def test_prefill_ticker_agent_batches_from_reference_skips_common_stock_name_conflict(monkeypatch, tmp_path: Path) -> None:
    package_root = _write_seed_package(tmp_path / "package", {"batch_001": ["AAPL"]})
    overlay_path = _write_taxonomy_overlay(
        tmp_path / "taxonomy.csv",
        [
            _taxonomy_row(
                ticker="AAPL",
                exchange="NASDAQ",
                instrument_class="common_stock",
                company_name="Wrong Name Corp.",
                cik="320193",
                sector="Information Technology",
                industry="Technology Hardware",
                subindustry="Consumer Electronics",
                default_research_universe_candidate="true",
            )
        ],
    )
    _patch_reference_overlay(monkeypatch, snapshot_tag="snapshot_name_conflict")

    payload = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled"),
        reference_input_root=str(tmp_path / "ref"),
        taxonomy_overlay_path=str(overlay_path),
    )

    assert payload["valid"] is True
    assert payload["summary"]["taxonomy_prefill_skip_reasons"] == {"identity_taxonomy_name_conflict": 1}
    rows = _read_csv_rows(Path(payload["summary"]["output_package_root"]) / "agent_batches" / "csv_templates" / "batch_001.csv")
    assert rows[0]["instrument_class"] == ""


def test_prefill_ticker_agent_batches_from_reference_accepts_padded_identity_cik_with_unpadded_taxonomy_cik(
    monkeypatch,
    tmp_path: Path,
) -> None:
    package_root = _write_seed_package(tmp_path / "package", {"batch_001": ["AAPL"]})
    overlay_path = _write_taxonomy_overlay(
        tmp_path / "taxonomy.csv",
        [
            _taxonomy_row(
                ticker="AAPL",
                exchange="NASDAQ",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
                sector="Information Technology",
                industry="Technology Hardware",
                subindustry="Consumer Electronics",
                default_research_universe_candidate="true",
            )
        ],
    )
    _patch_reference_overlay(monkeypatch, snapshot_tag="snapshot_padded_cik")

    def fake_build_generated_security_master_overlay(*, ticker_universe, reference_snapshots):
        return {
            "rows": [
                {
                    "ticker": "AAPL",
                    "security_key": "security_aapl_generated",
                    "company_name": "Apple Inc.",
                    "sec_name": "Apple Inc.",
                    "nasdaq_security_name": None,
                    "listing_exchange": "NASDAQ",
                    "cik": "0000320193",
                    "instrument_class": "common_stock",
                    "coarse_industry_code": "3571",
                    "coarse_industry_description": "Electronic Computers",
                    "match_method": "exact_sec_ticker_exchange",
                    "match_confidence": "high",
                    "overlay_status": "matched",
                    "correction_state": "generated_resolved",
                    "source_provenance": json.dumps({"snapshot_tag": "snapshot_padded_cik"}),
                }
            ]
        }

    monkeypatch.setattr(
        "app.market_data.ticker_agent_batch_prefill.build_generated_security_master_overlay",
        fake_build_generated_security_master_overlay,
    )

    payload = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled"),
        reference_input_root=str(tmp_path / "ref"),
        taxonomy_overlay_path=str(overlay_path),
    )

    assert payload["valid"] is True
    assert payload["summary"]["taxonomy_prefill_skip_reasons"] == {}
    rows = _read_csv_rows(Path(payload["summary"]["output_package_root"]) / "agent_batches" / "csv_templates" / "batch_001.csv")
    assert rows[0]["instrument_class"] == "common_stock"
    assert rows[0]["cik"] == "0000320193"


def test_prefill_ticker_agent_batches_from_reference_is_stable_for_same_input(monkeypatch, tmp_path: Path) -> None:
    package_root = _write_seed_package(tmp_path / "package", {"batch_001": ["AAPL", "AAAU", "AAAA"]})
    overlay_path = _write_taxonomy_overlay(
        tmp_path / "taxonomy.csv",
        [
            _taxonomy_row(
                ticker="AAPL",
                exchange="NASDAQ",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
                sector="Information Technology",
                industry="Technology Hardware",
                subindustry="Consumer Electronics",
                default_research_universe_candidate="true",
            )
        ],
    )
    _patch_reference_overlay(monkeypatch, snapshot_tag="stable_snapshot")

    first = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled_one"),
        reference_input_root=str(tmp_path / "ref"),
        taxonomy_overlay_path=str(overlay_path),
    )
    second = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled_two"),
        reference_input_root=str(tmp_path / "ref"),
        taxonomy_overlay_path=str(overlay_path),
    )

    assert first["summary"]["prefill_run_fingerprint"] == second["summary"]["prefill_run_fingerprint"]
    assert first["summary"]["derived_package_fingerprint"] == second["summary"]["derived_package_fingerprint"]


def test_prefill_ticker_agent_batches_from_reference_records_changed_snapshot_and_taxonomy_provenance(
    monkeypatch,
    tmp_path: Path,
) -> None:
    package_root = _write_seed_package(tmp_path / "package", {"batch_001": ["AAPL"]})
    first_overlay = _write_taxonomy_overlay(
        tmp_path / "taxonomy_one.csv",
        [
            _taxonomy_row(
                ticker="AAPL",
                exchange="NASDAQ",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
                sector="Information Technology",
                industry="Technology Hardware",
                subindustry="Consumer Electronics",
                default_research_universe_candidate="true",
            )
        ],
    )
    second_overlay = _write_taxonomy_overlay(
        tmp_path / "taxonomy_two.csv",
        [
            _taxonomy_row(
                ticker="AAPL",
                exchange="NASDAQ",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
                sector="Information Technology",
                industry="Technology Hardware",
                subindustry="Consumer Electronics",
                default_research_universe_candidate="false",
            )
        ],
    )
    _patch_reference_overlay(monkeypatch, snapshot_tag="snapshot_a")
    first = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled_one"),
        reference_input_root=str(tmp_path / "ref"),
        taxonomy_overlay_path=str(first_overlay),
    )

    _patch_reference_overlay(monkeypatch, snapshot_tag="snapshot_b")
    second = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled_two"),
        reference_input_root=str(tmp_path / "ref"),
        taxonomy_overlay_path=str(second_overlay),
    )

    assert first["summary"]["reference_snapshot_fingerprint"] != second["summary"]["reference_snapshot_fingerprint"]
    assert first["summary"]["taxonomy_overlay_fingerprint"] != second["summary"]["taxonomy_overlay_fingerprint"]
    first_rows = _read_csv_rows(Path(first["summary"]["output_package_root"]) / "agent_batches" / "csv_templates" / "batch_001.csv")
    second_rows = _read_csv_rows(Path(second["summary"]["output_package_root"]) / "agent_batches" / "csv_templates" / "batch_001.csv")
    assert first_rows[0]["source_provenance"] != second_rows[0]["source_provenance"]
    assert first_rows[0]["default_research_universe_candidate"] != second_rows[0]["default_research_universe_candidate"]


def test_prefill_ticker_agent_batches_from_reference_end_to_end_with_consolidation(
    monkeypatch,
    tmp_path: Path,
) -> None:
    package_root = _write_seed_package(tmp_path / "package", {"batch_001": ["AAPL", "ABEV", "AAAU", "AAAA"]})
    overlay_path = _write_taxonomy_overlay(
        tmp_path / "taxonomy.csv",
        [
            _taxonomy_row(
                ticker="AAPL",
                exchange="NASDAQ",
                instrument_class="common_stock",
                company_name="Apple Inc.",
                cik="320193",
                sector="Information Technology",
                industry="Technology Hardware",
                subindustry="Consumer Electronics",
                default_research_universe_candidate="true",
            ),
            _taxonomy_row(
                ticker="ABEV",
                exchange="NYSE",
                instrument_class="adr",
                company_name="Ambev S.A. ADR",
                cik="",
                sector="Consumer Staples",
                industry="Beverages",
                subindustry="Brewers",
                default_research_universe_candidate="",
            ),
        ],
    )
    _patch_reference_overlay(monkeypatch, snapshot_tag="snapshot_end_to_end")

    prefill_payload = prefill_ticker_agent_batches_from_reference(
        package_root=str(package_root),
        output_root=str(tmp_path / "prefilled"),
        reference_input_root=str(tmp_path / "ref"),
        taxonomy_overlay_path=str(overlay_path),
    )
    assert prefill_payload["valid"] is True

    consolidation = consolidate_ticker_agent_batches(
        package_root=prefill_payload["summary"]["output_package_root"],
        output_root=str(tmp_path / "consolidated"),
        as_of_date="2026-04-19",
    )
    assert consolidation["valid"] is True

    validation = validate_resolved_ticker_universe_parquet_v2(
        resolved_parquet_path=consolidation["summary"]["artifact_paths"]["resolved_parquet"],
        review_queue_parquet_path=consolidation["summary"]["artifact_paths"]["review_queue_parquet"],
    )
    assert validation["valid"] is True


def _write_seed_package(root: Path, batches: dict[str, list[str]]) -> Path:
    (root / "agent_batches" / "csv_templates").mkdir(parents=True, exist_ok=True)
    (root / "agent_batches" / "txt_lists").mkdir(parents=True, exist_ok=True)
    (root / "agent_handoff.md").write_text(
        "# Agent Handoff\n\nThe finished product is **not CSV**.\n\nCSV templates are a temporary human-annotation surface. Use Parquet later via `organized_ticker_universe_v1.parquet`.\n",
        encoding="utf-8",
    )
    (root / "agent_parquet_target.md").write_text(
        "# Parquet Target\n\nCSV is **not** the final product.\n\nThe canonical artifact is `organized_ticker_universe_v1.parquet`.\n",
        encoding="utf-8",
    )
    manifest_batches: list[dict[str, object]] = []
    all_tickers: list[str] = []
    for batch_id, tickers in batches.items():
        csv_path = root / "agent_batches" / "csv_templates" / f"{batch_id}.csv"
        txt_path = root / "agent_batches" / "txt_lists" / f"{batch_id}.txt"
        rows = []
        for ticker in tickers:
            row = {field: "" for field in EXPECTED_BATCH_HEADER}
            row["batch_id"] = batch_id
            row["source_trade_date"] = "2026-03-02"
            row["ticker"] = ticker
            rows.append(row)
        _write_csv_rows(csv_path, rows)
        txt_path.write_text("\n".join(tickers) + "\n", encoding="utf-8")
        all_tickers.extend(tickers)
        manifest_batches.append(
            {
                "batch_id": batch_id,
                "ticker_count": len(tickers),
                "txt_list_path": str(txt_path.resolve()),
                "csv_template_path": str(csv_path.resolve()),
                "first_ticker": tickers[0],
                "last_ticker": tickers[-1],
            }
        )
    (root / "tickers.txt").write_text("\n".join(all_tickers) + "\n", encoding="utf-8")
    manifest = {
        "artifact_type": "ticker_agent_batch_manifest",
        "schema_version": "ticker_agent_batch_manifest_v1",
        "source_trade_date": "2026-03-02",
        "source_ticker_file": str((root / "tickers.txt").resolve()),
        "total_ticker_count": len(all_tickers),
        "batch_size": max(len(tickers) for tickers in batches.values()),
        "batch_count": len(batches),
        "fieldnames": EXPECTED_BATCH_HEADER,
        "batches": manifest_batches,
    }
    (root / "agent_batches" / "batch_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return root


def _write_csv_rows(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=EXPECTED_BATCH_HEADER)
        writer.writeheader()
        writer.writerows(rows)


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _write_taxonomy_overlay(path: Path, rows: list[dict[str, str]]) -> Path:
    fieldnames = [
        "norm_ticker",
        "norm_exchange",
        "instrument_class",
        "company_name",
        "cik",
        "sector",
        "industry",
        "subindustry",
        "taxonomy_source",
        "taxonomy_version",
        "taxonomy_confidence",
        "default_research_universe_candidate",
        "taxonomy_reviewed_by",
        "taxonomy_reviewed_at",
        "taxonomy_notes",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _taxonomy_row(
    *,
    ticker: str,
    exchange: str,
    instrument_class: str,
    company_name: str,
    cik: str,
    sector: str,
    industry: str,
    subindustry: str,
    default_research_universe_candidate: str,
) -> dict[str, str]:
    return {
        "norm_ticker": ticker,
        "norm_exchange": exchange,
        "instrument_class": instrument_class,
        "company_name": company_name,
        "cik": cik,
        "sector": sector,
        "industry": industry,
        "subindustry": subindustry,
        "taxonomy_source": "curated_current_market_taxonomy",
        "taxonomy_version": "current_v1",
        "taxonomy_confidence": "high",
        "default_research_universe_candidate": default_research_universe_candidate,
        "taxonomy_reviewed_by": "pytest",
        "taxonomy_reviewed_at": "2026-04-19T00:00:00Z",
        "taxonomy_notes": "test overlay",
    }


def _patch_reference_overlay(monkeypatch, *, snapshot_tag: str) -> None:
    def fake_refresh_public_reference_snapshots(*, output_root: str, universe_tickers, reference_input_root=None, sec_user_agent=None):
        snapshot_root = Path(output_root).expanduser().resolve() / "reference_source_snapshots_v2"
        manifests_root = snapshot_root / "manifests"
        manifests_root.mkdir(parents=True, exist_ok=True)
        manifest_payload = {
            "source_name": "test_snapshot",
            "source_url": "file://test",
            "content_hash": snapshot_tag,
            "row_count": len(list(universe_tickers)),
        }
        (manifests_root / "test_snapshot.json").write_text(json.dumps(manifest_payload, indent=2), encoding="utf-8")
        return {
            "snapshot_root": str(snapshot_root),
            "snapshot_status": "complete",
            "as_of_date": "2026-04-19",
            "expected_submission_cik_count": 0,
            "fetched_submission_cik_count": 0,
            "missing_submission_ciks": [],
            "source_manifests": {"test_snapshot": manifest_payload},
        }

    def fake_build_generated_security_master_overlay(*, ticker_universe, reference_snapshots):
        rows = []
        for row in ticker_universe["rows"]:
            ticker = row["ticker"]
            if ticker == "AAAU":
                rows.append(
                    {
                        "ticker": ticker,
                        "security_key": "security_aaau_generated",
                        "company_name": "Goldman Sachs Physical Gold ETF",
                        "sec_name": "Goldman Sachs Physical Gold ETF",
                        "nasdaq_security_name": None,
                        "listing_exchange": "NYSE ARCA",
                        "cik": None,
                        "instrument_class": "etf",
                        "coarse_industry_code": None,
                        "coarse_industry_description": None,
                        "match_method": "exact_nasdaq_symbol",
                        "match_confidence": "high",
                        "overlay_status": "matched",
                        "correction_state": "generated_resolved",
                        "source_provenance": json.dumps({"snapshot_tag": snapshot_tag}),
                    }
                )
            elif ticker == "AAAA":
                rows.append(
                    {
                        "ticker": ticker,
                        "security_key": "security_unresolved_aaaa",
                        "company_name": None,
                        "sec_name": None,
                        "nasdaq_security_name": None,
                        "listing_exchange": None,
                        "cik": None,
                        "instrument_class": None,
                        "coarse_industry_code": None,
                        "coarse_industry_description": None,
                        "match_method": "unresolved",
                        "match_confidence": "unresolved",
                        "overlay_status": "unresolved_public_reference",
                        "correction_state": "generated_unresolved",
                        "source_provenance": json.dumps({"snapshot_tag": snapshot_tag}),
                    }
                )
            elif ticker == "ABEV":
                rows.append(
                    {
                        "ticker": ticker,
                        "security_key": "security_abev_generated",
                        "company_name": "Ambev S.A. ADR",
                        "sec_name": "Ambev S.A. ADR",
                        "nasdaq_security_name": None,
                        "listing_exchange": "NYSE",
                        "cik": "",
                        "instrument_class": "adr",
                        "coarse_industry_code": "2082",
                        "coarse_industry_description": "Malt Beverages",
                        "match_method": "exact_sec_ticker_exchange",
                        "match_confidence": "high",
                        "overlay_status": "matched",
                        "correction_state": "generated_resolved",
                        "source_provenance": json.dumps({"snapshot_tag": snapshot_tag}),
                    }
                )
            else:
                rows.append(
                    {
                        "ticker": ticker,
                        "security_key": "security_aapl_generated",
                        "company_name": "Apple Inc.",
                        "sec_name": "Apple Inc.",
                        "nasdaq_security_name": None,
                        "listing_exchange": "NASDAQ",
                        "cik": "320193",
                        "instrument_class": "common_stock",
                        "coarse_industry_code": "3571",
                        "coarse_industry_description": "Electronic Computers",
                        "match_method": "exact_sec_ticker_exchange",
                        "match_confidence": "high",
                        "overlay_status": "matched",
                        "correction_state": "generated_resolved",
                        "source_provenance": json.dumps({"snapshot_tag": snapshot_tag}),
                    }
                )
        return {"rows": rows}

    monkeypatch.setattr(
        "app.market_data.ticker_agent_batch_prefill.refresh_public_reference_snapshots",
        fake_refresh_public_reference_snapshots,
    )
    monkeypatch.setattr(
        "app.market_data.ticker_agent_batch_prefill.build_generated_security_master_overlay",
        fake_build_generated_security_master_overlay,
    )
    monkeypatch.setattr(
        "app.market_data.ticker_taxonomy_review_packets.refresh_public_reference_snapshots",
        fake_refresh_public_reference_snapshots,
    )
    monkeypatch.setattr(
        "app.market_data.ticker_taxonomy_review_packets.build_generated_security_master_overlay",
        fake_build_generated_security_master_overlay,
    )
    monkeypatch.setattr(
        "app.market_data.ticker_taxonomy_prefill_gaps.refresh_public_reference_snapshots",
        fake_refresh_public_reference_snapshots,
    )
    monkeypatch.setattr(
        "app.market_data.ticker_taxonomy_prefill_gaps.build_generated_security_master_overlay",
        fake_build_generated_security_master_overlay,
    )
