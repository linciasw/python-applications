import csv
from datetime import date

import pytest

from money_wrapped.categorize import categorize, coverage
from money_wrapped.merchants import contains_term, merchant_name, normalize
from money_wrapped.models import Category


@pytest.mark.parametrize("raw, expected", [
    ("POS 4471 MASSY STR #12", "MASSY STR"),
    ("SPOTIFY P1A2B3", "SPOTIFY"),
    ("T&TEC BILL PAYMENT 123456", "T&TEC BILL PAYMENT"),
    ("PURCHASE KFC 12/03/2026", "KFC"),
])
def test_normalize(raw, expected):
    assert normalize(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("POS 4471 MASSY STR #12", "Massy Stores"),
    ("POS 9 MASSY PHARMACY #2", "Massy Pharmacy"),
    ("NETFLIX.COM", "Netflix"),
    ("POS 8812 DOUBLES BY ROSE CUREPE #4", "Doubles by Rose"),
    ("POS 1111 SOME NEW PLACE LTD #3", "Some New Place Ltd"),
])
def test_merchant_name(raw, expected):
    assert merchant_name(raw) == expected


def test_contains_term_is_whole_word():
    assert contains_term("ATM WITHDRAWAL", "ATM")
    assert not contains_term("BATMAN TOYS", "ATM")
    assert not contains_term("BARBER SHOP", "BAR")


def test_labelled_accuracy(fixtures, txn):
    rows = list(csv.DictReader((fixtures / "labels_sample.csv").open()))
    transactions = [txn(date(2026, 1, 1), r["description"], "10.00") for r in rows]
    result = categorize(transactions)
    wrong = [(r["description"], c.category.value, r["true_category"])
             for r, c in zip(rows, result) if c.category.value != r["true_category"]]
    assert not wrong, f"Miscategorized: {wrong}"


def test_unknown_credit_becomes_income(txn):
    [c] = categorize([txn(date(2026, 1, 1), "MYSTERY DEPOSIT", "100.00", "credit")])
    assert c.category == Category.INCOME


def test_unknown_debit_becomes_other(txn):
    [c] = categorize([txn(date(2026, 1, 1), "ZZQX HOLDINGS", "100.00")])
    assert c.category == Category.OTHER and c.method == "default"


def test_ai_fallback_used_only_for_unknowns(txn):
    asked = []

    def fake_ai(merchants):
        asked.extend(merchants)
        return {m: (Category.SHOPPING, 0.9) for m in merchants}

    result = categorize([txn(date(2026, 1, 1), "ZZQX HOLDINGS", "100.00"),
                         txn(date(2026, 1, 1), "NETFLIX.COM", "98.00")], ai_classifier=fake_ai)
    assert asked == ["Zzqx Holdings"]
    assert result[0].category == Category.SHOPPING and result[0].method == "ai"
    assert result[1].method == "rule"


def test_low_confidence_ai_is_ignored(txn):
    result = categorize([txn(date(2026, 1, 1), "ZZQX HOLDINGS", "100.00")],
                        ai_classifier=lambda ms: {m: (Category.SHOPPING, 0.3) for m in ms})
    assert result[0].category == Category.OTHER


def test_ai_failure_does_not_break(txn):
    def broken(_):
        raise RuntimeError("API down")

    result = categorize([txn(date(2026, 1, 1), "ZZQX HOLDINGS", "100.00")], ai_classifier=broken)
    assert result[0].category == Category.OTHER


def test_sample_coverage_is_high(sample_analysis):
    assert coverage(sample_analysis.transactions).get("rule", 0) > 0.95
