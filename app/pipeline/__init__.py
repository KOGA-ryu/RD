# Legacy bridge note:
# keep this package shim-only while canonical ingest ownership lives in
# `app.market_data.ingest`.
from app.pipeline.discover import discover_csv_files
from app.pipeline.load import load_valid_records, persist_rejected_records
from app.pipeline.normalize import normalize_rows
from app.pipeline.parse import parse_csv_file
from app.pipeline.report import build_run_summary, print_run_summary
from app.pipeline.validate import validate_records

__all__ = [
    "build_run_summary",
    "discover_csv_files",
    "load_valid_records",
    "normalize_rows",
    "parse_csv_file",
    "persist_rejected_records",
    "print_run_summary",
    "validate_records",
]
