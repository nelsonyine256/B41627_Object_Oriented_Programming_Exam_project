"""The abstract ``JobSource`` class.

Abstraction: this class describes WHAT every source must be able to do
(``fetch_raw`` and ``parse``) without saying HOW. Python's ``abc`` module
enforces it: you cannot create a ``JobSource`` directly, and a subclass that
forgets to implement an abstract method cannot be instantiated either.

The public ``collect`` method is a *template method*: it fixes the order of
the steps (fetch, parse, log) and handles errors once, for every source.
"""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from typing import Any

import requests

from job_market_analyser.errors import InvalidJobError, SourceError
from job_market_analyser.models import Job

DEFAULT_USER_AGENT = "JobMarketAnalyser/1.0 (university project)"


class JobSource(ABC):
    """Base class for anything that can supply job postings."""

    #: Short unique name, stored in the database and shown in the dashboard.
    name: str = "base"
    #: Be polite: do not collect from this source more often than this.
    min_interval_hours: float = 0

    def __init__(self, timeout: int = 20, user_agent: str = DEFAULT_USER_AGENT) -> None:
        self._timeout = timeout
        self._user_agent = user_agent
        self._logger = logging.getLogger(f"{__name__}.{self.name}")

    # ------------------------------------------------- abstract (must override)
    @abstractmethod
    def fetch_raw(self) -> Any:
        """Download/read the raw data. Raise ``SourceError`` on failure."""

    @abstractmethod
    def parse(self, raw: Any) -> list[Job]:
        """Convert raw data into ``Job`` objects."""

    # ------------------------------------------------ concrete (shared by all)
    def collect(self) -> list[Job]:
        """Fetch + parse, logging any failure before re-raising it.

        The ``Pipeline`` catches ``SourceError`` for each source separately, so
        one broken source never stops the others (graceful degradation).
        """
        try:
            raw = self.fetch_raw()
            jobs = self.parse(raw)
        except SourceError as exc:
            self._logger.error("Source %s failed: %s", self.name, exc)
            raise
        self._logger.info("Source %s produced %d jobs", self.name, len(jobs))
        return jobs

    def _build_jobs(self, records: list[Any], builder) -> list[Job]:
        """Apply ``builder`` to each record, skipping (and logging) bad ones."""
        jobs: list[Job] = []
        for record in records:
            try:
                jobs.append(builder(record))
            except (InvalidJobError, KeyError, TypeError, ValueError) as exc:
                self._logger.warning("Skipping bad record (%s): %s", type(exc).__name__, exc)
        return jobs

    def _request(self, method: str, url: str, retries: int = 3, **kwargs) -> requests.Response:
        """HTTP request with timeout, identifying User-Agent and simple retries."""
        headers = {"User-Agent": self._user_agent, **kwargs.pop("headers", {})}
        last_error: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                response = requests.request(
                    method, url, headers=headers, timeout=self._timeout, **kwargs
                )
                if response.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {response.status_code}", response=response)
                response.raise_for_status()
                return response
            except requests.RequestException as exc:
                last_error = exc
                self._logger.warning("Attempt %d/%d failed: %s", attempt, retries, exc)
                if attempt < retries:
                    time.sleep(2 ** attempt)  # wait 2s, 4s, ... between attempts
        raise SourceError(f"Could not reach {url}: {last_error}")

    def __repr__(self) -> str:
        return f"{type(self).__name__}(name={self.name!r})"
