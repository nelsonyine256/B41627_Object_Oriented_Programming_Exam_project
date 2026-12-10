"""Skill extraction: find known skills mentioned in a block of text."""

from __future__ import annotations

import json
import re
from pathlib import Path

from job_market_analyser.errors import JobMarketError


class SkillExtractor:
    """Find skills from a configurable dictionary.

    The dictionary maps a skill name to its category and the spellings
    ("aliases") that count as a mention. Ambiguous everyday words ("React",
    "Spark") go in ``case_sensitive_aliases`` so only the capitalised form
    counts::

        {"Power BI": {"category": "Analytics Tools", "aliases": ["power bi", "powerbi"]}}

    Matching uses word boundaries so "sql" is not found inside "postgresql"
    and "java" is not found inside "javascript".
    """

    def __init__(self, skills: dict[str, dict]) -> None:
        if not skills:
            raise JobMarketError("The skills dictionary is empty.")
        self._categories = {name: spec.get("category", "Other") for name, spec in skills.items()}
        self._patterns: dict[str, list[re.Pattern]] = {}
        for name, spec in skills.items():
            patterns = []
            aliases = spec.get("aliases", [])
            exact = spec.get("case_sensitive_aliases", [])
            if not aliases and not exact:
                aliases = [name.lower()]
            if aliases:
                patterns.append(self._compile(aliases, ignore_case=True))
            if exact:  # ambiguous words such as "React" or "Spark" must match capitalised
                patterns.append(self._compile(exact, ignore_case=False))
            self._patterns[name] = patterns

    @staticmethod
    def _compile(aliases: list[str], ignore_case: bool) -> re.Pattern:
        """Build one regex that matches any alias as a whole word."""
        # Longest alias first so "power bi" is tried before "power".
        alternatives = "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True))
        flags = re.IGNORECASE if ignore_case else 0
        # (?<!...) and (?!...) are "not preceded/followed by a letter or digit".
        # The extra "&" stops "R" matching inside "R&D".
        return re.compile(rf"(?<![A-Za-z0-9])(?:{alternatives})(?![A-Za-z0-9&])", flags)

    @classmethod
    def from_file(cls, path: Path | str) -> "SkillExtractor":
        """Load the dictionary from a JSON file."""
        try:
            with open(path, encoding="utf-8") as handle:
                return cls(json.load(handle))
        except (OSError, json.JSONDecodeError) as exc:
            raise JobMarketError(f"Cannot read skills file {path}: {exc}") from exc

    def extract(self, text: str) -> list[str]:
        """Return the sorted list of skills mentioned in ``text``."""
        if not text:
            return []
        return sorted(
            name
            for name, patterns in self._patterns.items()
            if any(pattern.search(text) for pattern in patterns)
        )

    @property
    def skill_names(self) -> list[str]:
        return sorted(self._patterns)

    def category_of(self, skill: str) -> str:
        return self._categories.get(skill, "Other")

    @property
    def categories(self) -> dict[str, str]:
        """Copy of the skill -> category mapping."""
        return dict(self._categories)
