from __future__ import annotations

import csv
import gzip
import importlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.stream_ticks_to_daily_bars import stream_ticks_to_daily_bars


def test_stream_ticks_to_daily_bars_writes_import_compatible_csvs(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                "A,\"12,37\",0,8,1,1762333200000000000,145.6,1,1762333200001000000,13,1,0,0\n"
                "A,\"12,37\",0,8,2,1762333201000000000,145.8,2,1762333201001000000,2,1,0,0\n"
                "A,\"12,37\",0,8,3,1762333202000000000,145.5,3,1762333202001000000,4,1,0,0\n"
                "MSFT,\"12,37\",0,8,4,1762333203000000000,500.0,4,1762333203001000000,1,1,0,0\n"
                "MSFT,\"12,37\",0,8,5,1762333204000000000,502.0,5,1762333204001000000,3,1,0,0\n"
            ).encode("utf-8")
        )
    )

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
    )

    assert summary == {
        "complete_marker_path": str(output_dir / "_COMPLETE"),
        "input_path": str(input_path),
        "manifest_path": str(output_dir / "manifest.json"),
        "market_hours_only": False,
        "output_dir": str(output_dir),
        "semantic_lane": "marketdate",
        "rows_read": 5,
        "rows_skipped": 0,
        "skip_reason_counts": {
            "malformed_row": 0,
            "market_session": 0,
            "ticker_allowlist": 0,
        },
        "symbols_written": 2,
        "daily_bar_rows_written": 2,
    }

    a_rows = list(csv.DictReader((output_dir / "A_bars.csv").open(encoding="utf-8", newline="")))
    msft_rows = list(csv.DictReader((output_dir / "MSFT_bars.csv").open(encoding="utf-8", newline="")))

    assert a_rows == [
        {
            "date": "2025-11-05",
            "open": "145.6",
            "high": "145.8",
            "low": "145.5",
            "close": "145.5",
            "volume": "19",
        }
    ]
    assert msft_rows == [
        {
            "date": "2025-11-05",
            "open": "500",
            "high": "502",
            "low": "500",
            "close": "502",
            "volume": "4",
        }
    ]
    manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["artifact_type"] == "staged_daily_bars"
    assert manifest["manifest_version"] == "v1"
    assert manifest["semantic_lane"] == "marketdate"
    assert manifest["filters"]["market_hours_only"] is False
    assert manifest["filters"]["ticker_allowlist_applied"] is False
    assert manifest["filters"]["session_filter"] == "none"
    assert manifest["filters"]["calendar"] is None
    assert manifest["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 0,
        "ticker_allowlist": 0,
    }
    assert manifest["completion_state"] == "complete"
    assert (output_dir / "_COMPLETE").exists()


def test_stream_ticks_to_daily_bars_can_filter_tickers(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    ticker_file = tmp_path / "tickers.txt"
    ticker_file.write_text("MSFT\n", encoding="utf-8")
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                "A,\"12,37\",0,8,1,1762333200000000000,145.6,1,1762333200001000000,13,1,0,0\n"
                "MSFT,\"12,37\",0,8,2,1762333201000000000,500.0,2,1762333201001000000,1,1,0,0\n"
            ).encode("utf-8")
        )
    )

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
        ticker_allowlist={"MSFT"},
    )

    assert summary["rows_read"] == 2
    assert summary["rows_skipped"] == 1
    assert summary["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 0,
        "ticker_allowlist": 1,
    }
    assert summary["symbols_written"] == 1
    manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["filters"]["ticker_allowlist_applied"] is True
    assert manifest["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 0,
        "ticker_allowlist": 1,
    }
    assert (output_dir / "MSFT_bars.csv").exists()
    assert not (output_dir / "A_bars.csv").exists()


def test_stream_ticks_to_daily_bars_buckets_by_market_date_not_utc_date(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                "A,\"12,37\",0,8,1,1762387140000000000,145.6,1,1762387140001000000,13,1,0,0\n"
                "A,\"12,37\",0,8,2,1762389000000000000,146.2,2,1762389000001000000,2,1,0,0\n"
            ).encode("utf-8")
        )
    )

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
    )

    assert summary["rows_read"] == 2
    assert summary["symbols_written"] == 1
    assert summary["daily_bar_rows_written"] == 1

    a_rows = list(csv.DictReader((output_dir / "A_bars.csv").open(encoding="utf-8", newline="")))
    assert a_rows == [
        {
            "date": "2025-11-05",
            "open": "145.6",
            "high": "146.2",
            "low": "145.6",
            "close": "146.2",
            "volume": "15",
        }
    ]


def test_stream_ticks_to_daily_bars_can_filter_to_market_hours_only(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                "A,\"12,37\",0,8,1,1762352940000000000,145.6,1,1762352940001000000,13,1,0,0\n"
                "A,\"12,37\",0,8,2,1762353000000000000,145.8,2,1762353000001000000,2,1,0,0\n"
                "A,\"12,37\",0,8,3,1762376400000000000,146.1,3,1762376400001000000,4,1,0,0\n"
                "A,\"12,37\",0,8,4,1762376460000000000,146.2,4,1762376460001000000,5,1,0,0\n"
            ).encode("utf-8")
        )
    )

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
        market_hours_only=True,
    )

    assert summary["rows_read"] == 4
    assert summary["rows_skipped"] == 2
    assert summary["market_hours_only"] is True
    assert summary["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 2,
        "ticker_allowlist": 0,
    }
    a_rows = list(csv.DictReader((output_dir / "A_bars.csv").open(encoding="utf-8", newline="")))
    assert a_rows == [
        {
            "date": "2025-11-05",
            "open": "145.8",
            "high": "146.1",
            "low": "145.8",
            "close": "146.1",
            "volume": "6",
        }
    ]
    manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["filters"]["market_hours_only"] is True
    assert manifest["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 2,
        "ticker_allowlist": 0,
    }


def test_staged_manifest_schema_is_locked(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                "A,\"12,37\",0,8,1,1762353000000000000,145.8,1,1762353000001000000,2,1,0,0\n"
            ).encode("utf-8")
        )
    )

    stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
        market_hours_only=True,
    )

    manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest.keys()) == {
        "artifact_type",
        "bucket_timezone",
        "completed_at",
        "completion_state",
        "daily_bar_rows_written",
        "filters",
        "input_path",
        "manifest_version",
        "output_dir",
        "rows_read",
        "rows_skipped",
        "skip_reason_counts",
        "semantic_lane",
        "symbols_written",
    }
    assert set(manifest["skip_reason_counts"].keys()) == {
        "malformed_row",
        "market_session",
        "ticker_allowlist",
    }
    assert set(manifest["filters"].keys()) == {
        "calendar",
        "early_market_close_time",
        "market_hours_only",
        "regular_market_close_time",
        "regular_market_open_time",
        "session_filter",
        "ticker_allowlist_applied",
        "ticker_allowlist_path",
    }


def test_stream_ticks_to_daily_bars_handles_dst_session_filtering(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    eastern = ZoneInfo("America/New_York")
    rows = [
        "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n",
    ]
    for index, local_dt in enumerate(
        [
            datetime(2024, 3, 11, 9, 29, tzinfo=eastern),
            datetime(2024, 3, 11, 9, 30, tzinfo=eastern),
            datetime(2024, 11, 4, 9, 29, tzinfo=eastern),
            datetime(2024, 11, 4, 9, 30, tzinfo=eastern),
        ],
        start=1,
    ):
        participant_timestamp = int(local_dt.timestamp() * 1_000_000_000)
        rows.append(
            f'A,"12,37",0,8,{index},{participant_timestamp},{145.0 + index},1,{participant_timestamp + 1000},1,1,0,0\n'
        )
    input_path.write_bytes(gzip.compress("".join(rows).encode("utf-8")))

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
        market_hours_only=True,
    )

    assert summary["rows_read"] == 4
    assert summary["rows_skipped"] == 2
    assert summary["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 2,
        "ticker_allowlist": 0,
    }
    a_rows = list(csv.DictReader((output_dir / "A_bars.csv").open(encoding="utf-8", newline="")))
    assert [row["date"] for row in a_rows] == ["2024-03-11", "2024-11-04"]


def test_stream_ticks_script_main_forwards_stage_options(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    script_module = importlib.import_module("scripts.stream_ticks_to_daily_bars")
    tick_file = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    ticker_file = tmp_path / "tickers.txt"
    ticker_file.write_text("A\n", encoding="utf-8")
    observed: dict[str, object] = {}

    def fake_load_ticker_allowlist(path: str | None) -> set[str]:
        observed["ticker_file"] = path
        return {"A"}

    def fake_stream_ticks_to_daily_bars(**kwargs: object) -> dict[str, object]:
        observed.update(kwargs)
        return {"ok": True}

    monkeypatch.setattr(script_module, "load_ticker_allowlist", fake_load_ticker_allowlist)
    monkeypatch.setattr(script_module, "stream_ticks_to_daily_bars", fake_stream_ticks_to_daily_bars)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "stream_ticks_to_daily_bars.py",
            str(tick_file),
            str(output_dir),
            "--ticker-file",
            str(ticker_file),
            "--semantic-lane",
            "marketdate",
            "--market-hours-only",
            "--engine",
            "duckdb",
        ],
    )

    script_module.main()

    assert observed == {
        "ticker_file": str(ticker_file),
        "input_path": str(tick_file),
        "output_dir": str(output_dir),
        "ticker_allowlist": {"A"},
        "semantic_lane": "marketdate",
        "market_hours_only": True,
        "engine": "duckdb",
    }
    assert json.loads(capsys.readouterr().out) == {"ok": True}


def test_stream_ticks_to_daily_bars_respects_early_close_days(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    eastern = ZoneInfo("America/New_York")
    rows = [
        "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n",
    ]
    for index, local_dt in enumerate(
        [
            datetime(2024, 11, 29, 12, 59, tzinfo=eastern),
            datetime(2024, 11, 29, 13, 1, tzinfo=eastern),
        ],
        start=1,
    ):
        participant_timestamp = int(local_dt.timestamp() * 1_000_000_000)
        rows.append(
            f'A,"12,37",0,8,{index},{participant_timestamp},{145.0 + index},1,{participant_timestamp + 1000},1,1,0,0\n'
        )
    input_path.write_bytes(gzip.compress("".join(rows).encode("utf-8")))

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
        market_hours_only=True,
    )

    assert summary["rows_read"] == 2
    assert summary["rows_skipped"] == 1
    assert summary["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 1,
        "ticker_allowlist": 0,
    }
    a_rows = list(csv.DictReader((output_dir / "A_bars.csv").open(encoding="utf-8", newline="")))
    assert a_rows == [
        {
            "date": "2024-11-29",
            "open": "146",
            "high": "146",
            "low": "146",
            "close": "146",
            "volume": "1",
        }
    ]


def test_stream_ticks_to_daily_bars_keeps_regular_close_boundary_exact(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    eastern = ZoneInfo("America/New_York")
    rows = [
        "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n",
    ]
    for index, local_dt in enumerate(
        [
            datetime(2024, 11, 5, 16, 0, 0, tzinfo=eastern),
            datetime(2024, 11, 5, 16, 0, 59, tzinfo=eastern),
        ],
        start=1,
    ):
        participant_timestamp = int(local_dt.timestamp() * 1_000_000_000)
        rows.append(
            f'A,"12,37",0,8,{index},{participant_timestamp},{145.0 + index},1,{participant_timestamp + 1000},1,1,0,0\n'
        )
    input_path.write_bytes(gzip.compress("".join(rows).encode("utf-8")))

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
        market_hours_only=True,
    )

    assert summary["rows_read"] == 2
    assert summary["rows_skipped"] == 1
    assert summary["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 1,
        "ticker_allowlist": 0,
    }
    a_rows = list(csv.DictReader((output_dir / "A_bars.csv").open(encoding="utf-8", newline="")))
    assert a_rows == [
        {
            "date": "2024-11-05",
            "open": "146",
            "high": "146",
            "low": "146",
            "close": "146",
            "volume": "1",
        }
    ]


def test_stream_ticks_to_daily_bars_keeps_early_close_boundary_exact(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    eastern = ZoneInfo("America/New_York")
    rows = [
        "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n",
    ]
    for index, local_dt in enumerate(
        [
            datetime(2024, 11, 29, 13, 0, 0, tzinfo=eastern),
            datetime(2024, 11, 29, 13, 0, 59, tzinfo=eastern),
        ],
        start=1,
    ):
        participant_timestamp = int(local_dt.timestamp() * 1_000_000_000)
        rows.append(
            f'A,"12,37",0,8,{index},{participant_timestamp},{145.0 + index},1,{participant_timestamp + 1000},1,1,0,0\n'
        )
    input_path.write_bytes(gzip.compress("".join(rows).encode("utf-8")))

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
        market_hours_only=True,
    )

    assert summary["rows_read"] == 2
    assert summary["rows_skipped"] == 1
    assert summary["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 1,
        "ticker_allowlist": 0,
    }
    a_rows = list(csv.DictReader((output_dir / "A_bars.csv").open(encoding="utf-8", newline="")))
    assert a_rows == [
        {
            "date": "2024-11-29",
            "open": "146",
            "high": "146",
            "low": "146",
            "close": "146",
            "volume": "1",
        }
    ]


def test_stream_ticks_to_daily_bars_skips_market_holiday_rows(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    eastern = ZoneInfo("America/New_York")
    participant_timestamp = int(datetime(2024, 12, 25, 10, 0, tzinfo=eastern).timestamp() * 1_000_000_000)
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                f'A,"12,37",0,8,1,{participant_timestamp},145.8,1,{participant_timestamp + 1000},2,1,0,0\n'
            ).encode("utf-8")
        )
    )

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
        market_hours_only=True,
    )

    assert summary["rows_read"] == 1
    assert summary["rows_skipped"] == 1
    assert summary["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 1,
        "ticker_allowlist": 0,
    }
    assert summary["symbols_written"] == 0
    assert not (output_dir / "A_bars.csv").exists()


def test_stream_ticks_to_daily_bars_handles_premarket_only_file(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    eastern = ZoneInfo("America/New_York")
    rows = [
        "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n",
    ]
    for index, local_dt in enumerate(
        [
            datetime(2024, 11, 5, 7, 0, tzinfo=eastern),
            datetime(2024, 11, 5, 8, 45, tzinfo=eastern),
        ],
        start=1,
    ):
        participant_timestamp = int(local_dt.timestamp() * 1_000_000_000)
        rows.append(
            f'A,"12,37",0,8,{index},{participant_timestamp},{145.0 + index},1,{participant_timestamp + 1000},1,1,0,0\n'
        )
    input_path.write_bytes(gzip.compress("".join(rows).encode("utf-8")))

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
        market_hours_only=True,
    )

    assert summary["rows_read"] == 2
    assert summary["rows_skipped"] == 2
    assert summary["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 2,
        "ticker_allowlist": 0,
    }
    assert summary["symbols_written"] == 0
    assert summary["daily_bar_rows_written"] == 0
    assert not (output_dir / "A_bars.csv").exists()


def test_stream_ticks_to_daily_bars_tracks_malformed_rows_separately(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_dir = tmp_path / "bars"
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                "A,\"12,37\",0,8,1,1762333200000000000,145.6,1,1762333200001000000,13,1,0,0\n"
                "A,\"12,37\",0,8,2,not-a-timestamp,145.8,2,1762333201001000000,2,1,0,0\n"
            ).encode("utf-8")
        )
    )

    summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(output_dir),
    )

    assert summary["rows_read"] == 2
    assert summary["rows_skipped"] == 1
    assert summary["skip_reason_counts"] == {
        "malformed_row": 1,
        "market_session": 0,
        "ticker_allowlist": 0,
    }
    manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["skip_reason_counts"] == {
        "malformed_row": 1,
        "market_session": 0,
        "ticker_allowlist": 0,
    }


def test_duckdb_tick_staging_matches_python_for_source_order_open_close(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                "A,\"12,37\",0,8,1,1762333202000000000,120.0,3,1762333202001000000,1,1,0,0\n"
                "A,\"12,37\",0,8,2,1762333200000000000,100.0,1,1762333200001000000,1,1,0,0\n"
                "A,\"12,37\",0,8,3,1762333201000000000,110.0,2,1762333201001000000,1,1,0,0\n"
            ).encode("utf-8")
        )
    )

    python_dir = tmp_path / "python"
    duckdb_dir = tmp_path / "duckdb"
    python_summary = stream_ticks_to_daily_bars(input_path=str(input_path), output_dir=str(python_dir))
    duckdb_summary = stream_ticks_to_daily_bars(input_path=str(input_path), output_dir=str(duckdb_dir), engine="duckdb")

    _assert_stage_outputs_match(
        python_summary=python_summary,
        python_dir=python_dir,
        duckdb_summary=duckdb_summary,
        duckdb_dir=duckdb_dir,
    )
    rows = list(csv.DictReader((duckdb_dir / "A_bars.csv").open(encoding="utf-8", newline="")))
    assert rows == [
        {
            "date": "2025-11-05",
            "open": "120",
            "high": "120",
            "low": "100",
            "close": "110",
            "volume": "3",
        }
    ]


def test_duckdb_tick_staging_preserves_malformed_before_allowlist_precedence(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    input_path.write_bytes(
        gzip.compress(
            (
                "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n"
                "A,\"12,37\",0,8,1,1762333200000000000,145.6,1,1762333200001000000,13,1,0,0\n"
                "B,\"12,37\",0,8,2,not-a-timestamp,145.8,2,1762333201001000000,2,1,0,0\n"
                "C,\"12,37\",0,8,3,1762333202000000000,145.5,3,1762333202001000000,4,1,0,0\n"
            ).encode("utf-8")
        )
    )

    python_dir = tmp_path / "python"
    duckdb_dir = tmp_path / "duckdb"
    python_summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(python_dir),
        ticker_allowlist={"A"},
    )
    duckdb_summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(duckdb_dir),
        ticker_allowlist={"A"},
        engine="duckdb",
    )

    _assert_stage_outputs_match(
        python_summary=python_summary,
        python_dir=python_dir,
        duckdb_summary=duckdb_summary,
        duckdb_dir=duckdb_dir,
    )
    assert duckdb_summary["skip_reason_counts"] == {
        "malformed_row": 1,
        "market_session": 0,
        "ticker_allowlist": 1,
    }


def test_duckdb_tick_staging_matches_python_for_market_session_boundaries(tmp_path: Path) -> None:
    input_path = tmp_path / "ticks.csv.gz"
    output_rows = [
        "ticker,conditions,correction,exchange,id,participant_timestamp,price,sequence_number,sip_timestamp,size,tape,trf_id,trf_timestamp\n",
    ]
    eastern = ZoneInfo("America/New_York")
    local_datetimes = [
        datetime(2024, 11, 5, 9, 29, tzinfo=eastern),
        datetime(2024, 11, 5, 9, 30, tzinfo=eastern),
        datetime(2024, 11, 5, 16, 0, 0, tzinfo=eastern),
        datetime(2024, 11, 5, 16, 0, 59, tzinfo=eastern),
        datetime(2024, 11, 29, 12, 59, tzinfo=eastern),
        datetime(2024, 11, 29, 13, 1, tzinfo=eastern),
        datetime(2024, 12, 25, 10, 0, tzinfo=eastern),
    ]
    for index, local_dt in enumerate(local_datetimes, start=1):
        participant_timestamp = int(local_dt.timestamp() * 1_000_000_000)
        output_rows.append(
            f'A,"12,37",0,8,{index},{participant_timestamp},{100 + index},1,{participant_timestamp + 1000},1,1,0,0\n'
        )
    input_path.write_bytes(gzip.compress("".join(output_rows).encode("utf-8")))

    python_dir = tmp_path / "python"
    duckdb_dir = tmp_path / "duckdb"
    python_summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(python_dir),
        market_hours_only=True,
    )
    duckdb_summary = stream_ticks_to_daily_bars(
        input_path=str(input_path),
        output_dir=str(duckdb_dir),
        market_hours_only=True,
        engine="duckdb",
    )

    _assert_stage_outputs_match(
        python_summary=python_summary,
        python_dir=python_dir,
        duckdb_summary=duckdb_summary,
        duckdb_dir=duckdb_dir,
    )
    assert duckdb_summary["skip_reason_counts"] == {
        "malformed_row": 0,
        "market_session": 4,
        "ticker_allowlist": 0,
    }


def _assert_stage_outputs_match(
    *,
    python_summary: dict[str, object],
    python_dir: Path,
    duckdb_summary: dict[str, object],
    duckdb_dir: Path,
) -> None:
    assert {
        key: value
        for key, value in python_summary.items()
        if key not in {"output_dir", "manifest_path", "complete_marker_path"}
    } == {
        key: value
        for key, value in duckdb_summary.items()
        if key not in {"output_dir", "manifest_path", "complete_marker_path"}
    }
    python_bar_files = sorted(path.name for path in python_dir.glob("*_bars.csv"))
    duckdb_bar_files = sorted(path.name for path in duckdb_dir.glob("*_bars.csv"))
    assert duckdb_bar_files == python_bar_files
    for file_name in python_bar_files:
        assert (duckdb_dir / file_name).read_text(encoding="utf-8") == (python_dir / file_name).read_text(encoding="utf-8")

    python_manifest = json.loads((python_dir / "manifest.json").read_text(encoding="utf-8"))
    duckdb_manifest = json.loads((duckdb_dir / "manifest.json").read_text(encoding="utf-8"))
    assert {
        key: value
        for key, value in python_manifest.items()
        if key not in {"output_dir", "completed_at"}
    } == {
        key: value
        for key, value in duckdb_manifest.items()
        if key not in {"output_dir", "completed_at"}
    }
