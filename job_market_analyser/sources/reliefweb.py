"""ReliefWeb API v2 (humanitarian and development jobs).

ReliefWeb requires a pre-approved ``appname`` on every request. Request one at
https://apidoc.reliefweb.int/ and put it in the RELIEFWEB_APPNAME environment
variable. Without it this source refuses to run (and the pipeline moves on).
"""

from __future__ import annotations

from typing import Any

from job_market_analyser.errors import SourceError
from job_market_analyser.models import Job
from job_market_analyser.sources.base import JobSource
from job_market_analyser.utils import clean_whitespace


def _first_name(value: Any) -> str:
    """ReliefWeb returns lists of {"name": ...} objects; join the names."""
    if isinstance(value, list):
        return ", ".join(str(v.get("name", "")) for v in value if isinstance(v, dict))
    if isinstance(value, dict):
        return str(value.get("name", ""))
    return clean_whitespace(value)


class ReliefWebSource(JobSource):
    name = "reliefweb"
    min_interval_hours = 12
    API_URL = "https://api.reliefweb.int/v2/jobs"
    FIELDS = ["title", "body", "url", "date.created", "career_categories.name",
              "country.name", "city.name", "source.name"]

    def __init__(self, appname: str, country_iso3: str | None = "UGA", limit: int = 100,
                 **kwargs) -> None:
        super().__init__(**kwargs)
        if not appname:
            raise SourceError("ReliefWeb needs an approved appname (RELIEFWEB_APPNAME).")
        self._appname = appname
        self._country_iso3 = country_iso3
        self._limit = limit

    def fetch_raw(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "preset": "latest",
            "limit": self._limit,
            "fields": {"include": self.FIELDS},
        }
        if self._country_iso3:
            body["filter"] = {"field": "country.iso3", "value": self._country_iso3}
        response = self._request(
            "POST", self.API_URL, params={"appname": self._appname}, json=body
        )
        try:
            return response.json()
        except ValueError as exc:
            raise SourceError("ReliefWeb returned invalid JSON") from exc

    def parse(self, raw: dict[str, Any]) -> list[Job]:
        records = raw.get("data") if isinstance(raw, dict) else None
        if records is None:
            raise SourceError("Unexpected ReliefWeb response: no 'data' list")
        return self._build_jobs(records, self._to_job)

    @staticmethod
    def _to_job(item: dict[str, Any]) -> Job:
        fields = item["fields"]
        city = _first_name(fields.get("city"))
        country = _first_name(fields.get("country"))
        return Job(
            source="reliefweb",
            source_id=str(item["id"]),
            title=fields["title"],
            company=_first_name(fields.get("source")),
            category=_first_name(fields.get("career_categories")),
            location=", ".join(p for p in (city, country) if p),
            country=country.split(",")[0].strip(),
            description=fields.get("body", ""),
            url=fields.get("url", ""),
            posted_at=(fields.get("date") or {}).get("created"),
            # ReliefWeb does not publish salaries, so we leave the salary empty.
        )
