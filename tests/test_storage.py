import os

import pytest

from job_market_analyser.errors import StorageError
from job_market_analyser.storage import JobStore, PostgresJobStore, open_store
from job_market_analyser.utils import utc_now


def test_add_job_and_duplicate_detection(store, make_job):
    assert store.add_job(make_job(skills=["SQL"])) is True
    # same job on another site, different formatting -> duplicate (same fingerprint)
    assert store.add_job(make_job(source="b", source_id="2", title="DATA ANALYST")) is False
    # same source + source_id again -> duplicate (UNIQUE constraint)
    assert store.add_job(make_job(title="Something else entirely")) is False
    assert store.count_jobs() == 1


def test_add_jobs_counts(store, make_job):
    jobs = [make_job(source_id=str(i), title=f"Role {i}") for i in range(5)]
    assert store.add_jobs(jobs + [jobs[0]]) == (5, 1)


def test_skills_are_linked_and_counted(store, make_job):
    store.add_job(make_job(source_id="1", title="A", skills=["SQL", "Python"]))
    store.add_job(make_job(source_id="2", title="B", skills=["SQL"]))
    assert store.top_skills(5) == [("SQL", 2), ("Python", 1)]


def test_load_dataframe_shape_and_types(store, make_job):
    store.add_job(make_job(skills=["SQL"], salary_text="$50k-$70k"))
    frame = store.load_dataframe()
    assert len(frame) == 1
    assert frame.loc[0, "skills"] == ["SQL"]
    assert frame.loc[0, "salary_annual_usd"] == 60000
    assert str(frame["posted_at"].dtype).startswith("datetime64")


def test_empty_store_returns_empty_frame(store):
    frame = store.load_dataframe()
    assert frame.empty and "skills" in frame.columns


def test_run_log_and_last_successful_run(store):
    assert store.last_successful_run("x") is None
    store.log_run("x", utc_now(), "failed", message="boom")
    assert store.last_successful_run("x") is None
    store.log_run("x", utc_now(), "ok", fetched=3, inserted=2, duplicates=1)
    assert store.last_successful_run("x") is not None
    assert len(store.recent_runs()) == 2


def test_sql_injection_is_harmless(store, make_job):
    nasty = "x'); DROP TABLE jobs; --"
    store.add_job(make_job(title=nasty))
    assert store.count_jobs() == 1  # the table still exists and holds the odd title


def test_bad_sql_becomes_storage_error(store):
    with pytest.raises(StorageError):
        store._execute("SELECT * FROM table_that_does_not_exist")


def test_open_store_chooses_class(tmp_path):
    with open_store(f"sqlite:///{tmp_path / 'a.db'}") as s:
        assert type(s) is JobStore
    with pytest.raises(StorageError):
        open_store("postgresql://nobody:wrong@127.0.0.1:1/none")  # nothing listens on port 1


POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")


@pytest.mark.skipif(not POSTGRES_URL, reason="set TEST_POSTGRES_URL to test against PostgreSQL")
def test_postgres_store_behaves_like_sqlite(make_job):
    with PostgresJobStore(POSTGRES_URL) as s:
        s.clear()
        assert s.add_job(make_job(skills=["SQL"], salary_text="$50k-$70k")) is True
        assert s.add_job(make_job(source="b", source_id="2", title="data analyst")) is False
        assert s.top_skills() == [("SQL", 1)]
        assert s.load_dataframe().loc[0, "salary_annual_usd"] == 60000
        s.clear()
