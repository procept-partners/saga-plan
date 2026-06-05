"""Working-day calendar math for flat WBS project plans."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Mapping

_DEFAULT_WORKING_DAYS: tuple[int, ...] = (0, 1, 2, 3, 4)


def _working_days(calendar: Mapping[str, Any] | None) -> set[int]:
    if not calendar:
        return set(_DEFAULT_WORKING_DAYS)
    raw = calendar.get("working_days")
    if not raw:
        return set(_DEFAULT_WORKING_DAYS)
    return {int(d) for d in raw}


def _holidays(calendar: Mapping[str, Any] | None) -> set[date]:
    if not calendar:
        return set()
    raw = calendar.get("holidays") or ()
    out: set[date] = set()
    for s in raw:
        try:
            out.add(date.fromisoformat(str(s)[:10]))
        except ValueError:
            continue
    return out


def is_working_day(
    d: date, *, calendar: Mapping[str, Any] | None = None,
) -> bool:
    """True iff ``d`` is a working day per ``calendar``."""
    return d.weekday() in _working_days(calendar) and d not in _holidays(calendar)


def next_working_day(
    d: date, *, calendar: Mapping[str, Any] | None = None,
) -> date:
    """Return ``d`` if it's a working day, else the next one forward."""
    working = _working_days(calendar)
    holidays = _holidays(calendar)
    cur = d
    while cur.weekday() not in working or cur in holidays:
        cur += timedelta(days=1)
    return cur


def add_workdays(
    start: date,
    n: int,
    *,
    calendar: Mapping[str, Any] | None = None,
) -> date:
    """Return the date that is ``n`` working days after ``start``."""
    if n <= 0:
        return start

    working = _working_days(calendar)
    holidays = _holidays(calendar)
    cur = start
    remaining = n
    while remaining > 0:
        cur += timedelta(days=1)
        if cur.weekday() in working and cur not in holidays:
            remaining -= 1
    return cur


def workdays_between(
    a: date,
    b: date,
    *,
    calendar: Mapping[str, Any] | None = None,
) -> int:
    """Count working days in the half-open interval ``(a, b]``."""
    if b == a:
        return 0
    if b < a:
        return -workdays_between(b, a, calendar=calendar)
    working = _working_days(calendar)
    holidays = _holidays(calendar)
    count = 0
    cur = a
    while cur < b:
        cur += timedelta(days=1)
        if cur.weekday() in working and cur not in holidays:
            count += 1
    return count


__all__ = [
    "add_workdays",
    "is_working_day",
    "next_working_day",
    "workdays_between",
]
