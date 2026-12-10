"""CSV file source - the always-available fallback (and the demo data)."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from job_market_analyser.errors import SourceError
from job_market_analyser.models import Job
from job_market_analyser.sources.base import JobSource


class CSVSource(JobSource):
    """Read jobs from a CSV file with these columns (extra columns are ignored):

    source, source_id, title, company, category, location, country, description,
    url, posted_at, salary_text
    """

    name = "csv"

    def __init__(self, path: Path | str, **kwargs) -> None:
        super().__init__(**kwargs)
        self._path = Path(path)

    def fetch_raw(self) -> list[dict[str, str]]:
        try:
            with open(self._path, newline="", encoding="utf-8") as handle:
                return list(csv.DictReader(handle))
        except OSError as exc:
            raise SourceError(f"Cannot read CSV file {self._path}: {exc}") from exc
        except csv.Error as exc:
            raise SourceError(f"Malformed CSV file {self._path}: {exc}") from exc

    def parse(self, raw: list[dict[str, str]]) -> list[Job]:
        return self._build_jobs(raw, self._to_job)

    def _to_job(self, row: dict[str, Any]) -> Job:
        return Job(
            source=row.get("source") or self.name,
            source_id=row["source_id"],
            title=row["title"],
            company=row.get("company", ""),
            category=row.get("category", ""),
            location=row.get("location", ""),
            country=row.get("country", ""),
            description=row.get("description", ""),
            url=row.get("url", ""),
            posted_at=row.get("posted_at"),
            salary_text=row.get("salary_text", ""),
        )
