from __future__ import annotations

import csv
import json
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

from app.market_data.ids import sha256_json
from app.market_data.organized_universe import (
    build_generated_security_master_overlay,
    refresh_public_reference_snapshots,
)
from app.market_data.ticker_agent_package_fingerprints import (
    compute_reference_snapshot_fingerprint,
    compute_ticker_agent_package_fingerprint,
)
from app.market_data.ticker_agent_package_validation import EXPECTED_BATCH_HEADER, validate_ticker_agent_handoff_package
from app.market_data.ticker_taxonomy_overlay import (
    load_ticker_taxonomy_overlay,
    normalize_company_name_for_compare,
    normalize_ticker_taxonomy_cik,
    normalize_ticker_taxonomy_exchange,
)


PREFILL_SUMMARY_NAME = "prefill_summary.json"
PREFILL_ARTIFACT_TYPE = "ticker_agent_batch_prefill_summary"
PREFILLABLE_INSTRUMENT_CLASSES = {"etf", "fund", "preferred", "warrant", "right", "unit", "trust", "note"}
COMPANY_LINKED_INSTRUMENT_CLASSES = {"common_stock", "adr"}
TAXONOMY_PREFILL_CONFIDENCE = "high"
SEED_ONLY_FIELDS = {"batch_id", "source_trade_date", "ticker"}
REFERENCE_SNAPSHOT_SUMMARY_RELPATH = "_prefill_reference_cache/reference_source_snapshots_v2/summary.json"


def prefill_ticker_agent_batches_from_reference(
    *,
    package_root: str,
    output_root: str,
    reference_input_root: str | None = None,
    sec_user_agent: str | None = None,
    taxonomy_overlay_path: str | None = None,
) -> dict[str, Any]:
    package_validation = validate_ticker_agent_handoff_package(package_root=package_root)
    if not package_validation["valid"]:
        return {
            "valid": False,
            "issue_count": package_validation["issue_count"],
            "issues": package_validation["issues"],
            "summary": {},
        }

    if reference_input_root is None and not sec_user_agent:
        raise ValueError("live SEC reference refresh requires sec_user_agent when reference_input_root is omitted")

    source_root = Path(package_root).expanduser().resolve()
    output_dir = Path(output_root).expanduser().resolve()
    if output_dir.exists():
        raise ValueError(f"output_root already exists: {output_dir}")

    source_fingerprint = compute_ticker_agent_package_fingerprint(package_root=source_root)
    shutil.copytree(source_root, output_dir)

    manifest_path = output_dir / "agent_batches" / "batch_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _rewrite_manifest_paths(manifest=manifest, package_root=output_dir)

    tickers_path = output_dir / "tickers.txt"
    tickers = [line.strip() for line in tickers_path.read_text(encoding="utf-8").splitlines() if line.strip()]

    reference_cache_root = output_dir / "_prefill_reference_cache"
    reference_snapshots = refresh_public_reference_snapshots(
        output_root=str(reference_cache_root),
        universe_tickers=tickers,
        reference_input_root=reference_input_root,
        sec_user_agent=sec_user_agent,
    )
    reference_metadata = compute_reference_snapshot_fingerprint(reference_snapshots=reference_snapshots)
    generated_overlay = build_generated_security_master_overlay(
        ticker_universe={"rows": [{"ticker": ticker} for ticker in tickers]},
        reference_snapshots=reference_snapshots,
    )
    overlay_by_ticker = {str(row["ticker"]): row for row in generated_overlay["rows"]}

    taxonomy_overlay = None
    if taxonomy_overlay_path is not None:
        taxonomy_overlay = load_ticker_taxonomy_overlay(overlay_path=taxonomy_overlay_path)

    resolved_prefill_count = 0
    unresolved_prefill_count = 0
    untouched_count = 0
    prefilled_examples: list[dict[str, Any]] = []
    taxonomy_prefilled_common_stock_count = 0
    taxonomy_prefilled_adr_count = 0
    taxonomy_prefill_skip_reasons: Counter[str] = Counter()

    for batch in manifest["batches"]:
        csv_path = Path(str(batch["csv_template_path"])).expanduser().resolve()
        rows = _read_csv_rows(csv_path)
        rewritten_rows: list[dict[str, str]] = []
        for row in rows:
            if not _row_is_seed_only(row):
                rewritten_rows.append(dict(row))
                untouched_count += 1
                continue
            ticker = str(row["ticker"]).strip().upper()
            overlay_row = overlay_by_ticker.get(ticker)
            if overlay_row is None:
                rewritten_rows.append(dict(row))
                untouched_count += 1
                continue

            company_prefill = _build_company_linked_prefill_candidate(
                overlay_row=overlay_row,
                taxonomy_overlay=taxonomy_overlay,
            )
            if company_prefill["prefill"]:
                prefilled_row = _prefill_company_linked_row(
                    seed_row=row,
                    overlay_row=overlay_row,
                    taxonomy_row=company_prefill["taxonomy_row"],
                    source_package_fingerprint=source_fingerprint["package_fingerprint"],
                    reference_metadata=reference_metadata,
                    taxonomy_overlay=taxonomy_overlay,
                )
                rewritten_rows.append(prefilled_row)
                resolved_prefill_count += 1
                if prefilled_row["instrument_class"] == "common_stock":
                    taxonomy_prefilled_common_stock_count += 1
                else:
                    taxonomy_prefilled_adr_count += 1
                if len(prefilled_examples) < 5:
                    prefilled_examples.append(_build_prefilled_example(prefilled_row))
                continue
            skip_reason = company_prefill["skip_reason"]
            if skip_reason:
                taxonomy_prefill_skip_reasons[skip_reason] += 1

            if not _should_prefill_row(overlay_row):
                rewritten_rows.append(dict(row))
                untouched_count += 1
                continue

            prefilled_row = _prefill_non_company_row(
                seed_row=row,
                overlay_row=overlay_row,
                source_package_fingerprint=source_fingerprint["package_fingerprint"],
                reference_metadata=reference_metadata,
            )
            rewritten_rows.append(prefilled_row)
            if prefilled_row["organization_status"].startswith("resolved"):
                resolved_prefill_count += 1
            else:
                unresolved_prefill_count += 1
            if len(prefilled_examples) < 5:
                prefilled_examples.append(_build_prefilled_example(prefilled_row))
        _write_csv_rows(csv_path, rewritten_rows)

    prefill_run_fingerprint = _build_prefill_run_fingerprint(
        source_package_fingerprint=source_fingerprint["package_fingerprint"],
        reference_snapshot_fingerprint=reference_metadata["reference_snapshot_fingerprint"],
        taxonomy_overlay_fingerprint=_taxonomy_overlay_fingerprint(taxonomy_overlay),
    )
    manifest["source_package_fingerprint"] = source_fingerprint["package_fingerprint"]
    manifest["prefill_run_fingerprint"] = prefill_run_fingerprint
    manifest["reference_snapshot_fingerprint"] = reference_metadata["reference_snapshot_fingerprint"]
    manifest["reference_snapshot_summary_path"] = REFERENCE_SNAPSHOT_SUMMARY_RELPATH
    manifest["reference_snapshot_as_of_date"] = reference_metadata["reference_snapshot_as_of_date"]
    manifest["taxonomy_overlay_path"] = taxonomy_overlay["overlay_path"] if taxonomy_overlay else None
    manifest["taxonomy_overlay_fingerprint"] = _taxonomy_overlay_fingerprint(taxonomy_overlay)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    derived_fingerprint = compute_ticker_agent_package_fingerprint(package_root=output_dir)
    summary = {
        "artifact_type": PREFILL_ARTIFACT_TYPE,
        "valid": True,
        "source_package_root": str(source_root),
        "output_package_root": str(output_dir),
        "source_package_fingerprint": source_fingerprint["package_fingerprint"],
        "derived_package_fingerprint": derived_fingerprint["package_fingerprint"],
        "prefill_run_fingerprint": prefill_run_fingerprint,
        "reference_snapshot_fingerprint": reference_metadata["reference_snapshot_fingerprint"],
        "reference_snapshot_as_of_date": reference_metadata["reference_snapshot_as_of_date"],
        "reference_snapshot_summary_path": manifest["reference_snapshot_summary_path"],
        "taxonomy_overlay_path": taxonomy_overlay["overlay_path"] if taxonomy_overlay else None,
        "taxonomy_overlay_fingerprint": _taxonomy_overlay_fingerprint(taxonomy_overlay),
        "fully_prefilled_resolved_count": resolved_prefill_count,
        "fully_prefilled_unresolved_count": unresolved_prefill_count,
        "untouched_row_count": untouched_count,
        "taxonomy_prefilled_common_stock_count": taxonomy_prefilled_common_stock_count,
        "taxonomy_prefilled_adr_count": taxonomy_prefilled_adr_count,
        "taxonomy_prefill_skipped_count": sum(taxonomy_prefill_skip_reasons.values()),
        "taxonomy_prefill_skip_reasons": dict(taxonomy_prefill_skip_reasons),
        "prefilled_examples": prefilled_examples,
    }
    (output_dir / PREFILL_SUMMARY_NAME).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "valid": True,
        "issue_count": 0,
        "issues": [],
        "summary": summary,
    }


def _rewrite_manifest_paths(*, manifest: dict[str, Any], package_root: Path) -> None:
    manifest["source_ticker_file"] = str((package_root / "tickers.txt").resolve())
    for batch in manifest.get("batches", []):
        batch_id = str(batch["batch_id"])
        batch["csv_template_path"] = str((package_root / "agent_batches" / "csv_templates" / f"{batch_id}.csv").resolve())
        batch["txt_list_path"] = str((package_root / "agent_batches" / "txt_lists" / f"{batch_id}.txt").resolve())


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _write_csv_rows(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=EXPECTED_BATCH_HEADER)
        writer.writeheader()
        writer.writerows(rows)


def _row_is_seed_only(row: dict[str, str]) -> bool:
    for key, value in row.items():
        if key in SEED_ONLY_FIELDS:
            continue
        if str(value).strip():
            return False
    return True


def _should_prefill_row(overlay_row: dict[str, Any]) -> bool:
    overlay_status = str(overlay_row.get("overlay_status") or "")
    instrument_class = str(overlay_row.get("instrument_class") or "")
    if overlay_status in {"unresolved_public_reference", "unresolved_conflict"}:
        return True
    return overlay_status == "matched" and instrument_class in PREFILLABLE_INSTRUMENT_CLASSES


def _build_company_linked_prefill_candidate(
    *,
    overlay_row: dict[str, Any],
    taxonomy_overlay: dict[str, Any] | None,
) -> dict[str, Any]:
    overlay_status = str(overlay_row.get("overlay_status") or "")
    instrument_class = str(overlay_row.get("instrument_class") or "")
    if overlay_status != "matched" or instrument_class not in COMPANY_LINKED_INSTRUMENT_CLASSES:
        return {"prefill": False, "skip_reason": None, "taxonomy_row": None}

    if str(overlay_row.get("match_confidence") or "").strip().lower() != TAXONOMY_PREFILL_CONFIDENCE:
        return {"prefill": False, "skip_reason": "identity_not_high_confidence", "taxonomy_row": None}

    listing_exchange = normalize_ticker_taxonomy_exchange(str(overlay_row.get("listing_exchange") or ""))
    if not listing_exchange:
        return {"prefill": False, "skip_reason": "identity_exchange_missing", "taxonomy_row": None}
    if not str(overlay_row.get("security_key") or "").strip():
        return {"prefill": False, "skip_reason": "identity_not_high_confidence", "taxonomy_row": None}
    if taxonomy_overlay is None:
        return {"prefill": False, "skip_reason": "taxonomy_missing", "taxonomy_row": None}

    listing_key = (str(overlay_row.get("ticker") or "").strip().upper(), listing_exchange)
    taxonomy_row = taxonomy_overlay["rows_by_listing"].get(listing_key)
    if taxonomy_row is None:
        return {"prefill": False, "skip_reason": "taxonomy_missing", "taxonomy_row": None}
    if taxonomy_row["taxonomy_confidence"] != TAXONOMY_PREFILL_CONFIDENCE:
        return {"prefill": False, "skip_reason": "taxonomy_low_confidence", "taxonomy_row": None}

    overlay_cik = normalize_ticker_taxonomy_cik(str(overlay_row.get("cik") or ""))
    taxonomy_cik = normalize_ticker_taxonomy_cik(str(taxonomy_row.get("cik") or ""))
    if overlay_cik and taxonomy_cik and overlay_cik != taxonomy_cik:
        return {"prefill": False, "skip_reason": "identity_taxonomy_cik_conflict", "taxonomy_row": None}

    overlay_name = normalize_company_name_for_compare(_preferred_company_name(overlay_row))
    taxonomy_name = normalize_company_name_for_compare(taxonomy_row.get("company_name"))
    if overlay_name and taxonomy_name and overlay_name != taxonomy_name:
        return {"prefill": False, "skip_reason": "identity_taxonomy_name_conflict", "taxonomy_row": None}

    return {"prefill": True, "skip_reason": None, "taxonomy_row": taxonomy_row}


def _prefill_non_company_row(
    *,
    seed_row: dict[str, str],
    overlay_row: dict[str, Any],
    source_package_fingerprint: str,
    reference_metadata: dict[str, Any],
) -> dict[str, str]:
    overlay_status = str(overlay_row.get("overlay_status") or "")
    instrument_class = str(overlay_row.get("instrument_class") or "")
    is_unresolved = overlay_status in {"unresolved_public_reference", "unresolved_conflict"}
    resolved_class = "unresolved" if is_unresolved else instrument_class
    company_name = _preferred_company_name(overlay_row)

    row = _blank_prefilled_row(seed_row=seed_row)
    row["company_name"] = "" if is_unresolved else company_name
    row["issuer_name"] = "" if is_unresolved else company_name
    row["listing_exchange"] = "" if is_unresolved else str(overlay_row.get("listing_exchange") or "")
    row["cik"] = "" if is_unresolved else str(overlay_row.get("cik") or "")
    row["security_key"] = str(overlay_row.get("security_key") or "")
    row["instrument_class"] = resolved_class
    _apply_instrument_gate_flags(row=row, instrument_class=resolved_class)

    row["sector"] = ""
    row["industry"] = ""
    row["subindustry"] = ""
    row["taxonomy_source"] = ""
    row["taxonomy_version"] = ""
    row["taxonomy_confidence"] = ""
    row["sic_code"] = "" if is_unresolved else str(overlay_row.get("coarse_industry_code") or "")
    row["sic_description"] = "" if is_unresolved else str(overlay_row.get("coarse_industry_description") or "")
    row["benchmark_role"] = ""
    row["default_research_universe_candidate"] = "false"

    if is_unresolved:
        row["sector_status"] = "unresolved"
        row["manual_review_required"] = "true"
        row["manual_review_reason"] = _unresolved_manual_review_reason(overlay_status=overlay_status)
        row["organization_status"] = overlay_status
    else:
        row["sector_status"] = "not_applicable"
        row["manual_review_required"] = "false"
        row["manual_review_reason"] = ""
        row["organization_status"] = "resolved_public_reference"

    row["identity_match_method"] = str(overlay_row.get("match_method") or "")
    row["identity_match_confidence"] = _normalize_confidence(str(overlay_row.get("match_confidence") or ""))
    row["resolved_from"] = "generated"
    row["correction_state"] = str(overlay_row.get("correction_state") or "")
    row["source_provenance"] = json.dumps(
        {
            "prefill_kind": "generated_reference_overlay",
            "source_package_fingerprint": source_package_fingerprint,
            "reference_snapshot_fingerprint": reference_metadata["reference_snapshot_fingerprint"],
            "reference_snapshot_as_of_date": reference_metadata["reference_snapshot_as_of_date"],
            "reference_snapshot_summary_path": REFERENCE_SNAPSHOT_SUMMARY_RELPATH,
            "generated_overlay_status": overlay_status,
            "generated_overlay_match_method": str(overlay_row.get("match_method") or ""),
            "generated_overlay_match_confidence": str(overlay_row.get("match_confidence") or ""),
            "generated_overlay_security_key": str(overlay_row.get("security_key") or ""),
            "generated_overlay_source_provenance": _parse_overlay_source_provenance(overlay_row.get("source_provenance")),
        },
        sort_keys=True,
    )
    row["notes"] = ""
    return row


def _prefill_company_linked_row(
    *,
    seed_row: dict[str, str],
    overlay_row: dict[str, Any],
    taxonomy_row: dict[str, str],
    source_package_fingerprint: str,
    reference_metadata: dict[str, Any],
    taxonomy_overlay: dict[str, Any],
) -> dict[str, str]:
    instrument_class = str(overlay_row.get("instrument_class") or "")
    company_name = _preferred_company_name(overlay_row)
    taxonomy_default_value = str(taxonomy_row.get("default_research_universe_candidate") or "")

    row = _blank_prefilled_row(seed_row=seed_row)
    row["company_name"] = company_name
    row["issuer_name"] = company_name
    row["listing_exchange"] = normalize_ticker_taxonomy_exchange(str(overlay_row.get("listing_exchange") or ""))
    row["cik"] = str(overlay_row.get("cik") or "")
    row["security_key"] = str(overlay_row.get("security_key") or "")
    row["instrument_class"] = instrument_class
    _apply_instrument_gate_flags(row=row, instrument_class=instrument_class)

    row["sector"] = taxonomy_row["sector"]
    row["industry"] = taxonomy_row["industry"]
    row["subindustry"] = taxonomy_row["subindustry"]
    row["taxonomy_source"] = taxonomy_row["taxonomy_source"]
    row["taxonomy_version"] = taxonomy_row["taxonomy_version"]
    row["taxonomy_confidence"] = taxonomy_row["taxonomy_confidence"]
    row["sector_status"] = "assigned"
    row["sic_code"] = str(overlay_row.get("coarse_industry_code") or "")
    row["sic_description"] = str(overlay_row.get("coarse_industry_description") or "")
    row["benchmark_role"] = ""
    row["default_research_universe_candidate"] = _resolve_taxonomy_default_research_candidate(
        instrument_class=instrument_class,
        overlay_value=taxonomy_default_value,
    )
    row["manual_review_required"] = "false"
    row["manual_review_reason"] = ""
    row["organization_status"] = "resolved_public_reference"
    row["identity_match_method"] = str(overlay_row.get("match_method") or "")
    row["identity_match_confidence"] = _normalize_confidence(str(overlay_row.get("match_confidence") or ""))
    row["resolved_from"] = "generated"
    row["correction_state"] = str(overlay_row.get("correction_state") or "")
    row["source_provenance"] = json.dumps(
        {
            "prefill_kind": "generated_identity_and_curated_taxonomy",
            "source_package_fingerprint": source_package_fingerprint,
            "reference_snapshot_fingerprint": reference_metadata["reference_snapshot_fingerprint"],
            "reference_snapshot_as_of_date": reference_metadata["reference_snapshot_as_of_date"],
            "reference_snapshot_summary_path": REFERENCE_SNAPSHOT_SUMMARY_RELPATH,
            "generated_overlay_status": str(overlay_row.get("overlay_status") or ""),
            "generated_overlay_match_method": str(overlay_row.get("match_method") or ""),
            "generated_overlay_match_confidence": str(overlay_row.get("match_confidence") or ""),
            "generated_overlay_security_key": str(overlay_row.get("security_key") or ""),
            "generated_overlay_source_provenance": _parse_overlay_source_provenance(overlay_row.get("source_provenance")),
            "taxonomy_overlay_path": taxonomy_overlay["overlay_path"],
            "taxonomy_overlay_fingerprint": taxonomy_overlay["summary"]["overlay_fingerprint"],
            "taxonomy_overlay_row_key": f"{taxonomy_row['norm_ticker']}|{taxonomy_row['norm_exchange']}",
            "taxonomy_overlay_reviewed_by": taxonomy_row["taxonomy_reviewed_by"],
            "taxonomy_overlay_reviewed_at": taxonomy_row["taxonomy_reviewed_at"],
        },
        sort_keys=True,
    )
    row["notes"] = str(taxonomy_row.get("taxonomy_notes") or "")
    return row


def _blank_prefilled_row(*, seed_row: dict[str, str]) -> dict[str, str]:
    row = {field: "" for field in EXPECTED_BATCH_HEADER}
    row["batch_id"] = str(seed_row["batch_id"]).strip()
    row["source_trade_date"] = str(seed_row["source_trade_date"]).strip()
    row["ticker"] = str(seed_row["ticker"]).strip().upper()
    return row


def _apply_instrument_gate_flags(*, row: dict[str, str], instrument_class: str) -> None:
    for field in (
        "is_common_stock",
        "is_etf",
        "is_fund",
        "is_adr",
        "is_preferred",
        "is_warrant",
        "is_right",
        "is_unit",
        "is_trust",
        "is_note",
    ):
        row[field] = "false"
    gate_field = {
        "common_stock": "is_common_stock",
        "etf": "is_etf",
        "fund": "is_fund",
        "adr": "is_adr",
        "preferred": "is_preferred",
        "warrant": "is_warrant",
        "right": "is_right",
        "unit": "is_unit",
        "trust": "is_trust",
        "note": "is_note",
    }.get(instrument_class)
    if gate_field is not None:
        row[gate_field] = "true"


def _preferred_company_name(overlay_row: dict[str, Any]) -> str:
    for key in ("company_name", "sec_name", "nasdaq_security_name"):
        value = str(overlay_row.get(key) or "").strip()
        if value:
            return value
    return ""


def _resolve_taxonomy_default_research_candidate(*, instrument_class: str, overlay_value: str) -> str:
    normalized = overlay_value.strip().lower()
    if normalized in {"true", "false"}:
        return normalized
    return "true" if instrument_class == "common_stock" else "false"


def _unresolved_manual_review_reason(*, overlay_status: str) -> str:
    if overlay_status == "unresolved_conflict":
        return "reference_conflict"
    if overlay_status == "unresolved_public_reference":
        return "reference_missing"
    return "ambiguous_match"


def _normalize_confidence(value: str) -> str:
    normalized = value.strip().lower()
    if normalized in {"high", "medium", "low"}:
        return normalized
    return "low"


def _taxonomy_overlay_fingerprint(taxonomy_overlay: dict[str, Any] | None) -> str | None:
    if taxonomy_overlay is None:
        return None
    return str(taxonomy_overlay["summary"]["overlay_fingerprint"])


def _build_prefill_run_fingerprint(
    *,
    source_package_fingerprint: str,
    reference_snapshot_fingerprint: str,
    taxonomy_overlay_fingerprint: str | None,
) -> str:
    payload = {
        "source_package_fingerprint": source_package_fingerprint,
        "reference_snapshot_fingerprint": reference_snapshot_fingerprint,
        "taxonomy_overlay_fingerprint": taxonomy_overlay_fingerprint,
        "prefill_scope": "complete_only_v2",
    }
    return sha256_json(payload)


def _build_prefilled_example(row: dict[str, str]) -> dict[str, Any]:
    return {
        "ticker": row["ticker"],
        "instrument_class": row["instrument_class"],
        "organization_status": row["organization_status"],
        "manual_review_reason": row["manual_review_reason"],
    }


def _parse_overlay_source_provenance(value: Any) -> Any:
    if value in (None, ""):
        return None
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


__all__ = ["PREFILL_SUMMARY_NAME", "prefill_ticker_agent_batches_from_reference"]
