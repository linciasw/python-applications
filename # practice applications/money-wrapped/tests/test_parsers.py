from datetime import date
from decimal import Decimal

import pytest

from money_wrapped.models import Direction
from money_wrapped.parsers import GenericCSVParser, parse_statement
from money_wrapped.parsers.base import clean_amount, detect_day_first, parse_date
from money_wrapped.sample_data import generate_csv


@pytest.mark.parametrize("raw, expected", [
    ("1,250.00", Decimal("1250.00")),
    ("TT$45.00", Decimal("45.00")),
    ("-30.00", Decimal("-30.00")),
    ("(85.50)", Decimal("-85.50")),
    ("120.00 DR", Decimal("-120.00")),
    ("120.00 CR", Decimal("120.00")),
    ("", None),
    (None, None),
])
def test_clean_amount(raw, expected):
    assert clean_amount(raw) == expected


def test_clean_amount_junk_raises():
    with pytest.raises(ValueError):
        clean_amount("abc")


def test_parse_date_day_first():
    assert parse_date("03/12/2026") == date(2026, 12, 3)
    assert parse_date("2026-12-03") == date(2026, 12, 3)
    assert parse_date("03-Dec-2026") == date(2026, 12, 3)


def test_parse_date_month_first():
    assert parse_date("03/12/2026", day_first=False) == date(2026, 3, 12)


def test_detect_day_first():
    assert detect_day_first(["25/03/2026", "01/04/2026"]) is True
    assert detect_day_first(["03/25/2026", "04/01/2026"]) is False
    assert detect_day_first(["01/02/2026"]) is True  # ambiguous -> day-first default


def test_debit_credit_layout(fixtures):
    result = parse_statement((fixtures / "debit_credit.csv").read_bytes())
    assert len(result.transactions) == 3
    massy, salary, netflix = result.transactions
    assert massy.amount == Decimal("1250.00") and massy.direction == Direction.DEBIT
    assert massy.date == date(2026, 3, 2)
    assert salary.direction == Direction.CREDIT
    assert netflix.balance == Decimal("23151.50")
    # "not a date" and "Closing Balance" lines are skipped quietly; the bad amount is reported
    assert len(result.errors) == 1
    assert "amount" in result.errors[0].reason.lower()


def test_signed_amount_layout(fixtures):
    result = parse_statement((fixtures / "signed_amount.csv").read_text())
    directions = [t.direction for t in result.transactions]
    assert directions == [Direction.DEBIT, Direction.CREDIT, Direction.DEBIT]
    assert result.transactions[2].amount == Decimal("85.50")


def test_month_first_file_detected(fixtures):
    result = parse_statement((fixtures / "month_first.csv").read_text())
    assert [t.date for t in result.transactions] == [date(2026, 3, 25), date(2026, 4, 2)]


def test_custom_column_mapping():
    text = "Posted,What,Out,In\n01/03/2026,KFC,50.00,\n"
    parser = GenericCSVParser("weird", columns={"date": "Posted", "description": "What",
                                                "debit": "Out", "credit": "In"})
    assert parser.can_parse(text)
    result = parser.parse(text)
    assert result.bank == "weird"
    assert result.transactions[0].amount == Decimal("50.00")


def test_unrecognised_file_reports_error():
    result = parse_statement("hello,world\n1,2\n")
    assert result.transactions == []
    assert result.errors


def test_sample_statement_parses_cleanly():
    result = parse_statement(generate_csv())
    assert result.ok
    assert len(result.transactions) > 300


def test_sample_totals_reconcile_with_balance():
    """Opening balance + credits - debits must equal the last running balance."""
    result = parse_statement(generate_csv())
    txns = result.transactions
    total_in = sum(t.amount for t in txns if t.direction == Direction.CREDIT)
    total_out = sum(t.amount for t in txns if t.direction == Direction.DEBIT)
    assert Decimal("6500.00") + total_in - total_out == txns[-1].balance
