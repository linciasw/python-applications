"""Measure categorization accuracy against a hand-labelled CSV.

The CSV needs two columns: description, true_category
(category names must match models.Category, e.g. "Eating Out").

Usage:
    python scripts/evaluate_categories.py tests/fixtures/labels_sample.csv
    python scripts/evaluate_categories.py data/private/labels.csv --ai

Make your own labelled set:
    python scripts/evaluate_categories.py --export data/private/statement_2026.csv \
        data/private/labels.csv --n 100
    ...then open labels.csv and fill in true_category by hand.
"""

import argparse
import csv
import random
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from money_wrapped.categorize import categorize
from money_wrapped.models import Direction, Transaction
from money_wrapped.parsers import parse_statement


def export_for_labelling(statement: Path, out: Path, n: int) -> None:
    result = parse_statement(statement.read_bytes())
    rng = random.Random(1)
    picked = rng.sample(result.transactions, min(n, len(result.transactions)))
    guesses = categorize(picked)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["description", "direction", "guess", "true_category"])
        for t, g in zip(picked, guesses):
            w.writerow([t.description, t.direction.value, g.category.value, ""])
    print(f"Wrote {len(picked)} rows to {out}. Fill in true_category, then run this script on it.")


def evaluate(path: Path, use_ai: bool) -> None:
    rows = [r for r in csv.DictReader(path.open(encoding="utf-8")) if r.get("true_category")]
    txns = [Transaction(date=date(2026, 1, 1), description=r["description"], amount=Decimal("1"),
                        direction=Direction(r.get("direction") or "debit")) for r in rows]
    classifier = None
    if use_ai:
        from money_wrapped.ai import ai_available, classify_merchants
        classifier = classify_merchants if ai_available() else None
        if classifier is None:
            print("No ANTHROPIC_API_KEY found; running rules only.\n")
    results = categorize(txns, ai_classifier=classifier)

    by_method: dict[str, list[bool]] = defaultdict(list)
    mistakes = []
    for r, c in zip(rows, results):
        ok = c.category.value == r["true_category"]
        by_method[c.method].append(ok)
        if not ok:
            mistakes.append((r["description"], c.merchant, c.category.value, r["true_category"]))

    total = len(results)
    correct = sum(ok for oks in by_method.values() for ok in oks)
    print("| Method | Share of transactions | Accuracy |")
    print("| --- | --- | --- |")
    for method, oks in sorted(by_method.items()):
        print(f"| {method} | {len(oks) / total:.0%} | {sum(oks) / len(oks):.0%} |")
    print(f"| **Overall** | 100% | **{correct / total:.0%}** |")
    if mistakes:
        print("\nMistakes (description -> merchant: got / expected):")
        for desc, merchant, got, want in mistakes:
            print(f"  {desc}  ->  {merchant}: {got} / {want}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("labels", type=Path, nargs="?")
    p.add_argument("--ai", action="store_true")
    p.add_argument("--export", nargs=2, type=Path, metavar=("STATEMENT", "OUT"))
    p.add_argument("--n", type=int, default=100)
    args = p.parse_args()
    if args.export:
        export_for_labelling(*args.export, args.n)
    elif args.labels:
        evaluate(args.labels, args.ai)
    else:
        p.print_help()


if __name__ == "__main__":
    main()
