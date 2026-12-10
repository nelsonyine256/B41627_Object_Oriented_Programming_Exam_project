"""Descriptive statistics for advertised salaries (annual USD)."""

from __future__ import annotations

import pandas as pd

from job_market_analyser.analysis.base import AnalysisResult, Analyzer


class SalaryAnalyzer(Analyzer):
    name = "Salary statistics"
    required_columns = ("id", "category", "skills", "salary_min", "salary_annual_usd")

    def __init__(self, lower: float = 1_000, upper: float = 1_000_000, min_group: int = 5) -> None:
        self._lower = lower      # salaries outside [lower, upper] are treated as errors
        self._upper = upper
        self._min_group = min_group

    def _analyse(self, jobs: pd.DataFrame) -> AnalysisResult:
        total = len(jobs)
        stated = int(jobs["salary_min"].notna().sum())
        usable_mask = jobs["salary_annual_usd"].between(self._lower, self._upper)
        usable = jobs[usable_mask]
        notes = [
            f"Salary coverage: {stated} of {total} postings ({100 * stated / total:.1f}%) "
            f"state a salary; {len(usable)} could be converted to annual USD and used."
        ]
        outliers = int(jobs["salary_annual_usd"].notna().sum() - len(usable))
        if outliers:
            notes.append(f"{outliers} salaries outside ${self._lower:,.0f}-${self._upper:,.0f} "
                         "per year were excluded as probable errors.")

        summary = {"total_jobs": total, "with_salary": stated, "usable_salaries": int(len(usable)),
                   "coverage_pct": round(100 * stated / total, 1)}
        if usable.empty:
            notes.append("Not enough salary data for statistics.")
            return AnalysisResult(self.name, summary=summary, notes=notes)

        values = usable["salary_annual_usd"]
        summary.update({
            "mean": round(float(values.mean()), 0),
            "median": round(float(values.median()), 0),
            "std": round(float(values.std()), 0) if len(values) > 1 else 0.0,
            "q1": round(float(values.quantile(0.25)), 0),
            "q3": round(float(values.quantile(0.75)), 0),
            "min": round(float(values.min()), 0),
            "max": round(float(values.max()), 0),
            "skewness": round(float(values.skew()), 2) if len(values) > 2 else 0.0,
        })

        by_category = (
            usable.groupby("category")["salary_annual_usd"]
            .agg(n="count", median="median", mean="mean",
                 q1=lambda s: s.quantile(0.25), q3=lambda s: s.quantile(0.75))
            .round(0).sort_values("median", ascending=False).reset_index()
        )

        long = self.explode_skills(usable, ["salary_annual_usd"])
        by_skill = (
            long.groupby("skill")["salary_annual_usd"]
            .agg(n="count", median="median").round(0).reset_index()
        )
        by_skill = by_skill[by_skill["n"] >= self._min_group].sort_values("median", ascending=False)

        return AnalysisResult(
            self.name,
            tables={"by_category": by_category, "by_skill": by_skill.reset_index(drop=True)},
            summary=summary,
            notes=notes,
        )
