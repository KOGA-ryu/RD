from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


MARKET_TIMEZONE = ZoneInfo("America/New_York")
MARKET_OPEN_TIME = time(9, 30)
REGULAR_MARKET_CLOSE_TIME = time(16, 0)
EARLY_MARKET_CLOSE_TIME = time(13, 0)


def market_today(now: datetime | None = None) -> date:
    current = datetime.now(MARKET_TIMEZONE) if now is None else now.astimezone(MARKET_TIMEZONE)
    return current.date()


def list_recent_trading_days(
    count: int,
    *,
    exclusive_end_date: date | None = None,
) -> list[date]:
    if count <= 0:
        return []

    current = (exclusive_end_date or market_today()) - timedelta(days=1)
    trading_days: list[date] = []
    while len(trading_days) < count:
        if is_trading_day(current):
            trading_days.append(current)
        current -= timedelta(days=1)
    trading_days.reverse()
    return trading_days


def is_trading_day(trade_date: date) -> bool:
    if trade_date.weekday() >= 5:
        return False
    return trade_date not in _nyse_holidays(trade_date.year)


def session_close_time(trade_date: date) -> time:
    if trade_date in _nyse_early_closes(trade_date.year):
        return EARLY_MARKET_CLOSE_TIME
    return REGULAR_MARKET_CLOSE_TIME


def _nyse_holidays(year: int) -> set[date]:
    return {
        _observed_date(date(year, 1, 1)),
        _nth_weekday_of_month(year, 1, 0, 3),
        _nth_weekday_of_month(year, 2, 0, 3),
        _good_friday(year),
        _last_weekday_of_month(year, 5, 0),
        _observed_date(date(year, 6, 19)),
        _observed_date(date(year, 7, 4)),
        _nth_weekday_of_month(year, 9, 0, 1),
        _nth_weekday_of_month(year, 11, 3, 4),
        _observed_date(date(year, 12, 25)),
    }


def _nyse_early_closes(year: int) -> set[date]:
    early_closes: set[date] = set()

    christmas_eve = date(year, 12, 24)
    if christmas_eve.weekday() < 5 and christmas_eve not in _nyse_holidays(year):
        early_closes.add(christmas_eve)

    july_3 = date(year, 7, 3)
    if july_3.weekday() < 5 and july_3 not in _nyse_holidays(year):
        early_closes.add(july_3)

    early_closes.add(_nth_weekday_of_month(year, 11, 3, 4) + timedelta(days=1))
    return early_closes


def _observed_date(actual_date: date) -> date:
    if actual_date.weekday() == 5:
        return actual_date - timedelta(days=1)
    if actual_date.weekday() == 6:
        return actual_date + timedelta(days=1)
    return actual_date


def _nth_weekday_of_month(year: int, month: int, weekday: int, occurrence: int) -> date:
    current = date(year, month, 1)
    while current.weekday() != weekday:
        current += timedelta(days=1)
    current += timedelta(days=7 * (occurrence - 1))
    return current


def _last_weekday_of_month(year: int, month: int, weekday: int) -> date:
    if month == 12:
        current = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        current = date(year, month + 1, 1) - timedelta(days=1)
    while current.weekday() != weekday:
        current -= timedelta(days=1)
    return current


def _good_friday(year: int) -> date:
    return _easter_sunday(year) - timedelta(days=2)


def _easter_sunday(year: int) -> date:
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


__all__ = [
    "EARLY_MARKET_CLOSE_TIME",
    "MARKET_OPEN_TIME",
    "MARKET_TIMEZONE",
    "REGULAR_MARKET_CLOSE_TIME",
    "is_trading_day",
    "list_recent_trading_days",
    "market_today",
    "session_close_time",
]
