from __future__ import annotations

import csv
import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import Any


TICKER_TAXONOMY_OVERLAY_REQUIRED_COLUMNS = [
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
TICKER_TAXONOMY_OVERLAY_ALLOWED_CLASSES = {"common_stock", "adr"}
TAXONOMY_CONFIDENCE_VALUES = {"high", "medium", "low"}
DEFAULT_RESEARCH_CANDIDATE_VALUES = {"", "true", "false"}
TAXONOMY_SOURCE_PATTERN = re.compile(r"^[a-z0-9_]+$")
TAXONOMY_VERSION_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")
UTC_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
CIK_RE = re.compile(r"^\d{1,10}$")
LEGAL_SUFFIX_TOKENS = {
    "INC",
    "INCORPORATED",
    "CORP",
    "CORPORATION",
    "CO",
    "COMPANY",
    "LTD",
    "LIMITED",
    "PLC",
    "SA",
    "NV",
}
EXCHANGE_SYNONYMS = {
    "NASDAQ": "NASDAQ",
    "NASDAQ GLOBAL SELECT": "NASDAQ",
    "NASDAQ GLOBAL MARKET": "NASDAQ",
    "NASDAQ CAPITAL MARKET": "NASDAQ",
    "XNAS": "NASDAQ",
    "NYSE": "NYSE",
    "XNYS": "NYSE",
    "NYSE ARCA": "NYSE ARCA",
    "ARCA": "NYSE ARCA",
    "ARCX": "NYSE ARCA",
    "NYSE AMERICAN": "NYSE AMERICAN",
    "AMEX": "NYSE AMERICAN",
    "ASE": "NYSE AMERICAN",
    "XASE": "NYSE AMERICAN",
}


def validate_ticker_taxonomy_overlay(*, overlay_path: str) -> dict[str, Any]:
    path = Path(overlay_path).expanduser().resolve()
    if not path.exists():
        raise ValueError(f"taxonomy overlay does not exist: {path}")
    if not path.is_file():
        raise ValueError(f"taxonomy overlay is not a file: {path}")

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        raw_rows = [dict(row) for row in reader]

    issues: list[str] = []
    missing_columns = [column for column in TICKER_TAXONOMY_OVERLAY_REQUIRED_COLUMNS if column not in fieldnames]
    for column in missing_columns:
        issues.append(f"taxonomy overlay missing required column: {column}")

    rows: list[dict[str, str]] = []
    rows_by_listing: dict[tuple[str, str], dict[str, str]] = {}
    for index, raw_row in enumerate(raw_rows, start=1):
        row = _normalize_overlay_row(raw_row)
        rows.append(row)
        prefix = f"row {index} key {row['norm_ticker'] or '<blank>'}|{row['norm_exchange'] or '<blank>'}"

        for field in (
            "norm_ticker",
            "norm_exchange",
            "instrument_class",
            "company_name",
            "sector",
            "industry",
            "taxonomy_source",
            "taxonomy_version",
            "taxonomy_confidence",
            "taxonomy_reviewed_by",
            "taxonomy_reviewed_at",
        ):
            if not row[field]:
                issues.append(f"{prefix}: required field {field} is blank")

        if row["instrument_class"] and row["instrument_class"] not in TICKER_TAXONOMY_OVERLAY_ALLOWED_CLASSES:
            issues.append(f"{prefix}: instrument_class must be common_stock or adr")
        if row["taxonomy_confidence"] and row["taxonomy_confidence"] not in TAXONOMY_CONFIDENCE_VALUES:
            issues.append(f"{prefix}: taxonomy_confidence is invalid")
        if row["default_research_universe_candidate"] not in DEFAULT_RESEARCH_CANDIDATE_VALUES:
            issues.append(f"{prefix}: default_research_universe_candidate must be blank, true, or false")
        if row["taxonomy_source"] and not TAXONOMY_SOURCE_PATTERN.fullmatch(row["taxonomy_source"]):
            issues.append(f"{prefix}: taxonomy_source must be lowercase snake_case")
        if row["taxonomy_version"] and not TAXONOMY_VERSION_PATTERN.fullmatch(row["taxonomy_version"]):
            issues.append(f"{prefix}: taxonomy_version format is invalid")
        if row["taxonomy_reviewed_at"]:
            if not is_exact_utc_timestamp(row["taxonomy_reviewed_at"]):
                issues.append(f"{prefix}: taxonomy_reviewed_at must be YYYY-MM-DDTHH:MM:SSZ")

        listing_key = (row["norm_ticker"], row["norm_exchange"])
        if listing_key in rows_by_listing:
            issues.append(
                f"{prefix}: duplicate taxonomy overlay listing key {row['norm_ticker']}|{row['norm_exchange']}"
            )
        else:
            rows_by_listing[listing_key] = row

    fingerprint = _sha256_file(path)
    return {
        "overlay_path": str(path),
        "valid": not issues,
        "issue_count": len(issues),
        "issues": issues,
        "rows": rows,
        "rows_by_listing": rows_by_listing,
        "summary": {
            "row_count": len(rows),
            "listing_count": len(rows_by_listing),
            "overlay_fingerprint": fingerprint,
        },
    }


def load_ticker_taxonomy_overlay(*, overlay_path: str) -> dict[str, Any]:
    payload = validate_ticker_taxonomy_overlay(overlay_path=overlay_path)
    if not payload["valid"]:
        joined_issues = "; ".join(payload["issues"][:10])
        raise ValueError(f"taxonomy overlay is invalid: {joined_issues}")
    return payload


def normalize_ticker_taxonomy_exchange(value: str | None) -> str:
    if value is None:
        return ""
    normalized = re.sub(r"\s+", " ", str(value).strip()).upper()
    if not normalized:
        return ""
    return EXCHANGE_SYNONYMS.get(normalized, normalized)


def normalize_company_name_for_compare(value: str | None) -> str:
    if value is None:
        return ""
    normalized = re.sub(r"[^\w\s]", "", str(value).upper())
    tokens = [token for token in normalized.split() if token]
    while tokens and tokens[-1] in LEGAL_SUFFIX_TOKENS:
        tokens.pop()
    return " ".join(tokens)


def normalize_ticker_taxonomy_cik(value: str | None) -> str:
    if value is None:
        return ""
    normalized = str(value).strip()
    if not normalized:
        return ""
    if CIK_RE.fullmatch(normalized):
        return normalized.zfill(10)
    return normalized


def is_exact_utc_timestamp(value: str | None) -> bool:
    if value is None:
        return False
    normalized = str(value).strip()
    if not UTC_TIMESTAMP_RE.fullmatch(normalized):
        return False
    try:
        datetime.strptime(normalized, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return False
    return True


def _normalize_overlay_row(row: dict[str, str]) -> dict[str, str]:
    normalized = {column: str(row.get(column, "")).strip() for column in TICKER_TAXONOMY_OVERLAY_REQUIRED_COLUMNS}
    normalized["norm_ticker"] = normalized["norm_ticker"].upper()
    normalized["norm_exchange"] = normalize_ticker_taxonomy_exchange(normalized["norm_exchange"])
    normalized["instrument_class"] = normalized["instrument_class"].lower()
    normalized["cik"] = normalize_ticker_taxonomy_cik(normalized["cik"])
    normalized["taxonomy_source"] = normalized["taxonomy_source"].lower()
    normalized["taxonomy_confidence"] = normalized["taxonomy_confidence"].lower()
    normalized["default_research_universe_candidate"] = normalized["default_research_universe_candidate"].lower()
    return normalized


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


__all__ = [
    "TAXONOMY_CONFIDENCE_VALUES",
    "TICKER_TAXONOMY_OVERLAY_ALLOWED_CLASSES",
    "TICKER_TAXONOMY_OVERLAY_REQUIRED_COLUMNS",
    "load_ticker_taxonomy_overlay",
    "is_exact_utc_timestamp",
    "normalize_company_name_for_compare",
    "normalize_ticker_taxonomy_cik",
    "normalize_ticker_taxonomy_exchange",
    "validate_ticker_taxonomy_overlay",
]
