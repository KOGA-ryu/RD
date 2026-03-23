from app.market_data.ingest.parse import parse_csv_file

# Legacy bridge note:
# keep this module shim-only while canonical ingest ownership lives in
# `app.market_data.ingest`.

__all__ = ["parse_csv_file"]
