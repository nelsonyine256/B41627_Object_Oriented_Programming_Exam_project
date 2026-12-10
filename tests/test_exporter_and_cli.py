import io

import pandas as pd

from job_market_analyser.analysis import SalaryAnalyzer, SkillDemandAnalyzer
from job_market_analyser.exporter import ReportExporter
import run_pipeline


def _results(demo_frame):
    return [SkillDemandAnalyzer().run(demo_frame), SalaryAnalyzer().run(demo_frame)]


def test_excel_export_contains_expected_sheets(demo_frame, tmp_path):
    data = ReportExporter(tmp_path).to_excel_bytes(_results(demo_frame), demo_frame)
    book = pd.ExcelFile(io.BytesIO(data))
    assert "Summary" in book.sheet_names and "Jobs" in book.sheet_names
    assert len(book.parse("Jobs")) == len(demo_frame)


def test_markdown_and_csv(demo_frame):
    text = ReportExporter.to_markdown(_results(demo_frame))
    assert "## Skill demand" in text and "skill_frequency" in text
    csv_bytes = ReportExporter.jobs_to_csv_bytes(demo_frame)
    assert csv_bytes.splitlines()[0].startswith(b"id,source")


def test_export_all_writes_three_files(demo_frame, tmp_path):
    paths = ReportExporter(tmp_path / "out").export_all(_results(demo_frame), demo_frame)
    assert set(paths) == {"excel", "csv", "markdown"} and all(p.exists() for p in paths.values())


def test_cli_end_to_end(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("JMA_OUTPUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("JMA_LOG_DIR", str(tmp_path / "logs"))
    code = run_pipeline.main(["--sources", "csv", "--db", f"sqlite:///{tmp_path / 'cli.db'}", "--export"])
    out = capsys.readouterr().out
    assert code == 0 and "Jobs in database: 600" in out and "Wrote excel" in out


def test_cli_reports_errors_cleanly(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("JMA_LOG_DIR", str(tmp_path / "logs"))
    code = run_pipeline.main(["--sources", "csv", "--db", "postgresql://x:y@127.0.0.1:1/none"])
    assert code == 1 and "Error" in capsys.readouterr().err
