from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from job_market_analyser.filters import JobFilter


def test_empty_filter_keeps_everything(demo_frame):
    assert len(JobFilter().apply(demo_frame)) == len(demo_frame)


def test_each_restriction_narrows_results(demo_frame):
    base = len(demo_frame)
    assert 0 < len(JobFilter(categories=["Data & Analytics"]).apply(demo_frame)) < base
    assert JobFilter(sources=["reliefweb_sample"]).apply(demo_frame)["source"].eq("reliefweb_sample").all()
    assert JobFilter(keyword="analyst").apply(demo_frame)["title"].str.lower().str.contains("analyst").all()
    assert len(JobFilter(countries=["Not specified"]).apply(demo_frame)) > 0


def test_date_range_is_inclusive_of_last_day(demo_frame):
    kept = JobFilter(date_from=date(2026, 9, 7), date_to=date(2026, 9, 13)).apply(demo_frame)
    assert kept["posted_at"].min() >= pd.Timestamp("2026-09-07")
    assert kept["posted_at"].max() < pd.Timestamp("2026-09-14")
    assert len(kept) > 0


def test_skill_any_vs_all(demo_frame):
    any_ = JobFilter(skills=["Python", "SQL"]).apply(demo_frame)
    all_ = JobFilter(skills=["Python", "SQL"], match_all_skills=True).apply(demo_frame)
    assert len(all_) < len(any_)
    assert all_["skills"].apply(lambda s: {"Python", "SQL"} <= set(s)).all()


def test_dashboard_renders_without_exceptions(tmp_path, monkeypatch):
    """Smoke test: run the real Streamlit script headlessly and check for errors."""
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    from job_market_analyser.config import Settings
    from job_market_analyser.pipeline import build_pipeline
    from job_market_analyser.storage import JobStore

    db = tmp_path / "dash.db"
    with JobStore(db) as store:
        build_pipeline(store, Settings(), ["csv"]).collect(force=True)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db}")
    app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py"), default_timeout=60).run()
    assert not app.exception, app.exception
    assert app.title[0].value == "Job Market Analyser"
    assert len(app.tabs) == 7
