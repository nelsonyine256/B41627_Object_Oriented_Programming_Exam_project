#!/usr/bin/env python3
"""Command-line entry point: run the whole pipeline once.

Examples
--------
Demo with the bundled sample data::

    python run_pipeline.py --sources csv

Live collection, then export reports (run this weekly with cron / Task Scheduler)::

    python run_pipeline.py --sources remotive reliefweb --export
"""

from __future__ import annotations

import argparse
import sys

from job_market_analyser.config import Settings
from job_market_analyser.errors import JobMarketError
from job_market_analyser.exporter import ReportExporter
from job_market_analyser.logging_setup import setup_logging
from job_market_analyser.pipeline import build_pipeline
from job_market_analyser.storage import open_store


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Collect and analyse job postings.")
    parser.add_argument("--sources", nargs="+", default=["remotive", "reliefweb"],
                        choices=["remotive", "reliefweb", "csv", "board"],
                        help="which sources to collect from (default: remotive reliefweb)")
    parser.add_argument("--db", help="database URL (default: sqlite file in data/, or $DATABASE_URL)")
    parser.add_argument("--force", action="store_true", help="ignore the minimum-interval rule")
    parser.add_argument("--analyse-only", action="store_true", help="skip collection")
    parser.add_argument("--export", action="store_true", help="write Excel/CSV/Markdown reports")
    parser.add_argument("--log-level", help="DEBUG, INFO, WARNING or ERROR")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = Settings.from_env()
    setup_logging(args.log_level or settings.log_level, settings.log_dir)

    try:
        with open_store(args.db or settings.database_url) as store:
            pipeline = build_pipeline(store, settings, args.sources)
            if args.analyse_only:
                reports, results = [], pipeline.analyse()
            else:
                reports, results = pipeline.run(force=args.force)

            for r in reports:
                print(f"[{r.status.upper():7}] {r.source:<14} fetched={r.fetched:<4} "
                      f"new={r.inserted:<4} duplicates={r.duplicates:<4} {r.message}")
            print(f"Jobs in database: {store.count_jobs()}")
            print("Top skills:", ", ".join(f"{n} ({c})" for n, c in store.top_skills(8)))
            for result in results:
                for note in result.notes[:2]:
                    print(f"  - {result.name}: {note}")

            if args.export:
                paths = ReportExporter(settings.output_dir).export_all(results, store.load_dataframe())
                for kind, path in paths.items():
                    print(f"Wrote {kind}: {path}")
        return 0
    except JobMarketError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
