# Legacy bridge note:
# keep this module shim-only while canonical import ownership lives in
# `app.market_data.import_runner`.
from app.market_data.import_runner import run_import

__all__ = ["run_import"]
