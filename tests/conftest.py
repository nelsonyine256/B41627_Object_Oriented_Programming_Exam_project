"""Shared fixtures: small reusable building blocks for the tests."""

import pytest

from job_market_analyser.config import Settings
from job_market_analyser.models import Job
from job_market_analyser.pipeline import build_pipeline
from job_market_analyser.skills import SkillExtractor
from job_market_analyser.storage import JobStore

SETTINGS = Settings()


@pytest.fixture
def extractor():
    return SkillExtractor.from_file(SETTINGS.skills_file)


@pytest.fixture
def store():
    """A throw-away in-memory SQLite database."""
    with JobStore(":memory:") as s:
        yield s


@pytest.fixture
def make_job():
    """Factory fixture: ``make_job(title="X")`` returns a valid Job."""
    def _make(**overrides):
        values = dict(source="test", source_id="1", title="Data Analyst", company="Acme",
                      country="Uganda", posted_at="2026-10-05")
        values.update(overrides)
        return Job(**values)
    return _make


@pytest.fixture(scope="session")
def demo_frame():
    """The sample data loaded through the real pipeline (built once per test run)."""
    with JobStore(":memory:") as s:
        pipeline = build_pipeline(s, SETTINGS, ["csv"])
        pipeline.collect(force=True)
        yield s.load_dataframe()
