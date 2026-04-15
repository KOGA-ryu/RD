from __future__ import annotations

from datetime import datetime

from app.market_state._common import require_timezone_aware


def missing_bar_rate(*, expected_bars: int, observed_bars: int) -> float:
    if expected_bars <= 0:
        raise ValueError("expected_bars must be positive")
    if observed_bars < 0:
        raise ValueError("observed_bars must be nonnegative")
    if observed_bars > expected_bars:
        raise ValueError("observed_bars cannot exceed expected_bars")
    return 1.0 - (observed_bars / expected_bars)


def stale_data_age_seconds(*, now: datetime, last_seen_timestamp: datetime) -> float:
    require_timezone_aware(now, name="now")
    require_timezone_aware(last_seen_timestamp, name="last_seen_timestamp")
    age = (now - last_seen_timestamp).total_seconds()
    if age < 0.0:
        raise ValueError("last_seen_timestamp cannot be after now")
    return float(age)


__all__ = ["missing_bar_rate", "stale_data_age_seconds"]
