from app.market_data.ingest.report import build_run_summary, print_run_summary

# Legacy bridge note:
# keep this module shim-only while canonical ingest ownership lives in
# `app.market_data.ingest`.

__all__ = ["build_run_summary", "print_run_summary"]
