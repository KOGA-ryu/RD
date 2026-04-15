from __future__ import annotations

from datetime import timedelta

import pandas as pd

from app.market_data.market_calendar import is_trading_day


class DailyRegularSessionCalendarAdapter:
    """Daily regular-session adapter over the repo's current market calendar."""

    def expected_bars(
        self,
        *,
        start: pd.Timestamp,
        end: pd.Timestamp,
        freq: str,
        session_basis: str,
        asset: str | None = None,
    ) -> pd.DatetimeIndex:
        del asset
        if freq != "1D":
            raise ValueError("DailyRegularSessionCalendarAdapter supports only freq='1D'")
        if session_basis != "regular":
            raise ValueError("DailyRegularSessionCalendarAdapter supports only session_basis='regular'")

        start_ts = pd.Timestamp(start)
        end_ts = pd.Timestamp(end)
        start_ts = start_ts.tz_localize("UTC") if start_ts.tzinfo is None else start_ts.tz_convert("UTC")
        end_ts = end_ts.tz_localize("UTC") if end_ts.tzinfo is None else end_ts.tz_convert("UTC")
        if end_ts < start_ts:
            return pd.DatetimeIndex([], tz="UTC")

        current = start_ts.date()
        end_date = end_ts.date()
        timestamps: list[pd.Timestamp] = []
        while current <= end_date:
            if is_trading_day(current):
                timestamps.append(pd.Timestamp(current).tz_localize("UTC"))
            current += timedelta(days=1)
        return pd.DatetimeIndex(timestamps, tz="UTC")


__all__ = ["DailyRegularSessionCalendarAdapter"]
