import calendar
from datetime import date, timedelta


def add_months(d: date, months: int) -> date:
    """Move a date by whole months. Jan 31 + 1 month = Feb 28 (or 29)."""
    index = d.year * 12 + (d.month - 1) + months
    year, month = divmod(index, 12)
    month += 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def days(n: int) -> timedelta:
    return timedelta(days=n)
