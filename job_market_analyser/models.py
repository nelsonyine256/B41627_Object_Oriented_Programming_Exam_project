"""The ``Job`` class: one cleaned, validated job posting.

Encapsulation: the data is stored in "private" attributes (names starting with
an underscore) and exposed through read-only properties. The only way to change
a job after creation is through methods that keep it valid.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any

from job_market_analyser.categories import normalise_category
from job_market_analyser.config import APPROX_USD_RATES, PERIODS_PER_YEAR
from job_market_analyser.errors import InvalidJobError
from job_market_analyser.salary import parse_salary
from job_market_analyser.utils import clean_whitespace, normalise_key, parse_datetime


class Job:
    """A single job posting.

    Required: ``source``, ``source_id`` and ``title``. Everything else is
    optional because job sites differ in what they publish.
    """

    def __init__(
        self,
        source: str,
        source_id: str,
        title: str,
        company: str = "",
        category: str = "",
        location: str = "",
        country: str = "",
        description: str = "",
        url: str = "",
        posted_at: Any = None,
        salary_text: str = "",
        salary_min: float | None = None,
        salary_max: float | None = None,
        salary_currency: str | None = None,
        salary_period: str | None = None,
        skills: list[str] | None = None,
    ) -> None:
        self._source = clean_whitespace(source)
        self._source_id = clean_whitespace(source_id)
        self._title = clean_whitespace(title)
        if not (self._source and self._source_id and self._title):
            raise InvalidJobError("A job needs a source, a source_id and a title.")

        self._company = clean_whitespace(company)
        self._location = clean_whitespace(location)
        self._country = clean_whitespace(country)
        self._description = clean_whitespace(description)
        self._url = clean_whitespace(url)
        self._category = normalise_category(clean_whitespace(category), self._title)
        self._posted_at: datetime | None = parse_datetime(posted_at)
        self._skills: list[str] = sorted(set(skills or []))

        # If only text was supplied (e.g. "$70k - $90k"), parse it into numbers.
        if salary_min is None and salary_max is None and salary_text:
            info = parse_salary(salary_text)
            if info is not None:
                salary_min, salary_max = info.minimum, info.maximum
                salary_currency = salary_currency or info.currency
                salary_period = salary_period or info.period
        self._set_salary(salary_min, salary_max, salary_currency, salary_period)

    # ------------------------------------------------------------------ salary
    def _set_salary(self, low, high, currency, period) -> None:
        """Validate and store salary fields (private helper)."""
        values = [v for v in (low, high) if v is not None]
        if any(v < 0 for v in values):
            raise InvalidJobError("Salary cannot be negative.")
        if low is not None and high is not None and low > high:
            low, high = high, low  # be forgiving: swap a reversed range
        if period is not None and period not in PERIODS_PER_YEAR:
            raise InvalidJobError(f"Unknown salary period: {period!r}")
        self._salary_min = float(low) if low is not None else None
        self._salary_max = float(high) if high is not None else None
        self._salary_currency = currency.upper() if currency else None
        self._salary_period = period if values else None

    # -------------------------------------------------------------- properties
    # Each @property makes an attribute readable (job.title) but not writable.
    @property
    def source(self) -> str:
        return self._source

    @property
    def source_id(self) -> str:
        return self._source_id

    @property
    def title(self) -> str:
        return self._title

    @property
    def company(self) -> str:
        return self._company

    @property
    def category(self) -> str:
        return self._category

    @property
    def location(self) -> str:
        return self._location

    @property
    def country(self) -> str:
        return self._country

    @property
    def description(self) -> str:
        return self._description

    @property
    def url(self) -> str:
        return self._url

    @property
    def posted_at(self) -> datetime | None:
        return self._posted_at

    @property
    def salary_min(self) -> float | None:
        return self._salary_min

    @property
    def salary_max(self) -> float | None:
        return self._salary_max

    @property
    def salary_currency(self) -> str | None:
        return self._salary_currency

    @property
    def salary_period(self) -> str | None:
        return self._salary_period

    @property
    def skills(self) -> tuple[str, ...]:
        """Skills as an immutable tuple so callers cannot change them by accident."""
        return tuple(self._skills)

    @property
    def has_salary(self) -> bool:
        return self._salary_min is not None or self._salary_max is not None

    @property
    def salary_annual_usd(self) -> float | None:
        """Mid-point salary converted to USD per year (None if impossible)."""
        if not self.has_salary or self._salary_period is None:
            return None
        rate = APPROX_USD_RATES.get(self._salary_currency or "")
        if rate is None:
            return None
        points = [v for v in (self._salary_min, self._salary_max) if v is not None]
        midpoint = sum(points) / len(points)
        return midpoint * PERIODS_PER_YEAR[self._salary_period] * rate

    @property
    def fingerprint(self) -> str:
        """A short hash identifying "the same job" across different sites.

        Built from the normalised title, company and country, so the same
        advert posted on two sites (with slightly different punctuation or
        capitalisation) gets the same fingerprint and is stored only once.
        """
        raw = "|".join(normalise_key(x) for x in (self._title, self._company, self._country))
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()

    # ----------------------------------------------------------------- methods
    def set_skills(self, skills: list[str]) -> None:
        """Replace the extracted skills (the one controlled way to change them)."""
        self._skills = sorted(set(skills))

    def to_row(self) -> dict[str, Any]:
        """Flat dictionary of database columns (skills are stored separately)."""
        return {
            "source": self._source,
            "source_id": self._source_id,
            "fingerprint": self.fingerprint,
            "title": self._title,
            "company": self._company,
            "category": self._category,
            "location": self._location,
            "country": self._country,
            "description": self._description,
            "url": self._url,
            "posted_at": self._posted_at.isoformat(sep=" ") if self._posted_at else None,
            "salary_min": self._salary_min,
            "salary_max": self._salary_max,
            "salary_currency": self._salary_currency,
            "salary_period": self._salary_period,
            "salary_annual_usd": self.salary_annual_usd,
        }

    # ------------------------------------------------------------ dunder methods
    def __repr__(self) -> str:  # what you see when you print a job in a debugger
        return f"Job({self._source}:{self._source_id}, {self._title!r}, {self._company!r})"

    def __eq__(self, other: object) -> bool:  # two jobs are equal if same fingerprint
        return isinstance(other, Job) and self.fingerprint == other.fingerprint

    def __hash__(self) -> int:  # needed so jobs can live in sets/dicts
        return hash(self.fingerprint)
