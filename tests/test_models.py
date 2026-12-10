import pytest

from job_market_analyser.errors import InvalidJobError
from job_market_analyser.models import Job


def test_required_fields(make_job):
    with pytest.raises(InvalidJobError):
        make_job(title="   ")
    with pytest.raises(InvalidJobError):
        make_job(source_id="")


def test_properties_are_read_only(make_job):
    job = make_job()
    with pytest.raises(AttributeError):
        job.title = "Hacked"  # encapsulation: no setter exists


def test_skills_cannot_be_mutated_from_outside(make_job):
    job = make_job(skills=["SQL"])
    assert isinstance(job.skills, tuple)
    job.set_skills(["Python", "SQL", "SQL"])
    assert job.skills == ("Python", "SQL")


def test_fingerprint_ignores_case_and_punctuation(make_job):
    a = make_job(title="Data Analyst", company="Acme Ltd.")
    b = make_job(source="other", source_id="99", title="DATA  ANALYST!", company="acme ltd")
    assert a.fingerprint == b.fingerprint and a == b and len({a, b}) == 1


def test_different_country_gives_different_fingerprint(make_job):
    assert make_job(country="Uganda") != make_job(country="Kenya")


def test_salary_from_text_and_conversion(make_job):
    job = make_job(salary_text="$60,000 - $80,000")
    assert job.has_salary and job.salary_annual_usd == 70000


def test_monthly_ugx_is_annualised_and_converted(make_job):
    job = make_job(salary_text="UGX 4,000,000 per month")
    assert job.salary_annual_usd == pytest.approx(4_000_000 * 12 * 0.00027)


def test_unknown_currency_gives_no_usd_value(make_job):
    job = make_job(salary_min=100, salary_max=200, salary_currency="XYZ", salary_period="year")
    assert job.has_salary and job.salary_annual_usd is None


def test_reversed_range_is_swapped_and_negative_rejected(make_job):
    job = make_job(salary_min=90, salary_max=50, salary_currency="USD", salary_period="year")
    assert (job.salary_min, job.salary_max) == (50, 90)
    with pytest.raises(InvalidJobError):
        make_job(salary_min=-1, salary_currency="USD", salary_period="year")


def test_category_is_normalised(make_job):
    assert make_job(category="Software Development", title="Dev").category == "Software & IT"
    assert make_job(category="", title="Senior Data Scientist").category == "Data & Analytics"
    assert make_job(category="", title="Chef").category == "Other"


def test_posted_at_accepts_several_formats(make_job):
    assert make_job(posted_at="2026-10-05T10:00:00Z").posted_at.day == 5
    assert make_job(posted_at="garbage").posted_at is None


def test_repr_is_readable(make_job):
    assert "Data Analyst" in repr(make_job())
