"""Job sources: every class here extends the abstract ``JobSource``."""

from job_market_analyser.sources.base import JobSource
from job_market_analyser.sources.csv_source import CSVSource
from job_market_analyser.sources.html_board import BoardConfig, HtmlBoardSource
from job_market_analyser.sources.reliefweb import ReliefWebSource
from job_market_analyser.sources.remotive import RemotiveSource

__all__ = [
    "JobSource", "CSVSource", "BoardConfig", "HtmlBoardSource",
    "ReliefWebSource", "RemotiveSource",
]
