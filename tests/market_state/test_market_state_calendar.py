from __future__ import annotations

import pandas as pd
import pytest

from app.market_state.calendar import DailyRegularSessionCalendarAdapter


def test_daily_regular_session_calendar_returns_utc_midnight_trading_day_keys() -> None:
    calendar = DailyRegularSessionCalendarAdapter()

    expected = calendar.expected_bars(
        start=pd.Timestamp("2026-01-16T19:15:00Z"),
        end=pd.Timestamp("2026-01-20T23:00:00Z"),
        freq="1D",
        session_basis="regular",
    )

    assert list(expected.astype(str)) == [
        "2026-01-16 00:00:00+00:00",
        "2026-01-20 00:00:00+00:00",
    ]


def test_daily_regular_session_calendar_rejects_unsupported_modes() -> None:
    calendar = DailyRegularSessionCalendarAdapter()

    with pytest.raises(ValueError, match="freq='1D'"):
        calendar.expected_bars(
            start=pd.Timestamp("2026-01-02T00:00:00Z"),
            end=pd.Timestamp("2026-01-02T00:00:00Z"),
            freq="1h",
            session_basis="regular",
        )

    with pytest.raises(ValueError, match="session_basis='regular'"):
        calendar.expected_bars(
            start=pd.Timestamp("2026-01-02T00:00:00Z"),
            end=pd.Timestamp("2026-01-02T00:00:00Z"),
            freq="1D",
            session_basis="all",
        )
