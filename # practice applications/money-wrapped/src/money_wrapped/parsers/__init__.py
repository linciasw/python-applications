"""Statement parsers.

To support a new bank with odd column names, add an entry to KNOWN_BANKS
below. Only write a fully custom parser if the file can't be described by a
column mapping (e.g. PDF statements).
"""

from __future__ import annotations

from money_wrapped.models import ParseResult
from money_wrapped.parsers.base import StatementParser, clean_amount, parse_date
from money_wrapped.parsers.generic_csv import GenericCSVParser

# Bank-specific column names go here once you know them, e.g.:
#   GenericCSVParser("fcb", columns={"date": "Transaction Date",
#                                    "description": "Description",
#                                    "debit": "Debit", "credit": "Credit"}),
# Fill these in from real exports (column headers only, never real data).
KNOWN_BANKS: list[StatementParser] = []

FALLBACK = GenericCSVParser("generic")


def read_text(data: bytes | str) -> str:
    if isinstance(data, str):
        return data
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def parse_statement(data: bytes | str) -> ParseResult:
    """Pick the right parser automatically and parse the file."""
    text = read_text(data)
    for parser in KNOWN_BANKS:
        if parser.can_parse(text):
            return parser.parse(text)
    return FALLBACK.parse(text)


__all__ = ["GenericCSVParser", "StatementParser", "parse_statement",
           "clean_amount", "parse_date", "read_text", "KNOWN_BANKS"]
