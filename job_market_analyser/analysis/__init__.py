"""Analyzers: every class extends the abstract ``Analyzer``."""

from job_market_analyser.analysis.base import AnalysisResult, Analyzer
from job_market_analyser.analysis.correlation import CorrelationAnalyzer
from job_market_analyser.analysis.hypothesis import HypothesisTestAnalyzer
from job_market_analyser.analysis.salary_stats import SalaryAnalyzer
from job_market_analyser.analysis.skill_demand import SkillDemandAnalyzer
from job_market_analyser.analysis.trends import TrendAnalyzer

__all__ = [
    "AnalysisResult", "Analyzer", "CorrelationAnalyzer", "HypothesisTestAnalyzer",
    "SalaryAnalyzer", "SkillDemandAnalyzer", "TrendAnalyzer",
]
