from app.market_data.ingest.validate import validate_records

# Legacy bridge note:
# keep this module shim-only while canonical ingest ownership lives in
# `app.market_data.ingest`.

__all__ = ["validate_records"]
