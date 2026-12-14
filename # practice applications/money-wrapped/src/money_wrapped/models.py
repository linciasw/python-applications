"""Data models shared by every part of the app.

Money is stored as Decimal (exact). It is converted to float only inside
the analysis layer (insights.py), where small rounding doesn't matter.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, field_validator


class Direction(str, Enum):
    DEBIT = "debit"    # money out
    CREDIT = "credit"  # money in


class Category(str, Enum):
    GROCERIES = "Groceries"
    EATING_OUT = "Eating Out"
    STREET_FOOD = "Doubles & Street Food"
    TRANSPORT = "Transport"
    FUEL = "Fuel"
    BILLS = "Bills & Utilities"
    SUBSCRIPTIONS = "Subscriptions"
    SHOPPING = "Shopping"
    ENTERTAINMENT = "Entertainment"
    HEALTH = "Health & Pharmacy"
    TRANSFERS = "Transfers"
    CASH = "Cash"
    INCOME = "Income"
    FEES = "Fees"
    OTHER = "Other"


# Categories that are not "spending" (moving money around, or money coming in).
NON_SPENDING = {Category.TRANSFERS, Category.INCOME}


class Transaction(BaseModel):
    date: date
    description: str
    amount: Decimal  # always positive; `direction` says which way it went
    direction: Direction
    balance: Decimal | None = None
    currency: str = "TTD"
    source_bank: str = "unknown"

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("amount must be positive")
        return v

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("description is blank")
        return v


class CategorizedTransaction(Transaction):
    merchant: str
    category: Category
    method: str = "rule"      # "rule", "ai", "default"
    confidence: float = 1.0


class ParseError(BaseModel):
    line: int
    raw: str
    reason: str


class ParseResult(BaseModel):
    bank: str
    transactions: list[Transaction]
    errors: list[ParseError] = []

    @property
    def ok(self) -> bool:
        return not self.errors
