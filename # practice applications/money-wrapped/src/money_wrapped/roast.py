"""Roast mode: playful jokes about spending HABITS.

Works offline with templates. With an API key it can ask the AI for a fresh
roast, using only a safe summary (no income, no balances, no raw transactions)
and a strict never-list. Every roast ends with a compliment.
"""

from __future__ import annotations

import random

from money_wrapped.captions import money, pct
from money_wrapped.insights import Insights

TONES = ("gentle", "honest", "savage")

# Words a roast must never contain. Checked on every roast, AI or template.
NEVER_LIST = (
    "broke", "poor", "poverty", "debt", "salary", "income", "paycheck", "loan",
    "fat", "weight", "ugly", "diet", "sick", "depress", "anxiety", "addict",
    "gambling", "alcoholic", "divorce", "single", "lonely", "stupid", "idiot",
)

ROAST_SYSTEM = (
    "You write a short, funny roast of someone's spending habits for a Trinidad and "
    "Tobago audience. 4-6 short lines. Poke fun ONLY at habits shown in the summary "
    "(where they shop, what they buy, how often). NEVER mention or hint at: how much "
    "they earn, being broke or poor, debt, loans, money struggles, body, weight, "
    "appearance, health, mental health, alcohol amounts, relationships, or anything "
    "about who they are as a person. Keep it light enough to share with friends. "
    "Tone controls intensity only: gentle = teasing, honest = cheeky, savage = bold "
    "but still kind underneath. Reply with JSON only: "
    '{"roast": "...", "closing_compliment": "..."}'
)

TEMPLATE_LINES: dict[str, list[str]] = {
    "top_merchant": [
        "{visits} visits to {merchant}? At this point you should be getting staff discount.",
        "{merchant} saw you {visits} times this year. Even your family doesn't see you that often.",
        "You went to {merchant} {visits} times. That's not a habit, that's a tenancy.",
    ],
    "weekend": [
        "{weekend} of your spending happens Friday to Sunday. Weekdays are just your loading screen.",
        "Your wallet works a five-day week and parties for three.",
    ],
    "subscriptions": [
        "You pay for {count} subscriptions. You don't have a watchlist, you have a second job.",
        "{count} subscriptions, and you'll still say there's nothing to watch.",
    ],
    "wildest_day": [
        "{date}: {total} in one day. Your card asked for a lie-down.",
        "On {date} you spent {total}. Your bank sent a search party.",
    ],
    "top_category": [
        "{share} of your money went to {category}. You're not a customer, you're an investor.",
        "{category} took {share} of your spending. It should name a wing after you.",
    ],
    "doubles": [
        "{visits} doubles stops. Your blood type is slight pepper.",
        "The doubles vendor has your order memorized. {visits} times will do that.",
    ],
}

COMPLIMENTS = [
    "But honestly? You clearly know how to enjoy life, and that counts for something.",
    "Still, you're doing better than you think. Most people never even look.",
    "Roast over. Respect for having the courage to see your own data.",
    "Jokes aside, a person who checks their spending is a person who's winning.",
]

INTENSITY = {"gentle": 3, "honest": 4, "savage": 5}


def safe_summary(ins: Insights) -> dict:
    """The ONLY data the AI ever sees for a roast."""
    return {
        "personality": ins.personality.name,
        "top_merchants": [{"name": m.merchant, "visits": m.visits} for m in ins.top_merchants[:3]],
        "top_categories": [{"name": c.category, "share_of_spending": round(c.share, 2)}
                           for c in ins.top_categories[:4]],
        "subscription_count": len(ins.subscriptions),
        "weekend_share_of_spending": round(ins.stats.get("weekend_share", 0), 2),
        "street_food_visits": int(ins.stats.get("street_food_visits", 0)),
        "wildest_day_weekday": ins.wildest_day.date.strftime("%A") if ins.wildest_day else None,
    }


def is_safe(text: str) -> bool:
    lowered = text.lower()
    return not any(word in lowered for word in NEVER_LIST)


def template_roast(ins: Insights, tone: str = "honest", seed: int = 11) -> tuple[str, str]:
    rng = random.Random(f"{seed}-{tone}")
    lines: list[str] = []
    if ins.top_merchants:
        m = ins.top_merchants[0]
        lines.append(rng.choice(TEMPLATE_LINES["top_merchant"]).format(
            merchant=m.merchant, visits=m.visits))
    if ins.stats.get("weekend_share", 0) >= 0.45:
        lines.append(rng.choice(TEMPLATE_LINES["weekend"]).format(
            weekend=pct(ins.stats["weekend_share"])))
    if len(ins.subscriptions) >= 3:
        lines.append(rng.choice(TEMPLATE_LINES["subscriptions"]).format(
            count=len(ins.subscriptions)))
    if ins.wildest_day:
        lines.append(rng.choice(TEMPLATE_LINES["wildest_day"]).format(
            date=ins.wildest_day.date.strftime("%d %B").lstrip("0"),
            total=money(ins.wildest_day.total)))
    fun = [c for c in ins.top_categories if c.category not in {"Bills & Utilities", "Fees"}]
    if fun:
        lines.append(rng.choice(TEMPLATE_LINES["top_category"]).format(
            share=pct(fun[0].share), category=fun[0].category))
    visits = int(ins.stats.get("street_food_visits", 0))
    if visits >= 20:
        lines.append(rng.choice(TEMPLATE_LINES["doubles"]).format(visits=visits))
    lines = lines[:INTENSITY.get(tone, 4)]
    return "\n".join(lines), rng.choice(COMPLIMENTS)


def make_roast(ins: Insights, tone: str = "honest", use_ai: bool = False) -> tuple[str, str, str]:
    """Returns (roast, compliment, source) where source is 'ai' or 'template'."""
    tone = tone if tone in TONES else "honest"
    if use_ai:
        try:
            from money_wrapped.ai import ai_available, ai_roast
            if ai_available():
                reply = ai_roast(safe_summary(ins), tone, ROAST_SYSTEM)
                if is_safe(reply.roast) and is_safe(reply.closing_compliment):
                    return reply.roast, reply.closing_compliment, "ai"
        except Exception:
            pass  # fall back to templates
    roast, compliment = template_roast(ins, tone)
    return roast, compliment, "template"
