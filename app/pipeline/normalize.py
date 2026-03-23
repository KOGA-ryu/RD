from app.market_data.ingest.normalize import normalize_rows

# Legacy bridge note:
# keep this module shim-only while canonical ingest ownership lives in
# `app.market_data.ingest`.

__all__ = ["normalize_rows"]
