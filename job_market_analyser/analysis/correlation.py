"""Which skills tend to be requested together? (phi / Pearson correlation)"""

from __future__ import annotations

import numpy as np
import pandas as pd

from job_market_analyser.analysis.base import AnalysisResult, Analyzer


class CorrelationAnalyzer(Analyzer):
    name = "Skill co-occurrence"
    required_columns = ("id", "skills")

    def __init__(self, top_n: int = 15, min_postings: int = 10) -> None:
        self._top_n = top_n
        self._min_postings = min_postings

    def _analyse(self, jobs: pd.DataFrame) -> AnalysisResult:
        counts = self.explode_skills(jobs)["skill"].value_counts()
        chosen = counts[counts >= self._min_postings].head(self._top_n).index.tolist()
        if len(chosen) < 2:
            return AnalysisResult(self.name, notes=[
                f"Need at least two skills with {self._min_postings}+ postings."])

        # 0/1 matrix: one row per job, one column per skill.
        matrix = pd.DataFrame({s: jobs["skills"].apply(lambda lst, s=s: int(s in lst)) for s in chosen})
        matrix = matrix.loc[:, matrix.std() > 0]  # a skill in every (or no) job has no correlation
        corr = matrix.corr()  # Pearson on 0/1 data equals the phi coefficient

        rows = []
        names = list(corr.columns)
        for i, j in zip(*np.triu_indices(len(names), k=1)):
            both = int((matrix[names[i]] & matrix[names[j]]).sum())
            rows.append({"skill_a": names[i], "skill_b": names[j], "together": both,
                         "phi": round(float(corr.iloc[i, j]), 3)})
        pairs = pd.DataFrame(rows).sort_values("phi", ascending=False).reset_index(drop=True)
        return AnalysisResult(
            self.name,
            tables={"correlation_matrix": corr.round(3), "top_pairs": pairs},
            summary={"skills_compared": len(names)},
            notes=["phi near +1: skills usually appear together; near 0: unrelated; "
                   "negative: they tend to appear in different kinds of jobs."],
        )
