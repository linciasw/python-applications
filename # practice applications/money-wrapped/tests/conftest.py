from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from money_wrapped.models import Direction, Transaction
from money_wrapped.pipeline import analyze_file
from money_wrapped.sample_data import generate_csv

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures() -> Path:
    return FIXTURES


@pytest.fixture(scope="session")
def sample_analysis():
    return analyze_file(generate_csv(profile="weekend"))


@pytest.fixture(scope="session")
def subscriber_analysis():
    return analyze_file(generate_csv(profile="subscriber"))


@pytest.fixture(scope="session")
def saver_analysis():
    return analyze_file(generate_csv(profile="saver"))


def make_txn(day: date, description: str, amount: str, direction: str = "debit") -> Transaction:
    return Transaction(date=day, description=description, amount=Decimal(amount),
                       direction=Direction(direction), source_bank="test")


@pytest.fixture
def txn():
    return make_txn


def monthly(start: date, months: int, description: str, amount: str, day_of_month: int = 5):
    out = []
    for m in range(months):
        year = start.year + (start.month - 1 + m) // 12
        month = (start.month - 1 + m) % 12 + 1
        out.append(make_txn(date(year, month, day_of_month), description, amount))
    return out


def weekly(start: date, weeks: int, description: str, amount: str):
    return [make_txn(start + timedelta(weeks=w), description, amount) for w in range(weeks)]
