"""Weekly posting volume and week-on-week change in skill demand."""

from __future__ import annotations

import pandas as pd

from job_market_analyser.analysis.base import AnalysisResult, Analyzer


class TrendAnalyzer(Analyzer):
    name = "Weekly trends"
    required_columns = ("id", "posted_at", "skills")

    def __init__(self, top_n: int = 10, drop_partial_last_week: bool = True) -> None:
        self._top_n = top_n
        self._drop_partial = drop_partial_last_week

    def _analyse(self, jobs: pd.DataFrame) -> AnalysisResult:
        dated = jobs.dropna(subset=["posted_at"]).copy()
        notes: list[str] = []
        if dated.empty:
            return AnalysisResult(self.name, notes=["No postings have a posting date."])

        # Monday of the week each posting belongs to.
        dated["week_start"] = dated["posted_at"].dt.to_period("W").dt.start_time

        last_week = dated["week_start"].max()
        if self._drop_partial and dated["posted_at"].max().normalize() < last_week + pd.Timedelta(days=6):
            dated = dated[dated["week_start"] < last_week]
            notes.append(f"The latest week (starting {last_week:%d %b %Y}) is incomplete and was left out.")
        if dated.empty:
            return AnalysisResult(self.name, notes=notes + ["Not enough complete weeks."])

        # Count per week and fill weeks with no postings with 0.
        all_weeks = pd.date_range(dated["week_start"].min(), dated["week_start"].max(), freq="7D")
        weekly = (dated.groupby("week_start").size().reindex(all_weeks, fill_value=0)
                  .rename("postings").rename_axis("week_start").reset_index())
        weekly["wow_change_pct"] = (weekly["postings"].pct_change() * 100).round(1)

        long = self.explode_skills(dated, ["week_start"])
        top_skills = long["skill"].value_counts().head(self._top_n).index.tolist()
        weekly_skill = (
            long[long["skill"].isin(top_skills)].groupby(["week_start", "skill"])["id"]
            .nunique().rename("postings").reset_index()
        )

        tables = {"weekly_postings": weekly, "weekly_skill_counts": weekly_skill}
        summary = {"weeks": int(len(weekly)), "first_week": str(weekly["week_start"].min().date()),
                   "last_week": str(weekly["week_start"].max().date())}

        if len(all_weeks) >= 2:
            latest, previous = all_weeks[-1], all_weeks[-2]
            pivot = weekly_skill.pivot(index="skill", columns="week_start", values="postings").fillna(0)
            pivot = pivot.reindex(columns=all_weeks, fill_value=0)
            trend = pd.DataFrame({
                "skill": pivot.index,
                "previous_week": pivot[previous].astype(int).values,
                "latest_week": pivot[latest].astype(int).values,
            })
            trend["change"] = trend["latest_week"] - trend["previous_week"]
            trend["change_pct"] = ((trend["change"] / trend["previous_week"].where(trend["previous_week"] > 0)) * 100).round(1)
            tables["skill_trend"] = trend.sort_values("change", ascending=False).reset_index(drop=True)
            summary["latest_week_postings"] = int(weekly["postings"].iloc[-1])
            summary["latest_wow_change_pct"] = (
                None if pd.isna(weekly["wow_change_pct"].iloc[-1]) else float(weekly["wow_change_pct"].iloc[-1]))
        else:
            notes.append("Only one week of data: week-on-week change needs at least two weeks.")
        return AnalysisResult(self.name, tables=tables, summary=summary, notes=notes)
