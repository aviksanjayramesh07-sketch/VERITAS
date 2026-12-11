from datetime import date
from app.core.efficiency import current_role_query


def test_current_role():
    assert current_role_query("Who is the current CEO of Microsoft as of 2026-12-11?", date(2026,12,11))


def test_exact_daily_value():
    assert not current_role_query("What was the CEO salary yesterday?")
    assert not current_role_query("What is revenue today?")


def test_historical_role():
    assert not current_role_query("Who was CEO as of 2020-01-01?", date(2026,12,11))
