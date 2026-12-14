"""Shared helpers and the interface every bank parser follows."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Protocol

from money_wrapped.models import ParseResult


class StatementParser(Protocol):
    bank_name: str

    def can_parse(self, text: str) -> bool:
        """Return True if this parser recognises the file's contents."""
        ...

    def parse(self, text: str) -> ParseResult:
        """Turn the file's text into transactions (+ any row errors)."""
        ...


_CURRENCY_JUNK = ("TT$", "TTD", "US$", "USD", "$", ",", " ")


def clean_amount(raw: object) -> Decimal | None:
    """'TT$1,250.00' -> Decimal('1250.00'); '' -> None; '(30.00)' -> -30.00.

    Raises ValueError for text that isn't a number.
    """
    if raw is None:
        return None
    s = str(raw).strip()
    if not s or s.lower() in {"nan", "none", "-"}:
        return None
    negative = False
    if s.startswith("(") and s.endswith(")"):  # accounting style negatives
        negative = True
        s = s[1:-1]
    for junk in _CURRENCY_JUNK:
        s = s.replace(junk, "")
    s = s.strip()
    if s.upper().endswith("DR"):
        negative, s = True, s[:-2].strip()
    elif s.upper().endswith("CR"):
        s = s[:-2].strip()
    if not s:
        return None
    try:
        value = Decimal(s)
    except InvalidOperation:
        raise ValueError(f"Can't read amount: {raw!r}") from None
    return -value if negative else value


# Day-first formats come first: T&T (and most of the Caribbean) writes 03/12/2026
# to mean 3 December. Never let a library guess.
DATE_FORMATS_DAY_FIRST = (
    "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%d-%m-%y", "%Y-%m-%d",
    "%d-%b-%Y", "%d %b %Y", "%d-%b-%y", "%d %b %y", "%b %d, %Y", "%d.%m.%Y",
)
DATE_FORMATS_MONTH_FIRST = (
    "%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d", "%b %d, %Y", "%d-%b-%Y", "%d %b %Y",
)


def parse_date(raw: str, day_first: bool = True) -> date:
    s = str(raw).strip()
    formats = DATE_FORMATS_DAY_FIRST if day_first else DATE_FORMATS_MONTH_FIRST
    for fmt in formats:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Can't read date: {raw!r}")


def detect_day_first(raw_dates: list[str]) -> bool:
    """Look at the dates in a file and decide day-first vs month-first.

    If any date has a first number > 12 it must be day-first; if any has a
    second number > 12 it must be month-first. Otherwise default to day-first.
    """
    for raw in raw_dates:
        parts = str(raw).replace("-", "/").replace(".", "/").split("/")
        if len(parts) != 3 or not (parts[0].isdigit() and parts[1].isdigit()):
            continue
        if len(parts[0]) == 4:  # ISO yyyy-mm-dd
            return True
        first, second = int(parts[0]), int(parts[1])
        if first > 12:
            return True
        if second > 12:
            return False
    return True
