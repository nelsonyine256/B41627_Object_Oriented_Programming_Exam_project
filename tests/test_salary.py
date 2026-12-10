import pytest

from job_market_analyser.salary import parse_salary


@pytest.mark.parametrize("text, low, high, currency, period", [
    ("$60,000 - $80,000", 60000, 80000, "USD", "year"),
    ("$70k-$90k per year", 70000, 90000, "USD", "year"),
    ("70-90k", 70000, 90000, None, "year"),
    ("€45,000 - €60,000/year", 45000, 60000, "EUR", "year"),
    ("£50k", 50000, 50000, "GBP", "year"),
    ("UGX 3,500,000 - 5,000,000 per month", 3_500_000, 5_000_000, "UGX", "month"),
    ("Ush 2,500,000 monthly", 2_500_000, 2_500_000, "UGX", "month"),
    ("$35 - $50 per hour", 35, 50, "USD", "hour"),
    ("USD 65,000 - 85,000 / year", 65000, 85000, "USD", "year"),
])
def test_parse_salary_formats(text, low, high, currency, period):
    info = parse_salary(text)
    assert info is not None
    assert (info.minimum, info.maximum, info.currency, info.period) == (low, high, currency, period)


@pytest.mark.parametrize("text", ["", None, "Competitive salary", "Negotiable"])
def test_parse_salary_returns_none_without_numbers(text):
    assert parse_salary(text) is None


def test_small_numbers_without_period_are_hourly():
    assert parse_salary("$40").period == "hour"
