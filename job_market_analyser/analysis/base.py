"""Abstract ``Analyzer`` and the ``AnalysisResult`` container."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from job_market_analyser.errors import AnalysisError


@dataclass
class AnalysisResult:
    """What every analyzer returns, so the dashboard and exporter can treat
    all analyses in the same way (polymorphism)."""

    name: str
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    summary: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


class Analyzer(ABC):
    """Base class for all analyses. Subclasses implement ``_analyse``."""

    #: Human-readable name shown in the dashboard and in exports.
    name = "analysis"
    #: Columns the input DataFrame must contain.
    required_columns: tuple[str, ...] = ()

    def run(self, jobs: pd.DataFrame) -> AnalysisResult:
        """Validate the input, then call the subclass's ``_analyse``.

        This is another template method: validation lives here once instead
        of being copied into five subclasses.
        """
        missing = [c for c in self.required_columns if c not in jobs.columns]
        if missing:
            raise AnalysisError(f"{self.name}: missing columns {missing}")
        if jobs.empty:
            return AnalysisResult(self.name, notes=["No jobs match the current filters."])
        return self._analyse(jobs)

    @abstractmethod
    def _analyse(self, jobs: pd.DataFrame) -> AnalysisResult:
        """Do the actual work on a non-empty DataFrame."""

    @staticmethod
    def explode_skills(jobs: pd.DataFrame, extra_columns: list[str] | None = None) -> pd.DataFrame:
        """One row per (job, skill) pair - the "long" format used by many analyses."""
        columns = ["id", "skills"] + (extra_columns or [])
        long = jobs[columns].explode("skills").dropna(subset=["skills"])
        return long.rename(columns={"skills": "skill"})
