"""Quick terminal summary of a statement. Use it to check parsing on your own file.

Usage:
    python scripts/summary.py data/private/statement_2026.csv
    python scripts/summary.py data/private/statement_2026.csv --ai
"""

import argparse
from pathlib import Path

from money_wrapped.captions import money, pct
from money_wrapped.categorize import coverage
from money_wrapped.pipeline import analyze_file


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--ai", action="store_true", help="use AI for unknown merchants")
    args = parser.parse_args()

    a = analyze_file(args.path.read_bytes(), use_ai=args.ai)
    ins = a.insights
    print(f"\nFile:          {args.path.name}  (parser: {a.parse.bank})")
    print(f"Transactions:  {ins.transaction_count}  |  rows with errors: {len(a.parse.errors)}")
    print(f"Period:        {ins.period_start} -> {ins.period_end} ({ins.days} days)")
    print(f"Total in:      {money(ins.total_in)}")
    print(f"Total out:     {money(ins.total_out)}   (spending excl. transfers: "
          f"{money(ins.total_spending)})")
    print("Categorized:   " + ", ".join(f"{k} {pct(v)}" for k, v in coverage(a.transactions).items()))

    print("\nTop merchants (by visits):")
    for m in ins.top_merchants:
        print(f"  {m.merchant:<28} {m.visits:>4} visits   {money(m.total)}")
    print("\nTop categories:")
    for c in ins.top_categories[:8]:
        print(f"  {c.category:<28} {pct(c.share):>5}   {money(c.total)}")
    print(f"\nPersonality:   {ins.personality.emoji} {ins.personality.name}")
    if ins.subscriptions:
        print(f"Subscriptions: {', '.join(s.merchant for s in ins.subscriptions)}")

    unknown = sorted({t.merchant for t in a.transactions if t.method == "default"})
    if unknown:
        print(f"\n{len(unknown)} merchants not recognised (add them to rules/*.yaml):")
        for m in unknown[:40]:
            print(f"  - {m}")
    if a.parse.errors:
        print("\nRows that couldn't be read:")
        for e in a.parse.errors[:20]:
            print(f"  line {e.line}: {e.reason}")


if __name__ == "__main__":
    main()
