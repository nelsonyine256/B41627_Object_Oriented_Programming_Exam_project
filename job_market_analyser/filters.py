"""``JobFilter``: the dashboard's sidebar choices, packaged as one object."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd


@dataclass
class JobFilter:
    """Describes which postings to keep. Empty fields mean "no restriction"."""

    date_from: date | None = None
    date_to: date | None = None
    sources: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    countries: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    match_all_skills: bool = False   # False = job needs ANY chosen skill; True = ALL of them
    keyword: str = ""

    def apply(self, jobs: pd.DataFrame) -> pd.DataFrame:
        """Return the rows of ``jobs`` that satisfy every active restriction."""
        mask = pd.Series(True, index=jobs.index)
        if self.date_from is not None:
            mask &= jobs["posted_at"] >= pd.Timestamp(self.date_from)
        if self.date_to is not None:  # include the whole last day
            mask &= jobs["posted_at"] < pd.Timestamp(self.date_to) + pd.Timedelta(days=1)
        if self.sources:
            mask &= jobs["source"].isin(self.sources)
        if self.categories:
            mask &= jobs["category"].isin(self.categories)
        if self.countries:
            shown = jobs["country"].replace("", "Not specified").fillna("Not specified")
            mask &= shown.isin(self.countries)
        if self.skills:
            wanted = set(self.skills)
            test = (lambda have: wanted <= set(have)) if self.match_all_skills \
                else (lambda have: bool(wanted & set(have)))
            mask &= jobs["skills"].apply(test)
        if self.keyword.strip():
            mask &= jobs["title"].str.contains(self.keyword.strip(), case=False, regex=False, na=False)
        return jobs[mask]
