"""Central configuration.

All settings live in one small immutable object. Values come from environment
variables, with sensible defaults, so the code itself never needs editing.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# The folder that contains this package's parent, i.e. the project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Rough exchange rates used ONLY to put salaries on one scale (USD per year).
# They are approximations for comparison, not financial data. Edit freely.
APPROX_USD_RATES = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "CAD": 0.73,
    "AUD": 0.65,
    "UGX": 0.00027,
    "KES": 0.0077,
    "TZS": 0.00038,
}

# How many pay periods fit in a year, used to annualise salaries.
PERIODS_PER_YEAR = {"year": 1, "month": 12, "week": 52, "day": 260, "hour": 2080}


@dataclass(frozen=True)
class Settings:
    """Application settings (frozen = cannot be changed after creation)."""

    database_url: str = f"sqlite:///{PROJECT_ROOT / 'data' / 'jobs.db'}"
    skills_file: Path = PROJECT_ROOT / "config" / "skills.json"
    sample_csv: Path = PROJECT_ROOT / "data" / "sample_jobs.csv"
    local_board_file: Path = PROJECT_ROOT / "config" / "local_board.json"
    output_dir: Path = PROJECT_ROOT / "outputs"
    log_dir: Path = PROJECT_ROOT / "logs"
    log_level: str = "INFO"
    reliefweb_appname: str = ""
    request_timeout: int = 20
    user_agent: str = "JobMarketAnalyser/1.0 (university project; contact: set JMA_CONTACT)"

    @classmethod
    def from_env(cls) -> "Settings":
        """Build settings from environment variables (JMA_* names)."""
        defaults = cls()
        contact = os.getenv("JMA_CONTACT", "")
        agent = defaults.user_agent
        if contact:
            agent = f"JobMarketAnalyser/1.0 (university project; contact: {contact})"
        return cls(
            database_url=os.getenv("DATABASE_URL", defaults.database_url),
            skills_file=Path(os.getenv("JMA_SKILLS_FILE", defaults.skills_file)),
            sample_csv=Path(os.getenv("JMA_SAMPLE_CSV", defaults.sample_csv)),
            local_board_file=defaults.local_board_file,
            output_dir=Path(os.getenv("JMA_OUTPUT_DIR", defaults.output_dir)),
            log_dir=Path(os.getenv("JMA_LOG_DIR", defaults.log_dir)),
            log_level=os.getenv("JMA_LOG_LEVEL", defaults.log_level).upper(),
            reliefweb_appname=os.getenv("RELIEFWEB_APPNAME", ""),
            request_timeout=int(os.getenv("JMA_TIMEOUT", defaults.request_timeout)),
            user_agent=agent,
        )
