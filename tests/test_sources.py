import csv

import pytest
import requests

from job_market_analyser.errors import SourceError
from job_market_analyser.sources import (
    BoardConfig, CSVSource, HtmlBoardSource, JobSource, ReliefWebSource, RemotiveSource,
)

REMOTIVE_JSON = {"jobs": [
    {"id": 101, "url": "https://remotive.com/job/101", "title": "Senior Python Developer",
     "company_name": "Acme", "category": "Software Development", "tags": ["python"],
     "publication_date": "2026-11-20T14:03:21", "candidate_required_location": "Worldwide",
     "salary": "$70k - $90k per year", "description": "<p>We use <b>Python</b> and SQL.</p>"},
    {"id": 102, "title": "", "company_name": "Broken"},          # invalid: no title
    {"title": "No id", "company_name": "Broken"},                # invalid: no id
]}

RELIEFWEB_JSON = {"data": [{"id": 9, "fields": {
    "title": "M&E Officer", "body": "Experience with KoboToolbox.", "url": "https://reliefweb.int/job/9",
    "date": {"created": "2026-11-18T08:00:00+00:00"},
    "career_categories": [{"name": "Monitoring and Evaluation"}],
    "country": [{"name": "Uganda"}], "city": [{"name": "Gulu"}], "source": [{"name": "Some NGO"}]}}]}


def test_abstract_class_cannot_be_instantiated():
    with pytest.raises(TypeError):
        JobSource()


def test_incomplete_subclass_cannot_be_instantiated():
    class Half(JobSource):
        def fetch_raw(self):
            return []
    with pytest.raises(TypeError):  # forgot to implement parse()
        Half()


def test_every_source_is_a_jobsource():
    sources = [RemotiveSource(), ReliefWebSource("app"), CSVSource("x.csv")]
    assert all(isinstance(s, JobSource) for s in sources)


def test_remotive_parse_skips_bad_records():
    jobs = RemotiveSource().parse(REMOTIVE_JSON)
    assert len(jobs) == 1
    job = jobs[0]
    assert job.source == "remotive" and job.category == "Software & IT"
    assert job.salary_annual_usd == 80000
    assert "Python and SQL" in job.description and "<p>" not in job.description
    assert job.url == "https://remotive.com/job/101"  # kept for attribution


def test_remotive_unexpected_shape_raises():
    with pytest.raises(SourceError):
        RemotiveSource().parse({"oops": []})


def test_reliefweb_requires_appname():
    with pytest.raises(SourceError):
        ReliefWebSource("")


def test_reliefweb_parse():
    job = ReliefWebSource("app").parse(RELIEFWEB_JSON)[0]
    assert (job.company, job.country, job.location) == ("Some NGO", "Uganda", "Gulu, Uganda")
    assert job.category == "Humanitarian & Programmes" and not job.has_salary


def test_http_failure_is_retried_then_reported(monkeypatch):
    calls = []

    def fake_request(*args, **kwargs):
        calls.append(1)
        raise requests.ConnectionError("network down")

    monkeypatch.setattr(requests, "request", fake_request)
    monkeypatch.setattr("time.sleep", lambda s: None)
    with pytest.raises(SourceError):
        RemotiveSource().collect()
    assert len(calls) == 3  # three attempts


def test_http_success_path(monkeypatch):
    class Response:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return REMOTIVE_JSON

    monkeypatch.setattr(requests, "request", lambda *a, **k: Response())
    assert len(RemotiveSource().collect()) == 1


def test_csv_source_reads_file(tmp_path):
    path = tmp_path / "jobs.csv"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, ["source_id", "title", "company", "salary_text"])
        w.writeheader()
        w.writerow({"source_id": "1", "title": "Analyst", "company": "X", "salary_text": "$50k"})
        w.writerow({"source_id": "2", "title": "", "company": "bad row", "salary_text": ""})
    jobs = CSVSource(path).collect()
    assert len(jobs) == 1 and jobs[0].source == "csv"


def test_csv_source_missing_file(tmp_path):
    with pytest.raises(SourceError):
        CSVSource(tmp_path / "missing.csv").collect()


HTML = """<div class="job"><a class="t" href="/jobs/1">Finance Officer</a>
<span class="c">Pearl Bank</span><span class="l">Kampala</span></div>
<div class="job"><a class="t" href="/jobs/2">Driver</a><span class="c">Nile Ltd</span></div>"""


def _board(**kw):
    return BoardConfig(name="board", list_urls=["https://jobs.example/list"], item_selector=".job",
                       title_selector=".t", company_selector=".c", location_selector=".l",
                       delay_seconds=0, enabled=True, **kw)


def test_html_board_parses_cards():
    source = HtmlBoardSource(_board(), robots_checker=lambda url: True)
    jobs = source.parse([("https://jobs.example/list", HTML)])
    assert [j.title for j in jobs] == ["Finance Officer", "Driver"]
    assert jobs[0].url == "https://jobs.example/jobs/1" and jobs[0].country == "Uganda"


def test_html_board_layout_change_is_reported():
    source = HtmlBoardSource(_board(), robots_checker=lambda url: True)
    with pytest.raises(SourceError):
        source.parse([("https://jobs.example/list", "<html>redesigned</html>")])


def test_html_board_respects_robots_txt():
    source = HtmlBoardSource(_board(), robots_checker=lambda url: False)
    with pytest.raises(SourceError, match="robots.txt"):
        source.fetch_raw()


def test_board_config_disabled_or_missing(tmp_path):
    assert BoardConfig.from_file(tmp_path / "none.json") is None
    path = tmp_path / "b.json"
    path.write_text('{"name": "b", "list_urls": [], "item_selector": "x", "title_selector": "y", "enabled": false}')
    assert BoardConfig.from_file(path) is None
