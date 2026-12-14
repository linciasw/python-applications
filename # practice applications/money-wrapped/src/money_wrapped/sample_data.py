"""Generate a realistic FAKE statement for tests, demos and 'Try with sample data'.

Every amount here is invented. Nothing comes from a real account.
Output uses the common Debit/Credit layout with day-first dates and the
kind of noisy descriptions real banks produce (POS prefixes, terminal IDs...).
"""

from __future__ import annotations

import csv
import io
import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

HEADER = ["Transaction Date", "Description", "Debit", "Credit", "Balance"]


def _money(x: float) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _pos(rng: random.Random, name: str) -> str:
    return f"POS {rng.randint(1000, 9999)} {name} #{rng.randint(1, 40)}"


def generate_rows(year: int = 2026, seed: int = 42, profile: str = "weekend") -> list[dict]:
    """Return a list of row dicts (one year of fake activity).

    profile: "weekend" (default demo), "saver", or "subscriber" — gives the
    personality engine different shapes to detect.
    """
    rng = random.Random(seed)
    start, end = date(year, 1, 1), date(year, 12, 31)
    events: list[tuple[date, str, Decimal, str]] = []  # (date, desc, amount, "D"/"C")

    salary = 14500.00 if profile != "saver" else 16000.00
    subs = [
        ("NETFLIX.COM", 3, 98.50),
        ("SPOTIFY P1A2B3", 8, 75.99),
        ("APPLE.COM/BILL", 12, 20.25),
        ("DIGICEL TOPUP", 5, 150.00),
    ]
    if profile == "subscriber":
        subs += [("DISNEYPLUS", 14, 81.00), ("YOUTUBE PREMIUM", 17, 88.00),
                 ("AMAZON PRIME", 20, 101.25), ("CHATGPT SUBSCRIPTION", 22, 135.00),
                 ("PLAYSTATION NETWORK", 26, 74.00)]

    day = start
    while day <= end:
        dom, wd = day.day, day.weekday()  # wd: 0=Mon .. 6=Sun
        weekend = wd >= 4  # Fri-Sun
        spend_boost = 1.0
        if profile == "weekend" and weekend:
            spend_boost = 2.2
        if profile == "saver":
            spend_boost = 0.55

        # Income and fixed bills
        if dom == 25:
            events.append((day, "SALARY ACME TRADING LTD", _money(salary), "C"))
        if dom == 1:
            events.append((day, "STANDING ORDER RENT - L PERSAD", _money(4200), "D"))
        if dom == 10:
            events.append((day, f"T&TEC BILL PAYMENT {rng.randint(100000, 999999)}",
                           _money(rng.uniform(210, 340)), "D"))
        if dom == 12 and day.month % 2 == 0:
            events.append((day, "WASA BILL PAYMENT", _money(rng.uniform(180, 230)), "D"))
        if dom == 15:
            events.append((day, "FLOW TRINIDAD INTERNET", _money(399.00), "D"))
        if dom == 28:
            events.append((day, "TRANSFER TO SAVINGS 004512",
                           _money(3000 if profile == "saver" else 800), "D"))
        if dom == 27:
            events.append((day, "MONTHLY SERVICE CHARGE", _money(15.00), "D"))

        # Subscriptions
        for name, sub_day, amount in subs:
            if dom == sub_day:
                bump = 1.1 if (name.startswith("NETFLIX") and day.month >= 7) else 1.0
                events.append((day, name, _money(amount * bump), "D"))

        # Everyday spending
        if rng.random() < (0.55 if wd in (0, 2, 4, 5) else 0.25) * min(spend_boost, 1.6):
            events.append((day, _pos(rng, "DOUBLES BY ROSE CUREPE"),
                           _money(rng.choice([12, 18, 24, 30])), "D"))
        if wd == 5 or (rng.random() < 0.12):
            store = rng.choice(["MASSY STR", "PRICESMART", "XTRA FOODS", "JTA SUPERMARKET"])
            events.append((day, _pos(rng, store),
                           _money(rng.uniform(150, 480) * min(spend_boost, 1.15)), "D"))
        if rng.random() < 0.18:
            events.append((day, _pos(rng, rng.choice(["NP SERVICE STN", "UNIPET STATION"])),
                           _money(rng.choice([150, 200, 250, 300])), "D"))
        if rng.random() < (0.33 * min(spend_boost, 1.8) if weekend else 0.08):
            place = rng.choice(["KFC", "ROYAL CASTLE", "PIZZA BOYS", "TGI FRIDAYS",
                                "PASSAGE TO ASIA", "MOUNTAIN VIEW BAR"])
            events.append((day, _pos(rng, place), _money(rng.uniform(60, 300)), "D"))
        if rng.random() < 0.06:
            events.append((day, _pos(rng, rng.choice(["SUPERPHARM", "MASSY PHARMACY"])),
                           _money(rng.uniform(45, 260)), "D"))
        if rng.random() < (0.10 * spend_boost if weekend else 0.03):
            events.append((day, _pos(rng, rng.choice(["MOVIETOWNE", "CARIB CINEMAS"])),
                           _money(rng.uniform(70, 220)), "D"))
        if rng.random() < 0.05:
            events.append((day, _pos(rng, rng.choice(["COURTS", "PAYLESS SHOES", "SHEIN.COM",
                                                      "AMAZON MKTPLACE"])),
                           _money(rng.uniform(120, 900) * min(spend_boost, 1.5)), "D"))
        if rng.random() < 0.07:
            events.append((day, f"ATM WITHDRAWAL {rng.randint(100, 999)} CHAGUANAS",
                           _money(rng.choice([200, 300, 500])), "D"))
        if rng.random() < 0.04:
            events.append((day, f"TTRS RIDE {rng.randint(10000, 99999)}",
                           _money(rng.uniform(35, 120)), "D"))
        day += timedelta(days=1)

    # One unforgettable day (and an anomaly) for the story.
    wild = date(year, 2, 6) if profile != "saver" else date(year, 11, 13)
    events.append((wild, _pos(rng, "TRIBE CARNIVAL COSTUME"), _money(3800), "D"))
    events.append((wild, _pos(rng, "TGI FRIDAYS"), _money(640), "D"))
    events.append((date(year, 8, 30), _pos(rng, "MASSY STR"), _money(2350), "D"))  # anomaly
    events.append((date(year, 12, 18), "TRANSFER FROM K RAMDASS", _money(500), "C"))

    events.sort(key=lambda e: (e[0], e[3] != "C"))
    balance = _money(6500.00)
    rows = []
    for when, desc, amount, kind in events:
        balance = balance + amount if kind == "C" else balance - amount
        rows.append({
            "Transaction Date": when.strftime("%d/%m/%Y"),
            "Description": desc,
            "Debit": f"{amount:,.2f}" if kind == "D" else "",
            "Credit": f"{amount:,.2f}" if kind == "C" else "",
            "Balance": f"{balance:,.2f}",
        })
    return rows


def generate_csv(year: int = 2026, seed: int = 42, profile: str = "weekend") -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=HEADER)
    buf.write("Account Statement - SAMPLE DATA (not a real account)\n")
    buf.write("\n")
    writer.writeheader()
    writer.writerows(generate_rows(year, seed, profile))
    buf.write("\nClosing Balance,,,,\n")
    return buf.getvalue()
