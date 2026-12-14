"""Fun captions for each Wrapped slide.

Every caption has a few variations so it doesn't feel robotic. The same
`seed` always gives the same choices, so captions don't reshuffle when
Streamlit re-runs the page.
"""

from __future__ import annotations

import random
from functools import lru_cache
from importlib import resources

import yaml

from money_wrapped.insights import Insights

TEMPLATES: dict[str, list[str]] = {
    "intro": [
        "{days} days. {count} transactions. Let's talk about what you did.",
        "Your bank saw everything this year. Now you will too.",
        "Grab a drink. Your money has a story to tell.",
    ],
    "top_merchant": [
        "You and {merchant} are in a committed relationship. {visits} visits!",
        "{merchant} should send you a Christmas card. You showed up {visits} times.",
        "If {merchant} had a VIP list, you'd be at the top. {visits} visits.",
    ],
    "top_category": [
        "{category} took {share} of your spending. It knows what it did.",
        "Your biggest money magnet: {category}, at {share} of everything you spent.",
        "{share} of your money went to {category}. No regrets? Maybe a few.",
    ],
    "wildest_day": [
        "{date}. You spent {total} in one day. We need to talk about it.",
        "On {date} you chose violence: {total} gone in 24 hours.",
        "{date} will live in your bank's memory forever. {total}.",
    ],
    "subscriptions": [
        "You pay for {count} things every month. That's {yearly} a year on autopilot.",
        "{count} subscriptions quietly took {yearly} this year. Still watching all of them?",
        "Your subscriptions cost {yearly} a year. That's a lot of 'Are you still watching?'",
    ],
    "no_subscriptions": [
        "No sneaky subscriptions found. Your autopay is squeaky clean.",
    ],
    "quiet_week": [
        "Your quietest week started {date}: just {total}. Who even were you?",
        "The week of {date} you spent only {total}. Monk mode activated.",
    ],
    "payday": [
        "In payday week you spend {ratio}x more per day than the week before. Classic.",
        "Payday week you, versus broke week you: {ratio}x the spending. We see you.",
    ],
    "street_food": [
        "{visits} street food stops this year. The doubles economy thanks you.",
        "You stopped for doubles and friends {visits} times. Slight pepper, heavy loyalty.",
    ],
    "no_spend": [
        "You had {days} no-spend days, with a best streak of {streak} days in a row.",
        "{days} days you spent nothing at all. Longest streak: {streak} days. Respect.",
    ],
    "outro": [
        "That's a wrap on your money year. Same time next year?",
        "You made it through your Money Wrapped. Your wallet needs a nap.",
    ],
}


def money(value: float, currency: str = "TT$") -> str:
    sign = "-" if value < 0 else ""
    value = abs(value)
    body = f"{value:,.0f}" if value >= 100 else f"{value:,.2f}"
    return f"{sign}{currency}{body}"


def pct(value: float) -> str:
    return f"{value * 100:.0f}%"


def nice_date(d) -> str:
    return d.strftime("%A %d %B").replace(" 0", " ")


class Captioner:
    def __init__(self, seed: int = 7):
        self.rng = random.Random(seed)
        self.cache: dict[str, str] = {}

    def pick(self, key: str, **values) -> str:
        if key not in self.cache:
            self.cache[key] = self.rng.choice(TEMPLATES[key])
        return self.cache[key].format(**values)


@lru_cache(maxsize=1)
def load_what_if() -> list[dict]:
    text = resources.files("money_wrapped").joinpath("rules/what_if.yaml").read_text("utf-8")
    return yaml.safe_load(text) or []


def what_if(amount: float, items: list[dict] | None = None) -> tuple[str, float] | None:
    """Pick the reference item that makes the best comparison for `amount`.

    Prefers an item the amount covers at least once, with the count closest
    to a satisfying number (1-5 times).
    """
    items = load_what_if() if items is None else items
    best = None
    for item in items:
        times = amount / item["price"]
        if times < 1:
            continue
        score = abs(times - 2.5)  # "2 or 3 flights" reads best
        if best is None or score < best[2]:
            best = (item["name"], times, score)
    if best is None:
        return None
    return best[0], round(best[1], 1)


def build_captions(ins: Insights, seed: int = 7) -> dict[str, str]:
    c = Captioner(seed)
    out: dict[str, str] = {"intro": c.pick("intro", days=ins.days, count=ins.transaction_count)}
    if ins.top_merchants:
        m = ins.top_merchants[0]
        out["top_merchant"] = c.pick("top_merchant", merchant=m.merchant, visits=m.visits)
    fun_categories = [c for c in ins.top_categories
                      if c.category not in {"Bills & Utilities", "Fees"}]
    if fun_categories:
        cat = fun_categories[0]
        out["top_category"] = c.pick("top_category", category=cat.category, share=pct(cat.share))
    if ins.wildest_day:
        out["wildest_day"] = c.pick("wildest_day", date=nice_date(ins.wildest_day.date),
                                    total=money(ins.wildest_day.total))
    if ins.subscriptions:
        yearly = sum(s.yearly_cost for s in ins.subscriptions)
        out["subscriptions"] = c.pick("subscriptions", count=len(ins.subscriptions),
                                      yearly=money(yearly))
    else:
        out["subscriptions"] = c.pick("no_subscriptions")
    if ins.quietest_week:
        out["quiet_week"] = c.pick("quiet_week", date=nice_date(ins.quietest_week.week_start),
                                   total=money(ins.quietest_week.total))
    if ins.payday_ratio and ins.payday_ratio >= 1.15:
        out["payday"] = c.pick("payday", ratio=f"{ins.payday_ratio:.1f}")
    visits = int(ins.stats.get("street_food_visits", 0))
    if visits >= 10:
        out["street_food"] = c.pick("street_food", visits=visits)
    if ins.no_spend_days:
        out["no_spend"] = c.pick("no_spend", days=ins.no_spend_days,
                                 streak=ins.longest_no_spend_streak)
    out["outro"] = c.pick("outro")
    return out
