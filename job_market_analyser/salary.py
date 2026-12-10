"""Turn free-text salaries such as "$70k-$90k per year" into numbers."""

from __future__ import annotations

import re
from dataclasses import dataclass

_CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP"}
_CURRENCY_CODE = re.compile(r"\b(usd|eur|gbp|ugx|kes|tzs|cad|aud)\b", re.IGNORECASE)
_LOCAL_SHILLING = re.compile(r"\b(ush|ugsh|shs)\b", re.IGNORECASE)
# 50,000 | 50000 | 50.5 | 50k | 1.2m
_NUMBER = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*([km])?\b", re.IGNORECASE)

_PERIOD_WORDS = [
    ("hour", re.compile(r"hour|/\s*hr|\bhr\b|hourly|per h\b")),
    ("week", re.compile(r"week|/\s*wk|weekly")),
    ("day", re.compile(r"\bday\b|daily|per diem")),
    ("month", re.compile(r"month|/\s*mo\b|monthly|\bpm\b")),
    ("year", re.compile(r"year|annual|/\s*yr|\byr\b|annum|\bp\.?a\.?\b")),
]


@dataclass(frozen=True)
class SalaryInfo:
    """A parsed salary. ``minimum``/``maximum`` are in the stated currency."""

    minimum: float
    maximum: float
    currency: str | None
    period: str


def _detect_currency(text: str) -> str | None:
    for symbol, code in _CURRENCY_SYMBOLS.items():
        if symbol in text:
            return code
    match = _CURRENCY_CODE.search(text)
    if match:
        return match.group(1).upper()
    if _LOCAL_SHILLING.search(text):
        return "UGX"
    return None


def _detect_period(text: str, maximum: float) -> str:
    lowered = text.lower()
    for period, pattern in _PERIOD_WORDS:
        if pattern.search(lowered):
            return period
    # No period written: tiny numbers look hourly, large numbers look yearly.
    return "hour" if maximum < 300 else "year"


def parse_salary(text: str | None) -> SalaryInfo | None:
    """Parse a salary string; return None when no usable number is found.

    Handles ranges ("50,000 - 70,000"), "k" shorthand ("70k"), a shared suffix
    ("70-90k"), common currencies and pay periods. Limitations (documented in
    the manual): only the first two numbers are used, and a missing period is
    guessed from the size of the number.
    """
    if not text:
        return None
    found = _NUMBER.findall(text)
    values: list[tuple[float, str]] = []
    for number, suffix in found:
        values.append((float(number.replace(",", "")), suffix.lower()))
    if not values:
        return None

    scaled: list[float] = []
    for number, suffix in values[:2]:
        scaled.append(number * {"k": 1_000, "m": 1_000_000}.get(suffix, 1))

    # Shorthand like "70-90k": the first number inherits the "k" of the second.
    if len(values) >= 2 and not values[0][1] and values[1][1] == "k":
        if values[0][0] * 1_000 <= scaled[1]:
            scaled[0] = values[0][0] * 1_000

    minimum, maximum = min(scaled), max(scaled)
    if maximum <= 0:
        return None
    return SalaryInfo(minimum, maximum, _detect_currency(text), _detect_period(text, maximum))
