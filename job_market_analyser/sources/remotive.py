"""Remotive public API (remote jobs, mostly tech).

Terms (https://remotive.com/remote-jobs/api): link back to the Remotive job
URL and credit Remotive; do not re-post the jobs on other job sites; fetch at
most about 4 times a day. We therefore keep each job's ``url`` and set
``min_interval_hours`` to 6.
"""

from __future__ import annotations

from typing import Any

from job_market_analyser.errors import SourceError
from job_market_analyser.models import Job
from job_market_analyser.sources.base import JobSource
from job_market_analyser.utils import html_to_text


class RemotiveSource(JobSource):
    name = "remotive"
    min_interval_hours = 6
    API_URL = "https://remotive.com/api/remote-jobs"

    def __init__(self, category: str | None = None, limit: int | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._params = {k: v for k, v in {"category": category, "limit": limit}.items() if v}

    def fetch_raw(self) -> dict[str, Any]:
        response = self._request("GET", self.API_URL, params=self._params)
        try:
            return response.json()
        except ValueError as exc:
            raise SourceError("Remotive returned invalid JSON") from exc

    def parse(self, raw: dict[str, Any]) -> list[Job]:
        records = raw.get("jobs") if isinstance(raw, dict) else None
        if records is None:
            raise SourceError("Unexpected Remotive response: no 'jobs' list")
        return self._build_jobs(records, self._to_job)

    @staticmethod
    def _to_job(item: dict[str, Any]) -> Job:
        return Job(
            source="remotive",
            source_id=str(item["id"]),
            title=item["title"],
            company=item.get("company_name", ""),
            category=item.get("category", ""),
            location=item.get("candidate_required_location", ""),
            country="",  # Remotive gives a region ("Worldwide", "USA Only"), not a country
            description=html_to_text(item.get("description", "")),
            url=item.get("url", ""),
            posted_at=item.get("publication_date"),
            salary_text=item.get("salary", "") or "",
        )
