"""Database layer: ``JobStore`` (SQLite) and ``PostgresJobStore`` (PostgreSQL).

Both classes expose the same methods. ``PostgresJobStore`` *inherits* from
``JobStore`` and only overrides the few things that differ between the two
databases (how to connect, the placeholder symbol, and the primary-key syntax).
That is inheritance and polymorphism doing real work.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from job_market_analyser.errors import StorageError
from job_market_analyser.models import Job
from job_market_analyser.utils import parse_datetime, utc_now

logger = logging.getLogger(__name__)

# {pk} is replaced by the database-specific "auto-numbering primary key" text.
_SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS jobs (
        id                 {pk},
        source             TEXT NOT NULL,
        source_id          TEXT NOT NULL,
        fingerprint        TEXT NOT NULL UNIQUE,
        title              TEXT NOT NULL,
        company            TEXT,
        category           TEXT,
        location           TEXT,
        country            TEXT,
        description        TEXT,
        url                TEXT,
        posted_at          TIMESTAMP,
        salary_min         DOUBLE PRECISION,
        salary_max         DOUBLE PRECISION,
        salary_currency    TEXT,
        salary_period      TEXT,
        salary_annual_usd  DOUBLE PRECISION,
        collected_at       TIMESTAMP NOT NULL,
        UNIQUE (source, source_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS skills (
        id    {pk},
        name  TEXT NOT NULL UNIQUE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS job_skills (
        job_id    INTEGER NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
        skill_id  INTEGER NOT NULL REFERENCES skills (id) ON DELETE CASCADE,
        PRIMARY KEY (job_id, skill_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS runs (
        id           {pk},
        source       TEXT NOT NULL,
        started_at   TIMESTAMP NOT NULL,
        finished_at  TIMESTAMP NOT NULL,
        status       TEXT NOT NULL,
        fetched      INTEGER NOT NULL DEFAULT 0,
        inserted     INTEGER NOT NULL DEFAULT 0,
        duplicates   INTEGER NOT NULL DEFAULT 0,
        message      TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_jobs_posted_at ON jobs (posted_at)",
    "CREATE INDEX IF NOT EXISTS idx_jobs_category ON jobs (category)",
]

_JOB_COLUMNS = [
    "source", "source_id", "fingerprint", "title", "company", "category", "location",
    "country", "description", "url", "posted_at", "salary_min", "salary_max",
    "salary_currency", "salary_period", "salary_annual_usd",
]


class JobStore:
    """Stores jobs, skills and pipeline runs in a SQLite file.

    The connection is private (``_conn``): other classes never touch SQL
    directly, they call methods such as ``add_jobs`` or ``load_dataframe``.
    """

    PLACEHOLDER = "?"  # SQLite writes parameters as ?
    PRIMARY_KEY = "INTEGER PRIMARY KEY AUTOINCREMENT"

    def __init__(self, target: str | Path = "data/jobs.db") -> None:
        self._target = str(target)
        self._conn = self._open_connection()
        self.initialise_schema()

    # ------------------------------------------------------- connection helpers
    def _open_connection(self) -> Any:
        """Open a SQLite connection (overridden by ``PostgresJobStore``)."""
        import sqlite3

        try:
            if self._target != ":memory:":
                Path(self._target).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self._target)
            conn.execute("PRAGMA foreign_keys = ON")  # SQLite needs this switched on
            return conn
        except (OSError, sqlite3.Error) as exc:
            raise StorageError(f"Cannot open database {self._target}: {exc}") from exc

    def _sql(self, query: str) -> str:
        """Swap our neutral ``?`` placeholders for the database's own symbol."""
        return query.replace("?", self.PLACEHOLDER)

    def _execute(self, query: str, params: Iterable[Any] = ()):
        """Run one SQL statement with parameters (never string-formatted!)."""
        cursor = self._conn.cursor()
        try:
            cursor.execute(self._sql(query), tuple(params))
            return cursor
        except Exception as exc:  # driver-specific errors differ, so catch broadly
            self._conn.rollback()
            raise StorageError(f"Database error: {exc}") from exc

    def initialise_schema(self) -> None:
        """Create the tables if they do not exist yet."""
        for statement in _SCHEMA:
            self._execute(statement.format(pk=self.PRIMARY_KEY))
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "JobStore":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    # -------------------------------------------------------------------- writes
    def add_job(self, job: Job, _commit: bool = True) -> bool:
        """Insert one job. Returns True if stored, False if it was a duplicate.

        ``ON CONFLICT DO NOTHING`` makes the database skip rows that break a
        UNIQUE rule (same fingerprint, or same source + source_id).
        """
        row = job.to_row()
        columns = ", ".join(_JOB_COLUMNS + ["collected_at"])
        marks = ", ".join("?" for _ in range(len(_JOB_COLUMNS) + 1))
        query = (
            f"INSERT INTO jobs ({columns}) VALUES ({marks}) "
            "ON CONFLICT DO NOTHING RETURNING id"
        )
        params = [row[c] for c in _JOB_COLUMNS] + [utc_now().isoformat(sep=" ")]
        inserted = self._execute(query, params).fetchone()
        if inserted is None:
            return False
        self._link_skills(inserted[0], job.skills)
        if _commit:
            self._conn.commit()
        return True

    def add_jobs(self, jobs: Iterable[Job]) -> tuple[int, int]:
        """Insert many jobs in ONE transaction. Returns (inserted, duplicates)."""
        inserted = duplicates = 0
        try:
            for job in jobs:
                if self.add_job(job, _commit=False):
                    inserted += 1
                else:
                    duplicates += 1
            self._conn.commit()  # all-or-nothing: commit once at the end
        except StorageError:
            self._conn.rollback()
            raise
        return inserted, duplicates

    def _link_skills(self, job_id: int, skills: Iterable[str]) -> None:
        """Store each skill once and connect it to the job (many-to-many)."""
        for name in skills:
            self._execute("INSERT INTO skills (name) VALUES (?) ON CONFLICT DO NOTHING", (name,))
            skill_id = self._execute("SELECT id FROM skills WHERE name = ?", (name,)).fetchone()[0]
            self._execute(
                "INSERT INTO job_skills (job_id, skill_id) VALUES (?, ?) ON CONFLICT DO NOTHING",
                (job_id, skill_id),
            )

    def log_run(self, source: str, started_at: datetime, status: str, fetched: int = 0,
                inserted: int = 0, duplicates: int = 0, message: str = "") -> None:
        """Record one collection run (used for auditing and polite rate limiting)."""
        self._execute(
            "INSERT INTO runs (source, started_at, finished_at, status, fetched, inserted, "
            "duplicates, message) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (source, started_at.isoformat(sep=" "), utc_now().isoformat(sep=" "),
             status, fetched, inserted, duplicates, message[:500]),
        )
        self._conn.commit()

    def clear(self) -> None:
        """Delete all jobs, skills and run history (used by tests and demos)."""
        for table in ("job_skills", "skills", "jobs", "runs"):
            self._execute(f"DELETE FROM {table}")
        self._conn.commit()

    # --------------------------------------------------------------------- reads
    def count_jobs(self) -> int:
        return int(self._execute("SELECT COUNT(*) FROM jobs").fetchone()[0])

    def last_successful_run(self, source: str) -> datetime | None:
        """When did this source last finish successfully? None if never."""
        row = self._execute(
            "SELECT MAX(finished_at) FROM runs WHERE source = ? AND status = 'ok'", (source,)
        ).fetchone()
        return parse_datetime(row[0]) if row and row[0] else None

    def top_skills(self, limit: int = 10) -> list[tuple[str, int]]:
        """Most requested skills, computed in SQL with JOIN + GROUP BY."""
        cursor = self._execute(
            "SELECT s.name, COUNT(*) AS postings "
            "FROM job_skills js JOIN skills s ON s.id = js.skill_id "
            "GROUP BY s.name ORDER BY postings DESC, s.name LIMIT ?",
            (limit,),
        )
        return [(name, int(count)) for name, count in cursor.fetchall()]

    def recent_runs(self, limit: int = 10) -> pd.DataFrame:
        cursor = self._execute(
            "SELECT source, started_at, finished_at, status, fetched, inserted, duplicates, "
            "message FROM runs ORDER BY id DESC LIMIT ?", (limit,))
        return self._to_frame(cursor)

    def load_dataframe(self) -> pd.DataFrame:
        """All jobs as a pandas DataFrame, with a ``skills`` list column."""
        cursor = self._execute(
            "SELECT id, " + ", ".join(_JOB_COLUMNS) + ", collected_at FROM jobs ORDER BY posted_at"
        )
        frame = self._to_frame(cursor)
        for column in ("posted_at", "collected_at"):
            frame[column] = pd.to_datetime(frame[column])

        by_job: dict[int, list[str]] = defaultdict(list)
        pairs = self._execute(
            "SELECT js.job_id, s.name FROM job_skills js JOIN skills s ON s.id = js.skill_id"
        ).fetchall()
        for job_id, name in pairs:
            by_job[job_id].append(name)
        frame["skills"] = [sorted(by_job.get(job_id, [])) for job_id in frame["id"]]
        return frame

    @staticmethod
    def _to_frame(cursor) -> pd.DataFrame:
        """Turn a cursor's rows into a DataFrame (works for any database driver)."""
        names = [description[0] for description in cursor.description]
        return pd.DataFrame(cursor.fetchall(), columns=names)


class PostgresJobStore(JobStore):
    """Same behaviour as ``JobStore`` but backed by a PostgreSQL server.

    ``target`` is a connection string such as
    ``postgresql://user:password@localhost:5432/jobmarket``.
    """

    PLACEHOLDER = "%s"  # psycopg2 writes parameters as %s
    PRIMARY_KEY = "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"

    def _open_connection(self) -> Any:
        try:
            import psycopg2  # imported here so SQLite users do not need it installed
        except ImportError as exc:
            raise StorageError("Install PostgreSQL support with: pip install psycopg2-binary") from exc
        try:
            return psycopg2.connect(self._target)
        except psycopg2.Error as exc:
            raise StorageError(f"Cannot connect to PostgreSQL: {exc}") from exc


def open_store(database_url: str) -> JobStore:
    """Factory: pick the right store class from a database URL.

    * ``sqlite:///data/jobs.db``  -> ``JobStore``
    * ``postgresql://...``        -> ``PostgresJobStore``
    """
    if database_url.startswith(("postgresql://", "postgres://")):
        return PostgresJobStore(database_url)
    path = database_url.removeprefix("sqlite:///") if database_url.startswith("sqlite:///") else database_url
    return JobStore(path)
