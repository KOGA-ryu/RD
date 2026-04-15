from __future__ import annotations

import gzip
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.backtesting import run_tick_file_backtest_pipeline


def test_tick_file_backtest_pipeline_stages_ticks_and_runs_simulation(tmp_path: Path) -> None:
    tick_file_path = tmp_path / "ticks.csv.gz"
    staging_dir = tmp_path / "staged"
    db_path = tmp_path / "stock_data.sqlite3"

    header = (
        "ticker,conditions,correction,exchange,id,participant_timestamp,price,"
        "sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
    )
    start = datetime(2024, 1, 1, 14, 30, tzinfo=UTC)
    rows = [header]
    for day_index in range(12):
        trade_ts = start + timedelta(days=day_index)
        participant_timestamp = int(trade_ts.timestamp() * 1_000_000_000)
        price = 100 + day_index
        rows.append(
            "A,\"12,37\",0,8,{id},{participant_timestamp},{price},1,{sip_timestamp},10,1,0,0\n".format(
                id=day_index + 1,
                participant_timestamp=participant_timestamp,
                price=f"{price:.1f}",
                sip_timestamp=participant_timestamp + 1_000,
            )
        )
    tick_file_path.write_bytes(gzip.compress("".join(rows).encode("utf-8")))

    result = run_tick_file_backtest_pipeline(
        tick_file_path=str(tick_file_path),
        staging_dir=str(staging_dir),
        db_path=str(db_path),
        schema_path="app/db/schema.sql",
        import_batch_id="tick-backtest-001",
    )

    assert result["staging"] == {
        "complete_marker_path": str(staging_dir / "_COMPLETE"),
        "manifest_path": str(staging_dir / "manifest.json"),
        "input_path": str(tick_file_path),
        "market_hours_only": False,
        "output_dir": str(staging_dir),
        "semantic_lane": "marketdate",
        "rows_read": 12,
        "rows_skipped": 0,
        "skip_reason_counts": {
            "malformed_row": 0,
            "market_session": 0,
            "ticker_allowlist": 0,
        },
        "symbols_written": 1,
        "daily_bar_rows_written": 12,
    }
    assert result["pipeline"]["import_batch_id"] == "tick-backtest-001"
    assert result["pipeline"]["import_counts"]["rows_inserted"] == 12
    assert result["pipeline"]["simulation_run"]["simulation_run_id"].startswith("srun_")
    assert result["pipeline"]["simulation_metrics"]["ending_equity"] > 10000.0
