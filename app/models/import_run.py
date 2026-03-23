from __future__ import annotations

from dataclasses import dataclass

from app.market_data.ids import build_import_run_id


@dataclass
class ImportRun:
    import_batch_id: str
    source: str
    timeframe: str
    input_path: str
    status: str
    started_at: str
    completed_at: str | None
    failure_reason: str | None
    stage_failed: str | None
    files_discovered: int
    rows_parsed: int
    rows_valid: int
    rows_invalid: int
    rows_inserted: int
    rows_duplicates_skipped: int

    @property
    def import_run_id(self) -> str:
        return build_import_run_id(self.import_batch_id)
