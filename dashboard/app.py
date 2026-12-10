"""Streamlit dashboard for the Job Market Analyser.

Run from the project folder with:   streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Streamlit puts THIS folder on the import path, not the project root,
# so we add the root ourselves to be able to import job_market_analyser.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import plotly.express as px
import streamlit as st

from job_market_analyser.analysis import (
    CorrelationAnalyzer, HypothesisTestAnalyzer, SalaryAnalyzer, SkillDemandAnalyzer, TrendAnalyzer,
)
from job_market_analyser.config import Settings
from job_market_analyser.errors import JobMarketError
from job_market_analyser.exporter import ReportExporter
from job_market_analyser.filters import JobFilter
from job_market_analyser.pipeline import build_pipeline
from job_market_analyser.skills import SkillExtractor
from job_market_analyser.storage import open_store

settings = Settings.from_env()
st.set_page_config(page_title="Job Market Analyser", page_icon="📊", layout="wide")


# ----------------------------------------------------------------- data access
@st.cache_data(show_spinner="Loading jobs...")
def load_jobs(database_url: str, refresh: int) -> pd.DataFrame:
    """Read all jobs. ``refresh`` only exists to bust the cache after a collection run."""
    with open_store(database_url) as store:
        return store.load_dataframe()


@st.cache_resource
def get_extractor() -> SkillExtractor:
    return SkillExtractor.from_file(settings.skills_file)


def money(value) -> str:
    return "n/a" if value is None or pd.isna(value) else f"${value:,.0f}"


# --------------------------------------------------------------------- sidebar
st.sidebar.title("📊 Job Market Analyser")
if "refresh" not in st.session_state:
    st.session_state.refresh = 0

with st.sidebar.expander("Data source & collection", expanded=False):
    database_url = st.text_input("Database URL", settings.database_url)
    chosen_sources = st.multiselect("Collect from", ["csv", "remotive", "reliefweb", "board"], default=["csv"],
                                    help="'csv' loads the bundled demo data. Live sources respect rate limits.")
    force = st.checkbox("Ignore minimum interval")
    if st.button("Run collection now"):
        try:
            with open_store(database_url) as store:
                reports = build_pipeline(store, settings, chosen_sources).collect(force=force)
            for r in reports:
                (st.success if r.status == "ok" else st.warning)(
                    f"{r.source}: {r.status} - fetched {r.fetched}, new {r.inserted}, "
                    f"duplicates {r.duplicates} {r.message}")
            st.session_state.refresh += 1
        except JobMarketError as exc:
            st.error(f"Collection failed: {exc}")

try:
    jobs = load_jobs(database_url, st.session_state.refresh)
except JobMarketError as exc:
    st.error(f"Cannot open the database: {exc}")
    st.stop()

if jobs.empty:
    st.title("Job Market Analyser")
    st.info("The database is empty. Open **Data source & collection** in the sidebar, choose **csv** "
            "and press **Run collection now** to load the demo data.")
    st.stop()

st.sidebar.header("Filters")
min_day, max_day = jobs["posted_at"].min().date(), jobs["posted_at"].max().date()
picked = st.sidebar.date_input("Posted between", (min_day, max_day), min_value=min_day, max_value=max_day)
date_from, date_to = (picked if isinstance(picked, tuple) and len(picked) == 2 else (min_day, max_day))
countries_all = sorted(jobs["country"].replace("", "Not specified").fillna("Not specified").unique())
all_skills = sorted({s for lst in jobs["skills"] for s in lst})

job_filter = JobFilter(
    date_from=date_from, date_to=date_to,
    sources=st.sidebar.multiselect("Source", sorted(jobs["source"].unique())),
    categories=st.sidebar.multiselect("Category", sorted(jobs["category"].unique())),
    countries=st.sidebar.multiselect("Country", countries_all),
    skills=st.sidebar.multiselect("Must mention skill(s)", all_skills),
    match_all_skills=st.sidebar.radio("Skill match", ["Any of them", "All of them"], horizontal=True) == "All of them",
    keyword=st.sidebar.text_input("Title contains"),
)
filtered = job_filter.apply(jobs)
if filtered.empty:
    st.warning("No postings match these filters. Relax a filter in the sidebar.")
    st.stop()

extractor = get_extractor()
skill_result = SkillDemandAnalyzer(extractor.categories).run(filtered)
salary_result = SalaryAnalyzer().run(filtered)
sal = salary_result.summary

# ------------------------------------------------------------------- headline
st.title("Job Market Analyser")
if filtered["source"].str.endswith("_sample").all():
    st.info("You are looking at **synthetic demo data** (bundled sample file), not real adverts.")
cols = st.columns(5)
cols[0].metric("Postings", f"{len(filtered):,}")
cols[1].metric("Companies", f"{filtered['company'].nunique():,}")
cols[2].metric("Median salary (USD/yr)", money(sal.get("median")))
cols[3].metric("Salary coverage", f"{sal.get('coverage_pct', 0)}%")
cols[4].metric("Distinct skills", skill_result.summary.get("distinct_skills", 0))

tabs = st.tabs(["Overview", "Skills", "Salaries", "Trends", "Skill pairs", "Statistical tests", "Data & export"])

# ---------------------------------------------------------------------- tabs
with tabs[0]:
    left, right = st.columns(2)
    by_source = filtered["source"].value_counts().rename_axis("source").reset_index(name="postings")
    left.plotly_chart(px.bar(by_source, x="source", y="postings", title="Postings by source"), width="stretch")
    by_cat = filtered["category"].value_counts().rename_axis("category").reset_index(name="postings")
    right.plotly_chart(px.bar(by_cat, x="postings", y="category", orientation="h",
                              title="Postings by category").update_yaxes(autorange="reversed"), width="stretch")
    st.caption("Remotive jobs: credit and link to remotive.com. ReliefWeb jobs: reliefweb.int (UN OCHA).")

with tabs[1]:
    top_n = st.slider("How many skills to show", 5, 30, 15)
    table = skill_result.tables["skill_frequency"].head(top_n)
    st.plotly_chart(px.bar(table, x="share_pct", y="skill", color="category", orientation="h",
                           labels={"share_pct": "% of postings mentioning the skill"},
                           category_orders={"skill": table["skill"].tolist()},
                           title=f"Top {top_n} skills").update_yaxes(autorange="reversed"), width="stretch")
    st.dataframe(skill_result.tables["skill_frequency"], hide_index=True, width="stretch")

with tabs[2]:
    for note in salary_result.notes:
        st.caption(note)
    usable = filtered[filtered["salary_annual_usd"].between(1_000, 1_000_000)]
    if usable.empty:
        st.info("No usable salaries in the current selection.")
    else:
        a, b = st.columns(2)
        a.plotly_chart(px.histogram(usable, x="salary_annual_usd", nbins=30,
                                    labels={"salary_annual_usd": "Annual salary (USD)"},
                                    title="Distribution of advertised salaries"), width="stretch")
        b.plotly_chart(px.box(usable, x="category", y="salary_annual_usd",
                              labels={"salary_annual_usd": "Annual salary (USD)"},
                              title="Salary by category").update_xaxes(tickangle=30), width="stretch")
        st.write("**Summary statistics (USD per year)**")
        st.dataframe(pd.DataFrame([sal]).T.rename(columns={0: "value"}), width="stretch")
        st.write("**Median salary by category**")
        st.dataframe(salary_result.tables["by_category"], hide_index=True, width="stretch")
        if not salary_result.tables["by_skill"].empty:
            st.write("**Median salary by required skill (5+ salaries)**")
            st.dataframe(salary_result.tables["by_skill"], hide_index=True, width="stretch")

with tabs[3]:
    trend = TrendAnalyzer().run(filtered)
    for note in trend.notes:
        st.caption(note)
    if "weekly_postings" in trend.tables:
        weekly = trend.tables["weekly_postings"]
        st.plotly_chart(px.line(weekly, x="week_start", y="postings", markers=True,
                                title="Postings per week"), width="stretch")
        st.dataframe(weekly, hide_index=True, width="stretch")
        wanted = st.multiselect("Skills to plot", sorted(trend.tables["weekly_skill_counts"]["skill"].unique()),
                                default=sorted(trend.tables["weekly_skill_counts"]["skill"].unique())[:4])
        weekly_skill = trend.tables["weekly_skill_counts"]
        st.plotly_chart(px.line(weekly_skill[weekly_skill["skill"].isin(wanted)], x="week_start", y="postings",
                                color="skill", markers=True, title="Weekly demand by skill"), width="stretch")
        if "skill_trend" in trend.tables:
            st.write("**Week-on-week change (latest complete week vs the week before)**")
            st.dataframe(trend.tables["skill_trend"], hide_index=True, width="stretch")

with tabs[4]:
    corr = CorrelationAnalyzer().run(filtered)
    if "correlation_matrix" not in corr.tables:
        st.info(" ".join(corr.notes))
    else:
        st.plotly_chart(px.imshow(corr.tables["correlation_matrix"], zmin=-1, zmax=1, aspect="auto",
                                  color_continuous_scale="RdBu_r",
                                  title="Skill co-occurrence (phi coefficient)"), width="stretch")
        st.caption(corr.notes[0])
        st.dataframe(corr.tables["top_pairs"].head(20), hide_index=True, width="stretch")

with tabs[5]:
    tests = HypothesisTestAnalyzer().run(filtered)
    for note in tests.notes:
        st.markdown(f"- {note}")
    if "pairwise" in tests.tables:
        st.write("**Pairwise comparisons (Mann-Whitney U, Bonferroni-adjusted)**")
        st.dataframe(tests.tables["pairwise"], hide_index=True, width="stretch")

with tabs[6]:
    show = filtered.drop(columns=["description"]).assign(skills=filtered["skills"].apply(", ".join))
    st.dataframe(show, hide_index=True, width="stretch",
                 column_config={"url": st.column_config.LinkColumn("url")})
    exporter = ReportExporter(settings.output_dir)
    all_results = [skill_result, salary_result, TrendAnalyzer().run(filtered),
                   CorrelationAnalyzer().run(filtered), HypothesisTestAnalyzer().run(filtered)]
    c1, c2, c3 = st.columns(3)
    c1.download_button("⬇ Jobs (CSV)", exporter.jobs_to_csv_bytes(filtered), "jobs.csv", "text/csv")
    c2.download_button("⬇ Full report (Excel)", exporter.to_excel_bytes(all_results, filtered), "job_market_report.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    c3.download_button("⬇ Summary (Markdown)", exporter.to_markdown(all_results), "summary.md", "text/markdown")
