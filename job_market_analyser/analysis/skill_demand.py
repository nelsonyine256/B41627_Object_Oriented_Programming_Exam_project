"""Which skills do employers ask for most?"""

from __future__ import annotations

import pandas as pd

from job_market_analyser.analysis.base import AnalysisResult, Analyzer


class SkillDemandAnalyzer(Analyzer):
    name = "Skill demand"
    required_columns = ("id", "skills")

    def __init__(self, skill_categories: dict[str, str] | None = None) -> None:
        self._skill_categories = skill_categories or {}

    def _analyse(self, jobs: pd.DataFrame) -> AnalysisResult:
        total = len(jobs)
        long = self.explode_skills(jobs)
        counts = long.groupby("skill")["id"].nunique().sort_values(ascending=False)
        table = counts.rename("postings").reset_index()
        table["share_pct"] = (100 * table["postings"] / total).round(1)
        table["category"] = table["skill"].map(self._skill_categories).fillna("Other")

        by_category = (
            table.groupby("category")["postings"].sum().sort_values(ascending=False).reset_index()
        )
        summary = {
            "total_jobs": total,
            "jobs_with_skills": int((jobs["skills"].str.len() > 0).sum()),
            "distinct_skills": int(len(table)),
            "avg_skills_per_job": round(float(jobs["skills"].str.len().mean()), 2),
        }
        if not table.empty:
            summary["top_skill"] = table.loc[0, "skill"]
        return AnalysisResult(
            self.name,
            tables={"skill_frequency": table, "mentions_by_category": by_category},
            summary=summary,
        )
