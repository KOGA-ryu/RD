from app.market_data.ingest.load import load_valid_records, persist_rejected_records

# Legacy bridge note:
# keep this module shim-only while canonical ingest ownership lives in
# `app.market_data.ingest`.

__all__ = ["load_valid_records", "persist_rejected_records"]
