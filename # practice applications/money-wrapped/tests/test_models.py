from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from money_wrapped.models import Direction, Transaction


def test_valid_transaction():
    t = Transaction(date=date(2026, 3, 1), description="  MASSY   STORES ",
                    amount=Decimal("125.50"), direction=Direction.DEBIT)
    assert t.amount == Decimal("125.50")
    assert t.description == "MASSY STORES"  # whitespace collapsed
    assert t.currency == "TTD"


@pytest.mark.parametrize("amount", ["-5", "0"])
def test_non_positive_amount_fails(amount):
    with pytest.raises(ValidationError):
        Transaction(date=date(2026, 3, 1), description="X", amount=Decimal(amount),
                    direction=Direction.DEBIT)


def test_blank_description_fails():
    with pytest.raises(ValidationError):
        Transaction(date=date(2026, 3, 1), description="   ", amount=Decimal("5"),
                    direction=Direction.DEBIT)
