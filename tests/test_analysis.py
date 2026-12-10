import pandas as pd
import pytest

from job_market_analyser.analysis import (
    Analyzer, CorrelationAnalyzer, HypothesisTestAnalyzer, SalaryAnalyzer,
    SkillDemandAnalyzer, TrendAnalyzer,
)
from job_market_analyser.errors import AnalysisError

ALL = [SkillDemandAnalyzer(), SalaryAnalyzer(), TrendAnalyzer(), CorrelationAnalyzer(), HypothesisTestAnalyzer()]


def test_demo_data_size(demo_frame):
    assert len(demo_frame) == 600 and demo_frame["skills"].str.len().min() >= 1


def test_all_analyzers_share_one_interface(demo_frame):
    for analyzer in ALL:  # polymorphism: the same call works for all five
        assert isinstance(analyzer, Analyzer)
        result = analyzer.run(demo_frame)
        assert result.name == analyzer.name and result.tables


def test_skill_demand(demo_frame, extractor):
    result = SkillDemandAnalyzer(extractor.categories).run(demo_frame)
    table = result.tables["skill_frequency"]
    assert table["postings"].is_monotonic_decreasing
    assert table["share_pct"].between(0, 100).all()
    assert result.summary["total_jobs"] == 600
    assert table.loc[0, "skill"] == result.summary["top_skill"]


def test_skill_demand_counts_exactly(extractor):
    frame = pd.DataFrame({"id": [1, 2, 3], "skills": [["SQL", "Python"], ["SQL"], []]})
    table = SkillDemandAnalyzer().run(frame).tables["skill_frequency"]
    assert dict(zip(table["skill"], table["postings"])) == {"SQL": 2, "Python": 1}
    assert table.set_index("skill").loc["SQL", "share_pct"] == 66.7


def test_salary_stats(demo_frame):
    result = SalaryAnalyzer().run(demo_frame)
    s = result.summary
    assert 0 < s["coverage_pct"] < 100 and s["usable_salaries"] <= s["with_salary"]
    assert s["q1"] <= s["median"] <= s["q3"] and s["min"] <= s["median"] <= s["max"]
    assert "by_category" in result.tables


def test_salary_outliers_are_excluded():
    frame = pd.DataFrame({"id": range(4), "category": ["A"] * 4, "skills": [[]] * 4,
                          "salary_min": [1, 1, 1, 1], "salary_annual_usd": [50_000, 60_000, 5.0, 9e9]})
    result = SalaryAnalyzer().run(frame)
    assert result.summary["usable_salaries"] == 2
    assert any("excluded" in n for n in result.notes)


def test_trends_have_continuous_weeks_and_sensible_change(demo_frame):
    result = TrendAnalyzer().run(demo_frame)
    weekly = result.tables["weekly_postings"]
    assert len(weekly) == 12 and weekly["postings"].sum() == len(demo_frame)
    assert (weekly["week_start"].diff().dropna() == pd.Timedelta(days=7)).all()
    trend = result.tables["skill_trend"]
    assert (trend["change"] == trend["latest_week"] - trend["previous_week"]).all()


def test_partial_last_week_is_dropped():
    frame = pd.DataFrame({"id": [1, 2, 3], "skills": [["SQL"]] * 3,
                          "posted_at": pd.to_datetime(["2026-10-05", "2026-10-12", "2026-10-13"])})
    result = TrendAnalyzer().run(frame)
    assert len(result.tables["weekly_postings"]) == 1
    assert any("incomplete" in n for n in result.notes)


def test_correlation_matrix_properties(demo_frame):
    result = CorrelationAnalyzer().run(demo_frame)
    corr = result.tables["correlation_matrix"]
    assert (corr.values.diagonal() == 1).all() and (corr == corr.T).all().all()
    assert corr.abs().max().max() <= 1
    pairs = result.tables["top_pairs"]
    assert pairs["phi"].is_monotonic_decreasing


def test_perfect_correlation_is_one():
    frame = pd.DataFrame({"id": range(20), "skills": [["A", "B"], []] * 10})
    pairs = CorrelationAnalyzer(min_postings=5).run(frame).tables["top_pairs"]
    assert pairs.loc[0, "phi"] == 1.0


def test_hypothesis_tests_on_demo_data(demo_frame):
    result = HypothesisTestAnalyzer().run(demo_frame)
    s = result.summary
    assert s["kw_significant"] and 0 <= s["kw_p"] < 0.05 and 0 < s["kw_epsilon_sq"] <= 1
    pairwise = result.tables["pairwise"]
    assert (pairwise["p_adjusted"] >= pairwise["p_raw"]).all() and pairwise["p_adjusted"].max() <= 1


def test_hypothesis_needs_two_groups():
    frame = pd.DataFrame({"id": range(6), "category": ["A"] * 6, "skills": [[]] * 6,
                          "salary_annual_usd": [50_000.0] * 6})
    result = HypothesisTestAnalyzer().run(frame)
    assert "kw_p" not in result.summary and any("skipped" in n for n in result.notes)


def test_missing_columns_and_empty_input():
    with pytest.raises(AnalysisError):
        SkillDemandAnalyzer().run(pd.DataFrame({"foo": [1]}))
    result = SkillDemandAnalyzer().run(pd.DataFrame({"id": [], "skills": []}))
    assert result.notes and not result.tables


def test_new_analyzer_needs_only_one_subclass(demo_frame):
    """Open/closed principle in action: a brand-new analysis in 5 lines."""
    class CountByCountry(Analyzer):
        name = "Country counts"
        required_columns = ("country",)
        def _analyse(self, jobs):
            from job_market_analyser.analysis import AnalysisResult
            return AnalysisResult(self.name, tables={"n": jobs["country"].value_counts().reset_index()})
    assert not CountByCountry().run(demo_frame).tables["n"].empty
