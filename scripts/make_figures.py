#!/usr/bin/env python3
"""Create the figures used in the report from whatever is in the database.

Run after collecting data:   python scripts/make_figures.py
Result charts are rebuilt from YOUR database, so the report can show live
results. The three design diagrams (architecture, classes, database) are drawn
here too so that the whole report is reproducible.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from job_market_analyser.analysis import (
    CorrelationAnalyzer, HypothesisTestAnalyzer, SalaryAnalyzer, SkillDemandAnalyzer, TrendAnalyzer)
from job_market_analyser.config import Settings
from job_market_analyser.skills import SkillExtractor
from job_market_analyser.storage import open_store

OUT = Path(__file__).resolve().parent.parent / "docs" / "figures"
BLUE, GREEN, ORANGE, GREY = "#2b6cb0", "#2f855a", "#dd6b20", "#4a5568"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


# ------------------------------------------------------------------ diagram helpers
def box(ax, x, y, w, h, title, lines=(), color=BLUE, fs=8.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.08",
                                fc="white", ec=color, lw=1.6))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.42), w, 0.42, boxstyle="round,pad=0.01,rounding_size=0.08",
                                fc=color, ec=color))
    ax.text(x + w / 2, y + h - 0.21, title, ha="center", va="center", color="white", fontsize=fs + 0.5, weight="bold")
    for i, line in enumerate(lines):
        ax.text(x + 0.12, y + h - 0.68 - i * 0.3, line, ha="left", va="center", fontsize=fs - 0.5, color="#1a202c")


def arrow(ax, p1, p2, style="->", color=GREY, ls="-"):
    ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle=style, color=color, lw=1.4, ls=ls))


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def auto(ax, x, y, w, title, lines, color, fs=8):
    """Box whose height fits its text. Returns the height."""
    h = 0.55 + 0.28 * len(lines)
    box(ax, x, y, w, h, title, lines, color, fs)
    return h


def architecture():
    fig, ax = canvas(9.3, 3.9)
    stages = [
        ("1 Sources", ["Remotive API", "ReliefWeb API", "CSV sample file", "Local board (HTML)"], ORANGE),
        ("2 Cleaning", ["Job validation", "salary parser", "category mapping", "skill extractor"], ORANGE),
        ("3 Storage", ["SQLite or PostgreSQL", "jobs / skills /", "job_skills / runs", "duplicate check"], GREEN),
        ("4 Analysis", ["skill demand", "salary statistics", "weekly trends", "pairs + hypothesis tests"], BLUE),
        ("5 Dashboard", ["Streamlit filters", "interactive charts", "CSV / Excel /", "Markdown export"], GREEN),
    ]
    w, gap = 1.6, 0.275
    for i, (title, lines, color) in enumerate(stages):
        x = 0.1 + i * (w + gap)
        auto(ax, x, 1.55, w, title, lines, color, 8)
        if i:
            arrow(ax, (x - gap + 0.02, 2.75), (x - 0.02, 2.75))
    box(ax, 0.1, 0.45, 9.1, 0.85, "Pipeline (coordinator)", [], BLUE)
    ax.text(4.65, 0.62, "collect() -> extract skills -> store      |      analyse() -> results      |      run weekly by cron / Task Scheduler",
            ha="center", fontsize=7.5)
    box(ax, 0.1, -0.5, 9.1, 0.85, "Supporting modules", [], GREY)
    ax.text(4.65, -0.33, "config  |  logging  |  custom exceptions  |  pytest unit tests  |  rate limiting and robots.txt checks",
            ha="center", fontsize=7.5)
    ax.set_ylim(-0.6, 3.9)
    fig.savefig(OUT / "architecture.png", dpi=200, bbox_inches="tight"); plt.close(fig)


def class_diagram():
    fig, ax = canvas(9, 6.3)

    def tall(x, y, w, title, lines, color, fs=8):
        h = 0.55 + 0.28 * len(lines)
        box(ax, x, y, w, h, title, lines, color, fs)
        return h

    # --- left tree: sources
    tall(0.9, 4.7, 2.7, "«abstract» JobSource",
         ["+ collect()   (template method)", "+ fetch_raw()   {abstract}", "+ parse(raw)   {abstract}"], ORANGE)
    names = ["RemotiveSource", "ReliefWebSource", "CSVSource", "HtmlBoardSource"]
    for i, n in enumerate(names):
        x = 0.05 + i * 1.08
        box(ax, x, 3.45, 1.02, 0.5, n.replace("Source", "\nSource"), [], ORANGE, 6.2)
        arrow(ax, (x + 0.51, 3.95), (2.25, 4.7), "-|>")
    # --- right tree: analyzers
    tall(5.6, 4.7, 3.2, "«abstract» Analyzer",
         ["+ run(jobs)   (validates, then calls)", "+ _analyse(jobs)   {abstract}"], BLUE)
    anames = ["SkillDemand\nAnalyzer", "Salary\nAnalyzer", "Trend\nAnalyzer", "Correlation\nAnalyzer", "HypothesisTest\nAnalyzer"]
    for i, n in enumerate(anames):
        x = 4.55 + i * 0.88
        box(ax, x, 3.45, 0.84, 0.5, n, [], BLUE, 5.2)
        arrow(ax, (x + 0.42, 3.95), (7.2, 4.7), "-|>")
    # --- bottom row
    tall(0.1, 0.45, 2.6, "Pipeline", ["- _sources: list[JobSource]", "- _analyzers: list[Analyzer]", "- _store: JobStore", "+ collect() / analyse() / run()"], GREEN)
    tall(3.3, 1.55, 2.5, "JobStore", ["- _conn", "+ add_jobs()", "+ load_dataframe()", "+ top_skills()"], GREEN)
    tall(3.3, 0.1, 2.5, "PostgresJobStore", ["overrides _open_connection"], GREEN)
    arrow(ax, (4.55, 0.1 + 0.83), (4.55, 1.55), "-|>")
    arrow(ax, (2.7, 1.3), (3.3, 2.0), "->")
    tall(6.3, 0.45, 2.5, "Job", ["- _title, _company ...", "- _salary_min / _max", "+ fingerprint (property)", "+ set_skills()"], GREY)
    ax.text(6.3, 0.15, "Closed arrow head: inheritance.\nOpen arrow: uses / holds.\nPipeline depends only on the\nabstract types (polymorphism).",
            fontsize=7, color=GREY, va="top")
    ax.set_ylim(0, 6.3)
    fig.savefig(OUT / "class_diagram.png", dpi=200, bbox_inches="tight"); plt.close(fig)


def er_diagram():
    fig, ax = canvas(9.2, 3.5)
    auto(ax, 0.1, 0.2, 3.3, "jobs", ["PK id", "source + source_id  (UNIQUE pair)", "fingerprint  (UNIQUE)", "title, company, category",
                                    "location, country, url", "posted_at, collected_at", "salary_min, salary_max,", "salary_currency, salary_period,", "salary_annual_usd"], BLUE)
    auto(ax, 4.1, 1.4, 1.9, "job_skills", ["PK, FK job_id", "PK, FK skill_id"], GREEN)
    auto(ax, 6.9, 1.4, 2.2, "skills", ["PK id", "name  (UNIQUE)"], ORANGE)
    auto(ax, 4.1, 0.1, 5.0, "runs", ["PK id,  source,  started_at,  finished_at", "status, fetched, inserted, duplicates, message"], GREY)
    arrow(ax, (4.1, 2.1), (3.4, 2.1), "->"); arrow(ax, (6.0, 2.1), (6.9, 2.1), "<-")
    ax.text(3.6, 2.2, "N", fontsize=8); ax.text(6.4, 2.2, "N", fontsize=8)
    ax.text(5.0, 2.95, "many-to-many: a job lists several skills,\na skill appears in many jobs", ha="center", fontsize=7.5, color=GREY)
    fig.savefig(OUT / "er_diagram.png", dpi=200, bbox_inches="tight"); plt.close(fig)


# ------------------------------------------------------------------ result charts
def results(frame, extractor):
    skills = SkillDemandAnalyzer(extractor.categories).run(frame).tables["skill_frequency"].head(12)
    fig, ax = plt.subplots(figsize=(5.2, 3.3))
    ax.barh(skills["skill"][::-1], skills["share_pct"][::-1], color=BLUE)
    ax.set_xlabel("% of postings mentioning the skill")
    fig.savefig(OUT / "fig_top_skills.png", dpi=200, bbox_inches="tight"); plt.close(fig)

    usable = frame[frame["salary_annual_usd"].between(1_000, 1_000_000)]
    order = usable.groupby("category")["salary_annual_usd"].median().sort_values().index
    groups = [usable.loc[usable["category"] == c, "salary_annual_usd"] / 1000 for c in order]
    keep = [(c, g) for c, g in zip(order, groups) if len(g) >= 5]
    fig, ax = plt.subplots(figsize=(5.2, 3.3))
    ax.boxplot([g for _, g in keep], orientation="horizontal", tick_labels=[c for c, _ in keep], patch_artist=True,
               boxprops=dict(facecolor="#bee3f8"), medianprops=dict(color=ORANGE, lw=2))
    ax.set_xlabel("Advertised salary (USD thousand per year)")
    fig.savefig(OUT / "fig_salary_box.png", dpi=200, bbox_inches="tight"); plt.close(fig)

    trend = TrendAnalyzer().run(frame)
    weekly = trend.tables["weekly_postings"]
    fig, ax = plt.subplots(figsize=(5.2, 3.0))
    ax.plot(weekly["week_start"], weekly["postings"], marker="o", color=GREEN)
    ax.set_ylabel("Postings per week"); ax.tick_params(axis="x", rotation=30)
    fig.savefig(OUT / "fig_weekly.png", dpi=200, bbox_inches="tight"); plt.close(fig)

    corr = CorrelationAnalyzer(top_n=12).run(frame).tables["correlation_matrix"]
    fig, ax = plt.subplots(figsize=(5.2, 4.2))
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)), corr.columns, rotation=60, ha="right", fontsize=7)
    ax.set_yticks(range(len(corr)), corr.index, fontsize=7)
    fig.colorbar(im, ax=ax, label="phi")
    fig.savefig(OUT / "fig_corr.png", dpi=200, bbox_inches="tight"); plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    architecture(); class_diagram(); er_diagram()
    settings = Settings.from_env()
    with open_store(settings.database_url) as store:
        frame = store.load_dataframe()
    if frame.empty:
        print("Database is empty: diagrams made, result charts skipped (run run_pipeline.py first).")
        return
    results(frame, SkillExtractor.from_file(settings.skills_file))
    print(f"Figures written to {OUT}")


if __name__ == "__main__":
    main()
