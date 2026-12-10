# Job Market Analyser

A Python system that **collects job postings** from several sources, **cleans and stores** them
(SQLite or PostgreSQL, with duplicate detection) and **analyses** them - skill demand, salary
statistics, weekly trends, skill co-occurrence and hypothesis tests - in an interactive
**Streamlit dashboard**. Built for *CSC8101 Object-Oriented Programming*, Uganda Christian University.

> The bundled `data/sample_jobs.csv` is **synthetic demo data** (all companies are fictional).
> It lets everything run offline. Use the live sources for real results.

## OOP design in one minute

| Principle | Where |
|---|---|
| Abstraction | `JobSource` and `Analyzer` are abstract base classes (`abc`) |
| Inheritance | `RemotiveSource`, `ReliefWebSource`, `CSVSource`, `HtmlBoardSource` extend `JobSource`; five analyzers extend `Analyzer`; `PostgresJobStore` extends `JobStore` |
| Polymorphism | `Pipeline` calls `collect()` / `run()` on any source or analyzer without knowing its type |
| Encapsulation | `Job`, `JobStore`, `Pipeline` keep data in private attributes and expose properties/methods |

Add a new source or analysis by writing **one new subclass** - no existing code changes.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python run_pipeline.py --sources csv       # load the demo data and analyse it
streamlit run dashboard/app.py             # open the dashboard
pytest                                     # run the tests
```

## Live data

```bash
export RELIEFWEB_APPNAME="your-approved-appname"      # https://apidoc.reliefweb.int/
export JMA_CONTACT="you@example.com"                  # sent in the User-Agent
python run_pipeline.py --sources remotive reliefweb --export
```

* **Remotive** (https://remotive.com/remote-jobs/api): free, no key. Terms: credit and link back to
  Remotive, do not re-post its jobs on other job sites, about 4 fetches/day. The pipeline enforces a
  6-hour minimum interval (`--force` overrides, please don't abuse it).
* **ReliefWeb** (API v2): every request needs a *pre-approved appname*. Without `RELIEFWEB_APPNAME`
  this source is skipped. ReliefWeb does not publish salaries.
* **Local board scraper** (optional, off by default): copy `config/local_board.example.json` to
  `config/local_board.json`, set the CSS selectors for ONE site and `"enabled": true`. It obeys
  `robots.txt`, waits between requests and stops if the layout changes. Read the site's terms first.
* If every live source fails, the pipeline falls back to the CSV sample so it always runs.

## PostgreSQL (optional)

```bash
pip install psycopg2-binary
export DATABASE_URL="postgresql://jma:your_password@localhost:5432/jobmarket"
python run_pipeline.py --sources csv
```
The same code runs on SQLite and PostgreSQL (`PostgresJobStore` overrides three small details).

## Schedule it weekly

* **Linux/macOS (cron)**: `crontab -e` then `0 6 * * 1 cd /path/to/job-market-analyser && .venv/bin/python run_pipeline.py --export`
* **Windows**: Task Scheduler -> Create Basic Task -> Weekly -> Start a program:
  `C:\path\.venv\Scripts\python.exe` with arguments `run_pipeline.py --export` and "Start in" the project folder.

## Project layout

```
job_market_analyser/   models.py (Job)  salary.py  skills.py  storage.py  pipeline.py  exporter.py ...
  sources/             base.py (abstract)  remotive.py  reliefweb.py  csv_source.py  html_board.py
  analysis/            base.py (abstract)  skill_demand.py  salary_stats.py  trends.py  correlation.py  hypothesis.py
dashboard/app.py       Streamlit dashboard
run_pipeline.py        command-line entry point
scripts/               generate_sample_data.py  make_figures.py
config/skills.json     editable skills dictionary
tests/                 pytest unit tests (90+)
```

## Limitations

Salary data is sparse and mixes currencies (approximate fixed exchange rates in `config.py`); skill
extraction is dictionary-based (it cannot find skills you did not list); postings reflect what the
sources publish, not the whole market. Statistical tests show association, not causation.
