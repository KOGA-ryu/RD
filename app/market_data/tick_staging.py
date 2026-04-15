from __future__ import annotations

import csv
import gzip
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from pathlib import Path

from app.market_data.market_calendar import (
    EARLY_MARKET_CLOSE_TIME,
    MARKET_OPEN_TIME,
    MARKET_TIMEZONE,
    REGULAR_MARKET_CLOSE_TIME,
    is_trading_day,
    session_close_time,
)

STAGED_DAILY_BARS_MANIFEST_VERSION = "v1"
TICK_STAGING_ENGINE_PYTHON = "python"
TICK_STAGING_ENGINE_DUCKDB = "duckdb"
TICK_STAGING_ENGINES = (TICK_STAGING_ENGINE_PYTHON, TICK_STAGING_ENGINE_DUCKDB)


@dataclass
class DailyBar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float

    def update(self, *, price: float, size: float) -> None:
        self.high = max(self.high, price)
        self.low = min(self.low, price)
        self.close = price
        self.volume += size


@dataclass(frozen=True)
class _MinuteBucketResolution:
    trade_day: str
    session_state: str


def stream_ticks_to_daily_bars(
    *,
    input_path: str,
    output_dir: str,
    ticker_allowlist: set[str] | None = None,
    semantic_lane: str = "marketdate",
    market_hours_only: bool = False,
    engine: str = TICK_STAGING_ENGINE_PYTHON,
) -> dict[str, object]:
    source_path = Path(input_path)
    destination_dir = Path(output_dir)
    destination_dir.mkdir(parents=True, exist_ok=True)

    if engine not in TICK_STAGING_ENGINES:
        raise ValueError(f"unsupported tick staging engine: {engine}")

    if engine == TICK_STAGING_ENGINE_DUCKDB:
        bars_by_ticker, counters = _build_daily_bars_with_duckdb(
            source_path=source_path,
            ticker_allowlist=ticker_allowlist,
            market_hours_only=market_hours_only,
        )
    else:
        bars_by_ticker, counters = _build_daily_bars_with_python(
            source_path=source_path,
            ticker_allowlist=ticker_allowlist,
            market_hours_only=market_hours_only,
        )

    return _write_staged_daily_bars(
        source_path=source_path,
        destination_dir=destination_dir,
        bars_by_ticker=bars_by_ticker,
        counters=counters,
        semantic_lane=semantic_lane,
        ticker_allowlist=ticker_allowlist,
        market_hours_only=market_hours_only,
    )


def _build_daily_bars_with_python(
    *,
    source_path: Path,
    ticker_allowlist: set[str] | None,
    market_hours_only: bool,
) -> tuple[dict[str, dict[str, DailyBar]], dict[str, object]]:
    bars_by_ticker: dict[str, dict[str, DailyBar]] = {}
    minute_cache: dict[int, _MinuteBucketResolution] = {}
    rows_read = 0
    skip_reason_counts = _empty_skip_reason_counts()

    with gzip.open(source_path, "rt", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        _validate_header(reader.fieldnames)
        for raw_row in reader:
            rows_read += 1
            try:
                ticker = raw_row["ticker"].upper()
                participant_timestamp_ns = int(raw_row["participant_timestamp"])
                trade_day, in_market_session = _resolve_trade_day_and_session(
                    participant_timestamp_ns=participant_timestamp_ns,
                    market_hours_only=market_hours_only,
                    minute_cache=minute_cache,
                )
                price = float(raw_row["price"])
                size = float(raw_row["size"])
            except (KeyError, TypeError, ValueError):
                _record_skip(skip_reason_counts, "malformed_row")
                continue

            if ticker_allowlist is not None and ticker not in ticker_allowlist:
                _record_skip(skip_reason_counts, "ticker_allowlist")
                continue

            if market_hours_only and not in_market_session:
                _record_skip(skip_reason_counts, "market_session")
                continue

            ticker_bars = bars_by_ticker.setdefault(ticker, {})
            bar = ticker_bars.get(trade_day)
            if bar is None:
                ticker_bars[trade_day] = DailyBar(
                    date=trade_day,
                    open=price,
                    high=price,
                    low=price,
                    close=price,
                    volume=size,
                )
            else:
                bar.update(price=price, size=size)

    return (
        bars_by_ticker,
        {
            "rows_read": rows_read,
            "skip_reason_counts": skip_reason_counts,
        },
    )


def _build_daily_bars_with_duckdb(
    *,
    source_path: Path,
    ticker_allowlist: set[str] | None,
    market_hours_only: bool,
) -> tuple[dict[str, dict[str, DailyBar]], dict[str, object]]:
    try:
        import duckdb
    except Exception as exc:  # pragma: no cover - exercised when dependency is absent
        raise RuntimeError("duckdb tick staging engine requires duckdb") from exc

    escaped_path = _duckdb_escape_path(source_path)
    with duckdb.connect(database=":memory:") as conn:
        _configure_duckdb_for_source_order(conn)
        _validate_header(_duckdb_header_fields(conn, escaped_path))
        _create_duckdb_ticker_allowlist(conn, ticker_allowlist)
        if market_hours_only:
            _create_duckdb_raw_ticks(conn, escaped_path)
            _create_duckdb_parsed_ticks(conn)
            _create_duckdb_session_boundaries(conn, market_hours_only=market_hours_only)
            _create_duckdb_classified_ticks_from_parsed(
                conn,
                allowlist_enabled=ticker_allowlist is not None,
                market_hours_only=market_hours_only,
            )
        else:
            _create_duckdb_classified_ticks_direct(
                conn,
                escaped_path=escaped_path,
                allowlist_enabled=ticker_allowlist is not None,
            )

        rows_read = int(conn.execute("SELECT COUNT(*) FROM classified_ticks").fetchone()[0])
        skip_reason_counts = dict(_empty_skip_reason_counts())
        for reason, count in conn.execute(
            """
            SELECT skip_reason, COUNT(*) AS row_count
            FROM classified_ticks
            WHERE skip_reason IS NOT NULL
            GROUP BY skip_reason
            """
        ).fetchall():
            skip_reason_counts[str(reason)] = int(count)

        bars_by_ticker: dict[str, dict[str, DailyBar]] = {}
        for ticker, trade_day, open_price, high_price, low_price, close_price, volume in conn.execute(
            """
            SELECT
                ticker,
                trade_day,
                arg_min(price, source_row_number) AS open,
                max(price) AS high,
                min(price) AS low,
                arg_max(price, source_row_number) AS close,
                sum(size) AS volume
            FROM classified_ticks
            WHERE skip_reason IS NULL
            GROUP BY ticker, trade_day
            ORDER BY ticker, trade_day
            """
        ).fetchall():
            bars_by_ticker.setdefault(str(ticker), {})[str(trade_day)] = DailyBar(
                date=str(trade_day),
                open=float(open_price),
                high=float(high_price),
                low=float(low_price),
                close=float(close_price),
                volume=float(volume),
            )

    return (
        bars_by_ticker,
        {
            "rows_read": rows_read,
            "skip_reason_counts": skip_reason_counts,
        },
    )


def _write_staged_daily_bars(
    *,
    source_path: Path,
    destination_dir: Path,
    bars_by_ticker: dict[str, dict[str, DailyBar]],
    counters: dict[str, object],
    semantic_lane: str,
    ticker_allowlist: set[str] | None,
    market_hours_only: bool,
) -> dict[str, object]:
    rows_written = 0
    symbols_written = 0
    for ticker in sorted(bars_by_ticker):
        output_path = destination_dir / f"{ticker}_bars.csv"
        ticker_bars = bars_by_ticker[ticker]
        with output_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["date", "open", "high", "low", "close", "volume"])
            for trade_day in sorted(ticker_bars):
                bar = ticker_bars[trade_day]
                writer.writerow(
                    [
                        bar.date,
                        _format_number(bar.open),
                        _format_number(bar.high),
                        _format_number(bar.low),
                        _format_number(bar.close),
                        _format_number(bar.volume),
                    ]
                )
                rows_written += 1
        symbols_written += 1

    rows_read = int(counters["rows_read"])
    skip_reason_counts = {
        **_empty_skip_reason_counts(),
        **{str(reason): int(count) for reason, count in dict(counters["skip_reason_counts"]).items()},
    }
    rows_skipped = sum(skip_reason_counts.values())

    manifest = {
        "artifact_type": "staged_daily_bars",
        "manifest_version": STAGED_DAILY_BARS_MANIFEST_VERSION,
        "semantic_lane": semantic_lane,
        "input_path": str(source_path),
        "output_dir": str(destination_dir),
        "rows_read": rows_read,
        "rows_skipped": rows_skipped,
        "skip_reason_counts": dict(skip_reason_counts),
        "symbols_written": symbols_written,
        "daily_bar_rows_written": rows_written,
        "bucket_timezone": "America/New_York",
        "filters": {
            "ticker_allowlist_path": None,
            "ticker_allowlist_applied": ticker_allowlist is not None,
            "market_hours_only": market_hours_only,
            "session_filter": "nyse_session_v1" if market_hours_only else "none",
            "calendar": "XNYS_v1" if market_hours_only else None,
            "regular_market_open_time": "09:30:00",
            "regular_market_close_time": "16:00:00",
            "early_market_close_time": "13:00:00",
        },
        "completion_state": "complete",
        "completed_at": _utc_now(),
    }
    manifest_path = destination_dir / "manifest.json"
    complete_marker_path = destination_dir / "_COMPLETE"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    complete_marker_path.write_text(manifest["completed_at"] + "\n", encoding="utf-8")

    return {
        "input_path": str(source_path),
        "output_dir": str(destination_dir),
        "semantic_lane": semantic_lane,
        "market_hours_only": market_hours_only,
        "rows_read": rows_read,
        "rows_skipped": rows_skipped,
        "skip_reason_counts": dict(skip_reason_counts),
        "symbols_written": symbols_written,
        "daily_bar_rows_written": rows_written,
        "manifest_path": str(manifest_path),
        "complete_marker_path": str(complete_marker_path),
    }


def _duckdb_escape_path(path: Path) -> str:
    return str(path.expanduser().resolve()).replace("'", "''")


def _duckdb_tick_scan_sql(escaped_path: str) -> str:
    return (
        f"read_csv_auto('{escaped_path}', "
        "compression='gzip', all_varchar=true, parallel=false)"
    )


def _configure_duckdb_for_source_order(conn) -> None:
    conn.execute("SET preserve_insertion_order=true")
    conn.execute("SET threads=1")
    preserve_insertion_order = conn.execute("SELECT current_setting('preserve_insertion_order')").fetchone()[0]
    if preserve_insertion_order is not True:
        raise RuntimeError("duckdb source-order staging requires preserve_insertion_order=true")


def _duckdb_header_fields(conn, escaped_path: str) -> list[str]:
    conn.execute(f"SELECT * FROM {_duckdb_tick_scan_sql(escaped_path)} LIMIT 0")
    return [str(column[0]) for column in conn.description]


def _create_duckdb_raw_ticks(conn, escaped_path: str) -> None:
    conn.execute(
        f"""
        CREATE TEMP TABLE raw_ticks AS
        SELECT
            row_number() OVER () AS source_row_number,
            ticker,
            participant_timestamp,
            price,
            size
        FROM {_duckdb_tick_scan_sql(escaped_path)}
        """
    )


def _create_duckdb_parsed_ticks(conn) -> None:
    conn.execute(
        """
        CREATE TEMP TABLE parsed_ticks AS
        SELECT
            source_row_number,
            upper(coalesce(ticker, '')) AS ticker,
            try_cast(participant_timestamp AS BIGINT) AS participant_timestamp_ns,
            try_cast(price AS DOUBLE) AS price,
            try_cast(size AS DOUBLE) AS size,
            (
                try_cast(participant_timestamp AS BIGINT) IS NULL
                OR try_cast(price AS DOUBLE) IS NULL
                OR try_cast(size AS DOUBLE) IS NULL
            ) AS malformed_row,
            CASE
                WHEN try_cast(participant_timestamp AS BIGINT) IS NULL THEN NULL
                ELSE CAST(
                    CAST(
                        ((make_timestamp_ns(try_cast(participant_timestamp AS BIGINT)) AT TIME ZONE 'UTC')
                        AT TIME ZONE 'America/New_York') AS DATE
                    ) AS VARCHAR
                )
            END AS trade_day
        FROM raw_ticks
        """
    )


def _create_duckdb_ticker_allowlist(conn, ticker_allowlist: set[str] | None) -> None:
    conn.execute("CREATE TEMP TABLE ticker_allowlist(ticker VARCHAR)")
    if ticker_allowlist:
        conn.executemany(
            "INSERT INTO ticker_allowlist VALUES (?)",
            [(ticker.upper(),) for ticker in sorted(ticker_allowlist)],
        )


def _create_duckdb_session_boundaries(conn, *, market_hours_only: bool) -> None:
    conn.execute("CREATE TEMP TABLE session_boundaries(trade_day VARCHAR, open_ns BIGINT, close_ns BIGINT)")
    if not market_hours_only:
        return
    trade_days = [
        str(row[0])
        for row in conn.execute(
            """
            SELECT DISTINCT trade_day
            FROM parsed_ticks
            WHERE malformed_row = false
            ORDER BY trade_day
            """
        ).fetchall()
        if row[0] is not None
    ]
    boundaries = []
    for trade_day_text in trade_days:
        trade_day = date.fromisoformat(trade_day_text)
        if not is_trading_day(trade_day):
            continue
        boundaries.append(
            (
                trade_day_text,
                _market_datetime_to_utc_ns(trade_day=trade_day, market_time=MARKET_OPEN_TIME),
                _market_datetime_to_utc_ns(trade_day=trade_day, market_time=session_close_time(trade_day)),
            )
        )
    if boundaries:
        conn.executemany("INSERT INTO session_boundaries VALUES (?, ?, ?)", boundaries)


def _create_duckdb_classified_ticks_direct(conn, *, escaped_path: str, allowlist_enabled: bool) -> None:
    allowlist_missing_sql = "allowlist.ticker IS NULL" if allowlist_enabled else "false"
    conn.execute(
        f"""
        CREATE TEMP TABLE classified_ticks AS
        WITH raw_ticks AS (
            SELECT
                row_number() OVER () AS source_row_number,
                ticker,
                participant_timestamp,
                price,
                size
            FROM {_duckdb_tick_scan_sql(escaped_path)}
        ),
        parsed_ticks AS (
            SELECT
                source_row_number,
                upper(coalesce(ticker, '')) AS ticker,
                try_cast(participant_timestamp AS BIGINT) AS participant_timestamp_ns,
                try_cast(price AS DOUBLE) AS price,
                try_cast(size AS DOUBLE) AS size,
                (
                    try_cast(participant_timestamp AS BIGINT) IS NULL
                    OR try_cast(price AS DOUBLE) IS NULL
                    OR try_cast(size AS DOUBLE) IS NULL
                ) AS malformed_row,
                CASE
                    WHEN try_cast(participant_timestamp AS BIGINT) IS NULL THEN NULL
                    ELSE CAST(
                        CAST(
                            ((make_timestamp_ns(try_cast(participant_timestamp AS BIGINT)) AT TIME ZONE 'UTC')
                            AT TIME ZONE 'America/New_York') AS DATE
                        ) AS VARCHAR
                    )
                END AS trade_day
            FROM raw_ticks
        )
        SELECT
            parsed_ticks.source_row_number,
            parsed_ticks.ticker,
            parsed_ticks.participant_timestamp_ns,
            parsed_ticks.price,
            parsed_ticks.size,
            parsed_ticks.trade_day,
            CASE
                WHEN parsed_ticks.malformed_row THEN 'malformed_row'
                WHEN {allowlist_missing_sql} THEN 'ticker_allowlist'
                ELSE NULL
            END AS skip_reason
        FROM parsed_ticks
        LEFT JOIN ticker_allowlist AS allowlist
            ON parsed_ticks.ticker = allowlist.ticker
        """
    )


def _create_duckdb_classified_ticks_from_parsed(conn, *, allowlist_enabled: bool, market_hours_only: bool) -> None:
    allowlist_missing_sql = "allowlist.ticker IS NULL" if allowlist_enabled else "false"
    session_missing_sql = (
        """
        (
            sessions.trade_day IS NULL
            OR parsed_ticks.participant_timestamp_ns < sessions.open_ns
            OR parsed_ticks.participant_timestamp_ns > sessions.close_ns
        )
        """
        if market_hours_only
        else "false"
    )
    conn.execute(
        f"""
        CREATE TEMP TABLE classified_ticks AS
        SELECT
            parsed_ticks.source_row_number,
            parsed_ticks.ticker,
            parsed_ticks.participant_timestamp_ns,
            parsed_ticks.price,
            parsed_ticks.size,
            parsed_ticks.trade_day,
            CASE
                WHEN parsed_ticks.malformed_row THEN 'malformed_row'
                WHEN {allowlist_missing_sql} THEN 'ticker_allowlist'
                WHEN {session_missing_sql} THEN 'market_session'
                ELSE NULL
            END AS skip_reason
        FROM parsed_ticks
        LEFT JOIN ticker_allowlist AS allowlist
            ON parsed_ticks.ticker = allowlist.ticker
        LEFT JOIN session_boundaries AS sessions
            ON parsed_ticks.trade_day = sessions.trade_day
        """
    )


def _market_datetime_to_utc_ns(*, trade_day: date, market_time: time) -> int:
    market_dt = datetime.combine(trade_day, market_time, tzinfo=MARKET_TIMEZONE)
    return int(market_dt.astimezone(UTC).timestamp() * 1_000_000_000)


def _validate_header(fieldnames: list[str] | None) -> None:
    required_fields = {
        "ticker",
        "participant_timestamp",
        "price",
        "size",
    }
    if fieldnames is None:
        raise ValueError("input file is missing a CSV header")
    missing = sorted(required_fields.difference(fieldnames))
    if missing:
        raise ValueError(f"input file is missing required columns: {', '.join(missing)}")


def _participant_timestamp_to_market_datetime(raw_value: str) -> datetime:
    timestamp = int(raw_value) / 1_000_000_000
    return _utc_seconds_to_market_datetime(timestamp)


def _utc_seconds_to_market_datetime(timestamp: float) -> datetime:
    utc_dt = datetime.fromtimestamp(timestamp, tz=UTC)
    return utc_dt.astimezone(MARKET_TIMEZONE)


def _is_within_market_session(market_dt: datetime) -> bool:
    trade_date = market_dt.date()
    if not is_trading_day(trade_date):
        return False
    market_time = market_dt.timetz().replace(tzinfo=None)
    return MARKET_OPEN_TIME <= market_time <= session_close_time(trade_date)


def _resolve_trade_day_and_session(
    *,
    participant_timestamp_ns: int,
    market_hours_only: bool,
    minute_cache: dict[int, _MinuteBucketResolution],
) -> tuple[str, bool]:
    minute_bucket = participant_timestamp_ns // 60_000_000_000
    resolution = minute_cache.get(minute_bucket)
    if resolution is None:
        resolution = _resolve_minute_bucket(minute_bucket)
        minute_cache[minute_bucket] = resolution

    if not market_hours_only:
        return resolution.trade_day, True
    if resolution.session_state == "in":
        return resolution.trade_day, True
    if resolution.session_state == "out":
        return resolution.trade_day, False
    return resolution.trade_day, _is_timestamp_within_market_session(participant_timestamp_ns)


def _resolve_minute_bucket(minute_bucket: int) -> _MinuteBucketResolution:
    market_dt = _utc_seconds_to_market_datetime(minute_bucket * 60)
    trade_date = market_dt.date()
    session_state = _minute_bucket_session_state(trade_date, market_dt.timetz().replace(tzinfo=None))
    return _MinuteBucketResolution(
        trade_day=trade_date.isoformat(),
        session_state=session_state,
    )


def _minute_bucket_session_state(trade_date: datetime.date, market_time: time) -> str:
    if not is_trading_day(trade_date):
        return "out"

    close_time = session_close_time(trade_date)
    bucket_start = market_time.replace(second=0, microsecond=0)
    bucket_end = market_time.replace(second=59, microsecond=999999)
    if bucket_end < MARKET_OPEN_TIME or bucket_start > close_time:
        return "out"
    if bucket_start >= MARKET_OPEN_TIME and bucket_end <= close_time:
        return "in"
    return "boundary"


def _is_timestamp_within_market_session(participant_timestamp_ns: int) -> bool:
    timestamp = participant_timestamp_ns / 1_000_000_000
    return _is_within_market_session(_utc_seconds_to_market_datetime(timestamp))


def _format_number(value: float) -> str:
    return format(value, ".15g")


def _empty_skip_reason_counts() -> dict[str, int]:
    return {
        "malformed_row": 0,
        "market_session": 0,
        "ticker_allowlist": 0,
    }


def _record_skip(skip_reason_counts: dict[str, int], reason: str) -> None:
    skip_reason_counts[reason] += 1


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_ticker_allowlist(path: str | None) -> set[str] | None:
    if path is None:
        return None
    tickers = {
        line.strip().upper()
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    return tickers or None

__all__ = [
    "DailyBar",
    "load_ticker_allowlist",
    "stream_ticks_to_daily_bars",
    "STAGED_DAILY_BARS_MANIFEST_VERSION",
    "TICK_STAGING_ENGINE_DUCKDB",
    "TICK_STAGING_ENGINE_PYTHON",
    "TICK_STAGING_ENGINES",
]
