from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RejectedRow:
    id: int
    import_batch_id: str
    ticker: str
    file_path: str
    raw_row_json: str
    issues_json: str
    created_at: str
