"""Write fake sample statements to data/sample/.

Usage:
    python scripts/make_sample_data.py
"""

from pathlib import Path

from money_wrapped.sample_data import generate_csv

OUT = Path(__file__).resolve().parent.parent / "data" / "sample"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for profile in ("weekend", "saver", "subscriber"):
        name = "sample_statement.csv" if profile == "weekend" else f"sample_{profile}.csv"
        path = OUT / name
        path.write_text(generate_csv(profile=profile), encoding="utf-8")
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
