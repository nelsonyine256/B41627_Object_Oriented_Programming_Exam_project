import pytest

from job_market_analyser.analysis import Analyzer, AnalysisResult
from job_market_analyser.config import Settings
from job_market_analyser.errors import JobMarketError, SourceError
from job_market_analyser.models import Job
from job_market_analyser.pipeline import Pipeline, build_pipeline, build_sources, default_analyzers
from job_market_analyser.sources import CSVSource, JobSource
from job_market_analyser.utils import utc_now


class FakeSource(JobSource):
    """A made-up source: proves the pipeline works with ANY JobSource."""
    def __init__(self, name="fake", jobs=None, error=None, interval=0):
        self.name = name
        self.min_interval_hours = interval
        super().__init__()
        self._jobs, self._error = jobs or [], error

    def fetch_raw(self):
        if self._error:
            raise self._error
        return self._jobs

    def parse(self, raw):
        return raw


def job(i, desc="Needs SQL and Python."):
    return Job("fake", str(i), f"Role {i}", "Acme", description=desc, posted_at="2026-10-05")


@pytest.fixture
def pipeline(store, extractor):
    return Pipeline(store, extractor)


def test_collect_extracts_skills_and_stores(pipeline, store):
    pipeline.add_source(FakeSource(jobs=[job(1), job(2)]))
    (report,) = pipeline.collect()
    assert (report.status, report.fetched, report.inserted) == ("ok", 2, 2)
    assert store.top_skills(2) == [("Python", 2), ("SQL", 2)]


def test_second_run_reports_duplicates(pipeline):
    pipeline.add_source(FakeSource(jobs=[job(1)]))
    pipeline.collect()
    (report,) = pipeline.collect()
    assert (report.inserted, report.duplicates) == (0, 1)


def test_one_failing_source_does_not_stop_the_others(pipeline, store):
    pipeline.add_source(FakeSource("bad", error=SourceError("site down")))
    pipeline.add_source(FakeSource("good", jobs=[job(1)]))
    reports = pipeline.collect()
    assert [r.status for r in reports] == ["failed", "ok"]
    assert "site down" in reports[0].message and store.count_jobs() == 1


def test_unexpected_exception_is_contained(pipeline):
    pipeline.add_source(FakeSource("weird", error=RuntimeError("bug")))
    (report,) = pipeline.collect()
    assert report.status == "failed" and "unexpected" in report.message


def test_fallback_used_only_when_nothing_was_fetched(store, extractor):
    fallback = FakeSource("fallback", jobs=[job(7)])
    empty = Pipeline(store, extractor, [FakeSource("bad", error=SourceError("x"))], fallback_source=fallback)
    assert [r.source for r in empty.collect()] == ["bad", "fallback"]
    healthy = Pipeline(store, extractor, [FakeSource("ok", jobs=[job(8)])], fallback_source=fallback)
    assert [r.source for r in healthy.collect()] == ["ok"]


def test_minimum_interval_is_respected_unless_forced(pipeline, store):
    pipeline.add_source(FakeSource("polite", jobs=[job(1)], interval=6))
    assert pipeline.collect()[0].status == "ok"
    assert pipeline.collect()[0].status == "skipped"
    assert pipeline.collect(force=True)[0].status == "ok"


def test_analyse_runs_every_analyzer_and_survives_failures(pipeline, extractor):
    class Exploding(Analyzer):
        name = "Exploding"
        def _analyse(self, jobs):
            raise JobMarketError("kaboom")
    pipeline.add_source(FakeSource(jobs=[job(1)]))
    pipeline.collect()
    for analyzer in default_analyzers(extractor) + [Exploding()]:
        pipeline.add_analyzer(analyzer)
    results = pipeline.analyse()
    assert len(results) == 6 and "Failed" in results[-1].notes[0]


def test_build_sources_validation(tmp_path):
    settings = Settings()
    assert build_sources(["csv"], settings)[0].name == "csv"
    assert build_sources(["reliefweb"], settings) == []   # no appname -> skipped, not crashed
    with pytest.raises(JobMarketError):
        build_sources(["nonsense"], settings)


def test_end_to_end_with_sample_csv(store):
    pipeline = build_pipeline(store, Settings(), ["csv"])
    reports, results = pipeline.run(force=True)
    assert reports[0].inserted == 600 and reports[0].duplicates == 32
    assert len(results) == 5 and all(isinstance(r, AnalysisResult) for r in results)
