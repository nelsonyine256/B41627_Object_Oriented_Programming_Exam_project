"""Small text and date helpers shared by many modules."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from bs4 import BeautifulSoup

_WHITESPACE = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def clean_whitespace(text: Any) -> str:
    """Collapse runs of spaces/newlines into single spaces and trim."""
    if text is None:
        return ""
    return _WHITESPACE.sub(" ", str(text)).strip()


def html_to_text(html: Any) -> str:
    """Strip HTML tags and return readable plain text."""
    if not html:
        return ""
    soup = BeautifulSoup(str(html), "html.parser")
    return clean_whitespace(soup.get_text(" "))


def normalise_key(text: Any) -> str:
    """Lower-case and keep only letters/digits, for comparing names.

    Example: "Senior Data-Analyst (Remote)" -> "senior data analyst remote".
    """
    return _NON_ALNUM.sub(" ", clean_whitespace(text).lower()).strip()


def parse_datetime(value: Any) -> datetime | None:
    """Turn many date formats into a naive UTC ``datetime`` (or None).

    Accepts datetime objects, ISO strings ("2026-11-20", "2026-11-20T10:00:00Z")
    and Unix timestamps. Time zones are converted to UTC and then dropped, so
    every date in the system is comparable.
    """
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc).replace(tzinfo=None)
    if isinstance(value, datetime):
        result = value
    else:
        text = str(value).strip().replace("Z", "+00:00")
        try:
            result = datetime.fromisoformat(text)
        except ValueError:
            return None
    if result.tzinfo is not None:
        result = result.astimezone(timezone.utc).replace(tzinfo=None)
    return result


def utc_now() -> datetime:
    """Current UTC time as a naive datetime (same convention as everywhere else)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
