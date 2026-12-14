"""Assign a category to every transaction.

Order of attempts:
  1. Rules (rules/categories.yaml) — fast, free, predictable.
  2. AI fallback (optional, ai.py) — only for merchants rules didn't match,
     only the cleaned merchant NAME is sent, answers are cached.
  3. Default — credits become Income, anything else becomes Other.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from importlib import resources

import yaml

from money_wrapped.merchants import contains_term, merchant_name, normalize
from money_wrapped.models import CategorizedTransaction, Category, Direction, Transaction

# A function that takes unknown merchant names and returns {name: (category, confidence)}.
AIClassifier = Callable[[list[str]], dict[str, tuple[Category, float]]]

MIN_AI_CONFIDENCE = 0.6


@lru_cache(maxsize=1)
def load_rules() -> list[tuple[Category, list[str]]]:
    text = resources.files("money_wrapped").joinpath("rules/categories.yaml").read_text("utf-8")
    data = yaml.safe_load(text) or {}
    return [(Category(name), [k.upper() for k in keywords]) for name, keywords in data.items()]


def rule_category(merchant: str, cleaned: str,
                  rules: list[tuple[Category, list[str]]] | None = None) -> Category | None:
    rules = load_rules() if rules is None else rules
    haystack = f"{merchant.upper()} | {cleaned.upper()}"
    for category, keywords in rules:
        if any(contains_term(haystack, k) for k in keywords):
            return category
    return None


def categorize(transactions: list[Transaction],
               ai_classifier: AIClassifier | None = None) -> list[CategorizedTransaction]:
    staged: list[tuple[Transaction, str, Category | None]] = []
    unknown: set[str] = set()
    for t in transactions:
        merchant = merchant_name(t.description)
        category = rule_category(merchant, normalize(t.description))
        # Money coming in that isn't clearly a transfer/income/refund rule still counts as income.
        if category is None and t.direction == Direction.CREDIT:
            category = Category.INCOME
        if category is None:
            unknown.add(merchant)
        staged.append((t, merchant, category))

    ai_answers: dict[str, tuple[Category, float]] = {}
    if ai_classifier and unknown:
        try:
            ai_answers = ai_classifier(sorted(unknown))
        except Exception:  # AI is a bonus; never let it break the app
            ai_answers = {}

    result: list[CategorizedTransaction] = []
    for t, merchant, category in staged:
        method, confidence = "rule", 1.0
        if category is None:
            guess = ai_answers.get(merchant)
            if guess and guess[1] >= MIN_AI_CONFIDENCE:
                category, confidence, method = guess[0], guess[1], "ai"
            else:
                category, confidence, method = Category.OTHER, 0.0, "default"
        result.append(CategorizedTransaction(**t.model_dump(), merchant=merchant,
                                             category=category, method=method,
                                             confidence=confidence))
    return result


def coverage(categorized: list[CategorizedTransaction]) -> dict[str, float]:
    """Share of transactions handled by each method (for docs/accuracy.md)."""
    total = len(categorized) or 1
    counts: dict[str, int] = {}
    for c in categorized:
        counts[c.method] = counts.get(c.method, 0) + 1
    return {m: round(n / total, 3) for m, n in counts.items()}
