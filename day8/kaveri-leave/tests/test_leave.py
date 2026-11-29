from datetime import date

from leave import accrued_days, working_days

HOLIDAYS = {date(2026, 12, 25), date(2027, 1, 1)}


def test_a_full_week_is_five_days():
    assert working_days(date(2026, 12, 7), date(2026, 12, 11)) == 5


def test_one_day_off_is_one_day():
    assert working_days(date(2026, 12, 9), date(2026, 12, 9)) == 1


def test_weekends_and_holidays_are_not_counted():
    # Thursday 24 Dec to Monday 28 Dec: Christmas (Friday) and the weekend don't count
    assert working_days(date(2026, 12, 24), date(2026, 12, 28), HOLIDAYS) == 2


def test_accrued_days():
    assert accrued_days(12) == 21
    assert accrued_days(6) == 10.5
    assert accrued_days(1) == 1.5
    assert accrued_days(0) == 0
