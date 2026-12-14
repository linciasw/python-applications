"""A CSV parser that works with most bank exports without custom code.

It finds the header row, matches columns by common names, and handles both
layouts banks use:
  * two columns:  Debit | Credit
  * one column:   Amount (negative = money out)

If your bank uses unusual column names, pass a `columns` mapping, e.g.
    GenericCSVParser(columns={"date": "Posting Dt", "description": "Narrative",
                              "debit": "Withdrawals", "credit": "Lodgements"})
"""

from __future__ import annotations

import csv
import io

from money_wrapped.models import Direction, ParseError, ParseResult, Transaction
from money_wrapped.parsers.base import clean_amount, detect_day_first, parse_date

# Lower-case names we recognise for each field, most specific first.
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("transaction date", "trans date", "txn date", "posting date",
             "post date", "value date", "date"),
    "description": ("description", "transaction description", "details",
                    "narrative", "particulars", "memo", "payee", "transaction details"),
    "debit": ("debit", "debits", "withdrawal", "withdrawals", "money out",
              "debit amount", "paid out"),
    "credit": ("credit", "credits", "deposit", "deposits", "money in",
               "credit amount", "paid in"),
    "amount": ("amount", "transaction amount", "amt"),
    "balance": ("balance", "running balance", "available balance", "ledger balance"),
}


def _match_columns(header: list[str], overrides: dict[str, str] | None) -> dict[str, int]:
    lowered = [h.strip().lower() for h in header]
    found: dict[str, int] = {}
    if overrides:
        for field, name in overrides.items():
            if name.strip().lower() in lowered:
                found[field] = lowered.index(name.strip().lower())
    for field, aliases in COLUMN_ALIASES.items():
        if field in found:
            continue
        for alias in aliases:
            if alias in lowered and lowered.index(alias) not in found.values():
                found[field] = lowered.index(alias)
                break
    return found


def _usable(found: dict[str, int]) -> bool:
    has_money = "amount" in found or ("debit" in found or "credit" in found)
    return "date" in found and "description" in found and has_money


class GenericCSVParser:
    bank_name = "generic"

    def __init__(self, bank_name: str = "generic", columns: dict[str, str] | None = None,
                 currency: str = "TTD", day_first: bool | None = None,
                 amount_sign_debit_negative: bool = True):
        self.bank_name = bank_name
        self.columns = columns
        self.currency = currency
        self.day_first = day_first
        # In single "Amount" files, most banks show money out as negative.
        self.amount_sign_debit_negative = amount_sign_debit_negative

    # -- detection -----------------------------------------------------
    def _find_header(self, rows: list[list[str]]) -> tuple[int, dict[str, int]] | None:
        for i, row in enumerate(rows[:30]):  # header is near the top
            found = _match_columns(row, self.columns)
            if _usable(found):
                return i, found
        return None

    def can_parse(self, text: str) -> bool:
        rows = list(csv.reader(io.StringIO(text)))
        return self._find_header(rows) is not None

    # -- parsing ---------------------------------------------------------
    def parse(self, text: str) -> ParseResult:
        text = text.lstrip("﻿")  # strip Excel's byte-order mark
        rows = list(csv.reader(io.StringIO(text)))
        located = self._find_header(rows)
        if located is None:
            return ParseResult(bank=self.bank_name, transactions=[], errors=[
                ParseError(line=0, raw="", reason="No header row with date, description "
                           "and amount columns was found.")])
        header_idx, cols = located
        data_rows = [(i + 1, r) for i, r in enumerate(rows) if i > header_idx]

        def cell(row: list[str], field: str) -> str:
            idx = cols.get(field)
            return row[idx].strip() if idx is not None and idx < len(row) else ""

        day_first = self.day_first
        if day_first is None:
            day_first = detect_day_first([cell(r, "date") for _, r in data_rows])

        transactions: list[Transaction] = []
        errors: list[ParseError] = []
        for line_no, row in data_rows:
            if not any(c.strip() for c in row):
                continue  # blank line
            raw = ",".join(row)
            try:
                txn = self._parse_row(row, cell, day_first)
            except ValueError as exc:
                # Footer lines ("Closing balance", "Total") have no valid date: skip quietly.
                date_text = cell(row, "date")
                if not date_text or not any(ch.isdigit() for ch in date_text):
                    continue
                errors.append(ParseError(line=line_no, raw=raw, reason=str(exc)))
                continue
            if txn is not None:
                transactions.append(txn)
        transactions.sort(key=lambda t: t.date)
        return ParseResult(bank=self.bank_name, transactions=transactions, errors=errors)

    def _parse_row(self, row, cell, day_first: bool) -> Transaction | None:
        when = parse_date(cell(row, "date"), day_first=day_first)
        description = cell(row, "description")
        try:
            balance = clean_amount(cell(row, "balance"))  # "" when there's no balance column
        except ValueError:
            balance = None  # a bad balance shouldn't throw away a good transaction

        debit = clean_amount(cell(row, "debit"))
        credit = clean_amount(cell(row, "credit"))
        amount = clean_amount(cell(row, "amount"))

        if debit is not None and debit != 0:
            value, direction = abs(debit), Direction.DEBIT
        elif credit is not None and credit != 0:
            value, direction = abs(credit), Direction.CREDIT
        elif amount is not None and amount != 0:
            out = amount < 0 if self.amount_sign_debit_negative else amount > 0
            value, direction = abs(amount), (Direction.DEBIT if out else Direction.CREDIT)
        else:
            return None  # zero-value rows (e.g. info lines) are skipped

        return Transaction(date=when, description=description, amount=value,
                           direction=direction, balance=balance,
                           currency=self.currency, source_bank=self.bank_name)
