"""The ``Pipeline``: collect -> extract skills -> store -> analyse.

The pipeline depends only on the *abstract* types ``JobSource`` and
``Analyzer``. It never asks "which kind of source is this?" - it just calls
``collect()`` or ``run()`` and each object does the right thing. Adding a new
source or analysis therefore needs no change here (open/closed principle).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from job_market_analyser.analysis import (
    AnalysisResult, Analyzer, CorrelationAnalyzer, HypothesisTestAnalyzer,
    SalaryAnalyzer, SkillDemandAnalyzer, TrendAnalyzer,
)
from job_market_analyser.config import Settings
from job_market_analyser.errors import JobMarketError, SourceError
from job_market_analyser.skills import SkillExtractor
from job_market_analyser.sources import (
    BoardConfig, CSVSource, HtmlBoardSource, JobSource, ReliefWebSource, RemotiveSource,
)
from job_market_analyser.storage import JobStore
from job_market_analyser.utils import utc_now

logger = logging.getLogger(__name__)


@dataclass
class CollectionReport:
    """Outcome of collecting from one source."""

    source: str
    status: str            # "ok", "failed" or "skipped"
    fetched: int = 0
    inserted: int = 0
    duplicates: int = 0
    message: str = ""


class Pipeline:
    """Coordinates sources, the skill extractor, the store and the analyzers."""

    def __init__(self, store: JobStore, extractor: SkillExtractor,
                 sources: list[JobSource] | None = None,
                 analyzers: list[Analyzer] | None = None,
                 fallback_source: JobSource | None = None) -> None:
        # Leading underscore = "private by convention": use the methods below.
        self._store = store
        self._extractor = extractor
        self._sources = list(sources or [])
        self._analyzers = list(analyzers or [])
        self._fallback = fallback_source

    # ------------------------------------------------------------ configuration
    def add_source(self, source: JobSource) -> None:
        self._sources.append(source)

    def add_analyzer(self, analyzer: Analyzer) -> None:
        self._analyzers.append(analyzer)

    @property
    def source_names(self) -> list[str]:
        return [s.name for s in self._sources]

    # --------------------------------------------------------------- collection
    def collect(self, force: bool = False) -> list[CollectionReport]:
        """Run every source; one failing source never stops the others."""
        reports = [self._collect_one(source, force) for source in self._sources]

        got_data = any(r.fetched > 0 for r in reports)
        if not got_data and self._fallback is not None:
            logger.warning("No source returned data; using fallback %s", self._fallback.name)
            reports.append(self._collect_one(self._fallback, force=True))
        return reports

    def _collect_one(self, source: JobSource, force: bool) -> CollectionReport:
        started = utc_now()
        # Be polite to free APIs: do not call them again too soon.
        if not force and source.min_interval_hours:
            last = self._store.last_successful_run(source.name)
            if last is not None:
                age_hours = (started - last).total_seconds() / 3600
                if age_hours < source.min_interval_hours:
                    message = (f"last run {age_hours:.1f}h ago; minimum interval is "
                               f"{source.min_interval_hours}h (use --force to override)")
                    logger.info("Skipping %s: %s", source.name, message)
                    return CollectionReport(source.name, "skipped", message=message)
        try:
            jobs = source.collect()
            for job in jobs:  # polymorphism is not needed here: all jobs look the same
                job.set_skills(self._extractor.extract(f"{job.title}. {job.description}"))
            inserted, duplicates = self._store.add_jobs(jobs)
            report = CollectionReport(source.name, "ok", len(jobs), inserted, duplicates)
        except (SourceError, JobMarketError) as exc:
            report = CollectionReport(source.name, "failed", message=str(exc))
        except Exception as exc:  # last line of defence: log it, keep the pipeline alive
            logger.exception("Unexpected error in source %s", source.name)
            report = CollectionReport(source.name, "failed", message=f"unexpected: {exc}")

        self._store.log_run(report.source, started, "ok" if report.status == "ok" else report.status,
                            report.fetched, report.inserted, report.duplicates, report.message)
        return report

    # ----------------------------------------------------------------- analysis
    def analyse(self, jobs=None) -> list[AnalysisResult]:
        """Run every analyzer on the stored jobs (or on a DataFrame you pass in)."""
        frame = self._store.load_dataframe() if jobs is None else jobs
        results = []
        for analyzer in self._analyzers:
            try:
                results.append(analyzer.run(frame))  # same call for every analyzer type
            except JobMarketError as exc:
                logger.error("Analyzer %s failed: %s", analyzer.name, exc)
                results.append(AnalysisResult(analyzer.name, notes=[f"Failed: {exc}"]))
        return results

    def run(self, force: bool = False) -> tuple[list[CollectionReport], list[AnalysisResult]]:
        """The whole weekly job: collect, then analyse."""
        reports = self.collect(force=force)
        return reports, self.analyse()


def default_analyzers(extractor: SkillExtractor) -> list[Analyzer]:
    """The five analyses from the proposal."""
    return [
        SkillDemandAnalyzer(extractor.categories),
        SalaryAnalyzer(),
        TrendAnalyzer(),
        CorrelationAnalyzer(),
        HypothesisTestAnalyzer(),
    ]


def build_sources(names: list[str], settings: Settings) -> list[JobSource]:
    """Create source objects from names such as ``["remotive", "csv"]``."""
    common = {"timeout": settings.request_timeout, "user_agent": settings.user_agent}
    sources: list[JobSource] = []
    for name in names:
        if name == "remotive":
            sources.append(RemotiveSource(**common))
        elif name == "reliefweb":
            if not settings.reliefweb_appname:
                logger.warning("Skipping reliefweb: set RELIEFWEB_APPNAME (see README).")
                continue
            sources.append(ReliefWebSource(settings.reliefweb_appname, **common))
        elif name == "csv":
            sources.append(CSVSource(settings.sample_csv, **common))
        elif name == "board":
            config = BoardConfig.from_file(settings.local_board_file)
            if config is None:
                logger.warning("Skipping board: config/local_board.json missing or not enabled.")
                continue
            sources.append(HtmlBoardSource(config, **common))
        else:
            raise JobMarketError(f"Unknown source {name!r}. Choose from remotive, reliefweb, csv, board.")
    return sources


def build_pipeline(store: JobStore, settings: Settings, source_names: list[str]) -> Pipeline:
    """Assemble a ready-to-run pipeline (used by the CLI and the dashboard)."""
    extractor = SkillExtractor.from_file(settings.skills_file)
    fallback = CSVSource(settings.sample_csv, name="csv") if "csv" not in source_names else None
    return Pipeline(store, extractor, build_sources(source_names, settings),
                    default_analyzers(extractor), fallback_source=fallback)
