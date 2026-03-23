from app.market_data.ingest.discover import discover_csv_files

# Legacy bridge note:
# keep this module shim-only while canonical ingest ownership lives in
# `app.market_data.ingest`.

__all__ = ["discover_csv_files"]
