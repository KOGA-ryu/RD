from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Mapping

from app.market_data.ids import sha256_json
from app.market_data.ticker_taxonomy_overlay import (
    DEFAULT_RESEARCH_CANDIDATE_VALUES,
    TAXONOMY_CONFIDENCE_VALUES,
    TAXONOMY_SOURCE_PATTERN,
    TAXONOMY_VERSION_PATTERN,
    TICKER_TAXONOMY_OVERLAY_ALLOWED_CLASSES,
    is_exact_utc_timestamp,
    normalize_ticker_taxonomy_cik,
    normalize_ticker_taxonomy_exchange,
)


TICKER_TAXONOMY_REVIEW_PACKET_HEADER = [
    "batch_id",
    "norm_ticker",
    "norm_exchange",
    "instrument_class",
    "company_name",
    "cik",
    "security_key",
    "identity_match_method",
    "identity_match_confidence",
    "sic_code",
    "sic_description",
    "source_provenance",
    "row_fingerprint",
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
LOCKED_TICKER_TAXONOMY_REVIEW_FIELDS = [
    "batch_id",
    "norm_ticker",
    "norm_exchange",
    "instrument_class",
    "company_name",
    "cik",
    "security_key",
    "identity_match_method",
    "identity_match_confidence",
    "sic_code",
    "sic_description",
    "source_provenance",
]
EDITABLE_TICKER_TAXONOMY_FIELDS = [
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
REQUIRED_LOCKED_FIELDS = [
    "batch_id",
    "norm_ticker",
    "norm_exchange",
    "instrument_class",
    "company_name",
    "security_key",
    "identity_match_method",
    "identity_match_confidence",
    "source_provenance",
    "row_fingerprint",
]


def build_ticker_taxonomy_review_row_fingerprint(row: Mapping[str, Any]) -> str:
    payload = {
        field: _normalize_locked_field(field=field, value=row.get(field))
        for field in LOCKED_TICKER_TAXONOMY_REVIEW_FIELDS
    }
    return sha256_json(payload)


def validate_completed_ticker_taxonomy_review_batch(
    *,
    csv_path: str,
    expected_batch_id: str | None = None,
) -> dict[str, Any]:
    path = Path(csv_path).expanduser().resolve()
    if not path.exists():
        raise ValueError(f"completed taxonomy review csv does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"completed taxonomy review csv is not a file: {path}")

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        raw_rows = [dict(row) for row in reader]

    issues: list[str] = []
    if fieldnames != TICKER_TAXONOMY_REVIEW_PACKET_HEADER:
        issues.append("csv header does not match expected taxonomy review packet header")

    rows = [_normalize_review_row(row) for row in raw_rows]
    listing_keys: set[tuple[str, str]] = set()
    for index, row in enumerate(rows, start=1):
        prefix = f"row {index} key {row['norm_ticker'] or '<blank>'}|{row['norm_exchange'] or '<blank>'}"
        if expected_batch_id and row["batch_id"] != expected_batch_id:
            issues.append(f"{prefix}: batch_id does not match expected batch_id")
        for field in REQUIRED_LOCKED_FIELDS:
            if not row[field]:
                issues.append(f"{prefix}: required field {field} is blank")

        if row["instrument_class"] not in TICKER_TAXONOMY_OVERLAY_ALLOWED_CLASSES:
            issues.append(f"{prefix}: instrument_class must be common_stock or adr")
        if row["identity_match_confidence"] != "high":
            issues.append(f"{prefix}: identity_match_confidence must remain high")

        listing_key = (row["norm_ticker"], row["norm_exchange"])
        if listing_key in listing_keys:
            issues.append(f"{prefix}: duplicate review packet listing key")
        listing_keys.add(listing_key)

        expected_fingerprint = build_ticker_taxonomy_review_row_fingerprint(row)
        if row["row_fingerprint"] != expected_fingerprint:
            issues.append(f"{prefix}: row_fingerprint does not match locked identity fields")

        if not row["sector"]:
            issues.append(f"{prefix}: sector is required")
        if not row["industry"]:
            issues.append(f"{prefix}: industry is required")
        if not row["taxonomy_source"]:
            issues.append(f"{prefix}: taxonomy_source is required")
        if not row["taxonomy_version"]:
            issues.append(f"{prefix}: taxonomy_version is required")
        if not row["taxonomy_confidence"]:
            issues.append(f"{prefix}: taxonomy_confidence is required")
        if not row["taxonomy_reviewed_by"]:
            issues.append(f"{prefix}: taxonomy_reviewed_by is required")
        if not row["taxonomy_reviewed_at"]:
            issues.append(f"{prefix}: taxonomy_reviewed_at is required")

        if row["taxonomy_source"] and not TAXONOMY_SOURCE_PATTERN.fullmatch(row["taxonomy_source"]):
            issues.append(f"{prefix}: taxonomy_source must be lowercase snake_case")
        if row["taxonomy_version"] and not TAXONOMY_VERSION_PATTERN.fullmatch(row["taxonomy_version"]):
            issues.append(f"{prefix}: taxonomy_version format is invalid")
        if row["taxonomy_confidence"] and row["taxonomy_confidence"] not in TAXONOMY_CONFIDENCE_VALUES:
            issues.append(f"{prefix}: taxonomy_confidence is invalid")
        if row["default_research_universe_candidate"] not in DEFAULT_RESEARCH_CANDIDATE_VALUES:
            issues.append(f"{prefix}: default_research_universe_candidate must be blank, true, or false")
        if row["taxonomy_reviewed_at"] and not is_exact_utc_timestamp(row["taxonomy_reviewed_at"]):
            issues.append(f"{prefix}: taxonomy_reviewed_at must be YYYY-MM-DDTHH:MM:SSZ")

    return {
        "csv_path": str(path),
        "valid": not issues,
        "issue_count": len(issues),
        "issues": issues,
        "summary": {
            "row_count": len(rows),
            "expected_batch_id": expected_batch_id,
        },
    }


def review_row_to_overlay_row(row: Mapping[str, Any]) -> dict[str, str]:
    normalized = _normalize_review_row(row)
    return {
        "norm_ticker": normalized["norm_ticker"],
        "norm_exchange": normalized["norm_exchange"],
        "instrument_class": normalized["instrument_class"],
        "company_name": normalized["company_name"],
        "cik": normalized["cik"],
        "sector": normalized["sector"],
        "industry": normalized["industry"],
        "subindustry": normalized["subindustry"],
        "taxonomy_source": normalized["taxonomy_source"],
        "taxonomy_version": normalized["taxonomy_version"],
        "taxonomy_confidence": normalized["taxonomy_confidence"],
        "default_research_universe_candidate": normalized["default_research_universe_candidate"],
        "taxonomy_reviewed_by": normalized["taxonomy_reviewed_by"],
        "taxonomy_reviewed_at": normalized["taxonomy_reviewed_at"],
        "taxonomy_notes": normalized["taxonomy_notes"],
    }


def _normalize_review_row(row: Mapping[str, Any]) -> dict[str, str]:
    normalized = {field: str(row.get(field, "")).strip() for field in TICKER_TAXONOMY_REVIEW_PACKET_HEADER}
    normalized["norm_ticker"] = normalized["norm_ticker"].upper()
    normalized["norm_exchange"] = normalize_ticker_taxonomy_exchange(normalized["norm_exchange"])
    normalized["instrument_class"] = normalized["instrument_class"].lower()
    normalized["cik"] = normalize_ticker_taxonomy_cik(normalized["cik"])
    normalized["identity_match_confidence"] = normalized["identity_match_confidence"].lower()
    normalized["taxonomy_source"] = normalized["taxonomy_source"].lower()
    normalized["taxonomy_confidence"] = normalized["taxonomy_confidence"].lower()
    normalized["default_research_universe_candidate"] = normalized["default_research_universe_candidate"].lower()
    normalized["source_provenance"] = _normalize_source_provenance(normalized["source_provenance"])
    return normalized


def _normalize_locked_field(*, field: str, value: Any) -> str:
    if field == "norm_ticker":
        return str(value or "").strip().upper()
    if field == "norm_exchange":
        return normalize_ticker_taxonomy_exchange(str(value or ""))
    if field == "cik":
        return normalize_ticker_taxonomy_cik(str(value or ""))
    if field in {"instrument_class", "identity_match_confidence"}:
        return str(value or "").strip().lower()
    if field == "source_provenance":
        return _normalize_source_provenance(value)
    return str(value or "").strip()


def _normalize_source_provenance(value: Any) -> str:
    if value in (None, ""):
        return ""
    if isinstance(value, str):
        text = value.strip()
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return text
        return json.dumps(parsed, sort_keys=True, separators=(",", ":"))
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


__all__ = [
    "EDITABLE_TICKER_TAXONOMY_FIELDS",
    "LOCKED_TICKER_TAXONOMY_REVIEW_FIELDS",
    "TICKER_TAXONOMY_REVIEW_PACKET_HEADER",
    "build_ticker_taxonomy_review_row_fingerprint",
    "review_row_to_overlay_row",
    "validate_completed_ticker_taxonomy_review_batch",
]
