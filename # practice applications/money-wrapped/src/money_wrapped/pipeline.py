"""One call from file to finished analysis. Used by the app and scripts."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from money_wrapped.categorize import categorize
from money_wrapped.insights import Insights, build_insights, to_dataframe
from money_wrapped.models import CategorizedTransaction, ParseResult, Transaction
from money_wrapped.parsers import parse_statement


@dataclass
class Analysis:
    parse: ParseResult
    transactions: list[CategorizedTransaction]
    df: pd.DataFrame
    insights: Insights


def analyze_transactions(transactions: list[Transaction], use_ai: bool = False,
                         parse: ParseResult | None = None) -> Analysis:
    classifier = None
    if use_ai:
        from money_wrapped.ai import ai_available, classify_merchants
        if ai_available():
            classifier = classify_merchants
    categorized = categorize(transactions, ai_classifier=classifier)
    return Analysis(
        parse=parse or ParseResult(bank="unknown", transactions=transactions),
        transactions=categorized,
        df=to_dataframe(categorized),
        insights=build_insights(categorized),
    )


def analyze_file(data: bytes | str, use_ai: bool = False) -> Analysis:
    result = parse_statement(data)
    if not result.transactions:
        reasons = "; ".join(e.reason for e in result.errors[:3]) or "no transactions found"
        raise ValueError(f"Couldn't read this statement: {reasons}")
    return analyze_transactions(result.transactions, use_ai=use_ai, parse=result)
