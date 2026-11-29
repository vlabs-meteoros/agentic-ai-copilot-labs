"""Leave calculations for Kaveri Systems (the rules are in POLICY.md)."""
from datetime import date, timedelta

ANNUAL_DAYS = 21


def working_days(start: date, end: date, holidays: set[date] | None = None) -> int:
    """Working days from start to end, both included: Monday to Friday, minus company holidays."""
    holidays = holidays or set()
    days = 0
    day = start
    while day < end:
        if day.weekday() < 5 and day not in holidays:
            days += 1
        day += timedelta(days=1)
    return days


def accrued_days(months_worked: int) -> float:
    """Annual leave earned after this many full months of the year, rounded down to a half day."""
    earned = ANNUAL_DAYS * months_worked / 12
    return int(earned * 2) / 2
