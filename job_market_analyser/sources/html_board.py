"""A respectful, configurable scraper for ONE local job board (optional).

Rules this class follows:
* it reads ``robots.txt`` first and refuses to fetch disallowed pages;
* it identifies itself with a User-Agent;
* it waits between requests and reads only the listing page(s) you configure;
* it is disabled unless you create ``config/local_board.json`` with
  ``"enabled": true``. Always read the site's terms of use before enabling it.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib import robotparser
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from job_market_analyser.errors import SourceError
from job_market_analyser.models import Job
from job_market_analyser.sources.base import JobSource
from job_market_analyser.utils import clean_whitespace


@dataclass
class BoardConfig:
    """Everything that is specific to one website, kept out of the code."""

    name: str
    list_urls: list[str]
    item_selector: str          # CSS selector for one job card
    title_selector: str
    company_selector: str = ""
    location_selector: str = ""
    link_selector: str = ""     # element holding the job link (default: title element)
    date_selector: str = ""
    country: str = "Uganda"
    delay_seconds: float = 3.0
    enabled: bool = False
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_file(cls, path: Path | str) -> "BoardConfig | None":
        """Load a config; return None if the file is missing or disabled."""
        path = Path(path)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        config = cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        return config if config.enabled else None


class HtmlBoardSource(JobSource):
    min_interval_hours = 24

    def __init__(self, config: BoardConfig, robots_checker=None, **kwargs) -> None:
        self.name = config.name  # instance attribute overrides the class attribute
        super().__init__(**kwargs)
        self._config = config
        self._robots_checker = robots_checker or self._allowed_by_robots

    def _allowed_by_robots(self, url: str) -> bool:
        """Ask the site's robots.txt whether our user agent may fetch ``url``."""
        parts = urlparse(url)
        parser = robotparser.RobotFileParser()
        parser.set_url(f"{parts.scheme}://{parts.netloc}/robots.txt")
        try:
            parser.read()
        except OSError:
            return False  # if we cannot check, we do not scrape
        return parser.can_fetch(self._user_agent, url)

    def fetch_raw(self) -> list[tuple[str, str]]:
        pages: list[tuple[str, str]] = []
        for url in self._config.list_urls:
            if not self._robots_checker(url):
                raise SourceError(f"robots.txt does not allow fetching {url}")
            pages.append((url, self._request("GET", url).text))
            time.sleep(self._config.delay_seconds)
        return pages

    def parse(self, raw: list[tuple[str, str]]) -> list[Job]:
        cfg = self._config
        jobs: list[Job] = []
        for page_url, html in raw:
            soup = BeautifulSoup(html, "html.parser")
            cards = soup.select(cfg.item_selector)
            if not cards:
                raise SourceError("No job cards found: the site layout may have changed.")
            jobs.extend(self._build_jobs([(page_url, card) for card in cards], self._to_job))
        return jobs

    def _text(self, card, selector: str) -> str:
        if not selector:
            return ""
        element = card.select_one(selector)
        return clean_whitespace(element.get_text(" ")) if element else ""

    def _to_job(self, record) -> Job:
        page_url, card = record
        cfg = self._config
        link_el = card.select_one(cfg.link_selector or cfg.title_selector)
        href = link_el.get("href", "") if link_el is not None else ""
        url = urljoin(page_url, href)
        title = self._text(card, cfg.title_selector)
        return Job(
            source=cfg.name,
            source_id=url or title,
            title=title,
            company=self._text(card, cfg.company_selector),
            location=self._text(card, cfg.location_selector),
            country=cfg.country,
            url=url,
            posted_at=self._text(card, cfg.date_selector) or None,
            description=title,  # listing pages rarely hold the full description
        )
