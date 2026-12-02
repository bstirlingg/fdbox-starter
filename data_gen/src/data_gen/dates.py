"""Calendar helpers. All world dates are derived from config, never from the clock."""

from __future__ import annotations

import calendar
from datetime import date, timedelta


def parse_date(value: object) -> date:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value)
    raise TypeError(f"expected a date, got {type(value).__name__}")


def add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last))


def previous_month(day: date) -> date:
    return add_months(day.replace(day=1), -1)


def month_end(start: date) -> date:
    return add_months(start.replace(day=1), 1) - timedelta(days=1)


def period_days(start: date, end: date) -> int:
    if end < start:
        raise ValueError(f"period ends before it starts: {start} .. {end}")
    return (end - start).days + 1


def ymd(day: date) -> str:
    return f"{day:%Y%m%d}"


def parse_ymd(value: str) -> date:
    return date(int(value[0:4]), int(value[4:6]), int(value[6:8]))


def bill_month_starts(as_of: date, months: int) -> list[date]:
    """`months` month-starts ending the month before `as_of`."""
    first = add_months(as_of.replace(day=1), -months)
    return [add_months(first, index) for index in range(months)]
