"""Hypothesis tests on salaries (non-parametric, because salaries are skewed)."""

from __future__ import annotations

from itertools import combinations

import pandas as pd
from scipy import stats

from job_market_analyser.analysis.base import AnalysisResult, Analyzer


class HypothesisTestAnalyzer(Analyzer):
    name = "Hypothesis tests"
    required_columns = ("id", "category", "skills", "salary_annual_usd")

    def __init__(self, alpha: float = 0.05, min_group: int = 5,
                 lower: float = 1_000, upper: float = 1_000_000) -> None:
        self._alpha = alpha
        self._min_group = min_group
        self._lower, self._upper = lower, upper

    def _analyse(self, jobs: pd.DataFrame) -> AnalysisResult:
        usable = jobs[jobs["salary_annual_usd"].between(self._lower, self._upper)]
        tables: dict[str, pd.DataFrame] = {}
        summary: dict = {"alpha": self._alpha}
        notes: list[str] = []

        # ---- Test 1: do salaries differ between categories? (Kruskal-Wallis)
        groups = {c: g["salary_annual_usd"].to_numpy()
                  for c, g in usable.groupby("category") if len(g) >= self._min_group}
        skipped = sorted(set(usable["category"]) - set(groups))
        if skipped:
            notes.append(f"Categories with fewer than {self._min_group} salaries were excluded: "
                         + ", ".join(skipped) + ".")
        if len(groups) >= 2:
            h_stat, p_value = stats.kruskal(*groups.values())
            n = sum(len(v) for v in groups.values())
            epsilon_sq = h_stat * (n + 1) / (n ** 2 - 1)  # effect size, between 0 and 1
            summary.update({"kw_H": round(float(h_stat), 3), "kw_p": float(p_value),
                            "kw_df": len(groups) - 1, "kw_n": n,
                            "kw_epsilon_sq": round(float(epsilon_sq), 3),
                            "kw_significant": bool(p_value < self._alpha)})
            notes.append(self._explain_kw(summary))
            tables["pairwise"] = self._pairwise(groups)
        else:
            notes.append("Kruskal-Wallis test skipped: need salaries in at least two categories.")

        # ---- Test 2: do postings that list more skills pay more? (Spearman)
        with_skills = usable.assign(n_skills=usable["skills"].str.len())
        if len(with_skills) >= 10 and with_skills["n_skills"].nunique() > 1:
            rho, p_rho = stats.spearmanr(with_skills["n_skills"], with_skills["salary_annual_usd"])
            summary.update({"spearman_rho": round(float(rho), 3), "spearman_p": float(p_rho),
                            "spearman_n": int(len(with_skills)),
                            "spearman_significant": bool(p_rho < self._alpha)})
            direction = "positive" if rho > 0 else "negative"
            verdict = "is" if p_rho < self._alpha else "is not"
            notes.append(f"Spearman correlation between the number of skills listed and salary: "
                         f"rho = {rho:.2f} (p = {p_rho:.3g}). The {direction} relationship {verdict} "
                         f"statistically significant at alpha = {self._alpha}.")
        else:
            notes.append("Spearman test skipped: not enough salary data.")
        return AnalysisResult(self.name, tables=tables, summary=summary, notes=notes)

    def _explain_kw(self, s: dict) -> str:
        decision = "Reject" if s["kw_significant"] else "Fail to reject"
        meaning = ("Median salaries differ between at least two categories."
                   if s["kw_significant"] else "There is no evidence that salaries differ by category.")
        return (f"Kruskal-Wallis: H({s['kw_df']}) = {s['kw_H']}, p = {s['kw_p']:.3g}, "
                f"epsilon-squared = {s['kw_epsilon_sq']} (n = {s['kw_n']}). "
                f"{decision} H0 (all categories share the same salary distribution) at "
                f"alpha = {self._alpha}. {meaning}")

    def _pairwise(self, groups: dict) -> pd.DataFrame:
        """Mann-Whitney U for every pair, with Bonferroni correction."""
        pairs = list(combinations(sorted(groups), 2))
        rows = []
        for a, b in pairs:
            u_stat, p_raw = stats.mannwhitneyu(groups[a], groups[b], alternative="two-sided")
            n1, n2 = len(groups[a]), len(groups[b])
            rows.append({
                "category_a": a, "category_b": b, "n_a": n1, "n_b": n2,
                "median_a": round(float(pd.Series(groups[a]).median()), 0),
                "median_b": round(float(pd.Series(groups[b]).median()), 0),
                "U": float(u_stat), "p_raw": float(p_raw),
                # rank-biserial correlation: +1 means A is always higher than B
                "effect_r": round(2 * float(u_stat) / (n1 * n2) - 1, 3),
            })
        table = pd.DataFrame(rows)
        table["p_adjusted"] = (table["p_raw"] * len(pairs)).clip(upper=1.0)
        table["significant"] = table["p_adjusted"] < self._alpha
        return table.sort_values("p_adjusted").reset_index(drop=True)
