"""Spending personalities.

Each personality has a stat, a threshold and a direction. Its "strength" is
how far past the threshold the person is (e.g. weekend share 0.60 vs
threshold 0.45 => strength 1.33). The strongest one wins; the next is the
runner-up. If nothing passes, everyone gets "The Balanced One".

Add your own: copy an entry and pick a stat from insights.compute_stats().
"""

from __future__ import annotations

from dataclasses import dataclass

from money_wrapped.insights import Personality


@dataclass(frozen=True)
class Rule:
    key: str
    name: str
    emoji: str
    stat: str
    threshold: float
    blurb: str
    higher_is_trigger: bool = True


RULES: list[Rule] = [
    Rule("weekend_warrior", "Weekend Warrior", "🎉", "weekend_share", 0.62,
         "Monday to Thursday you live like a monk. Friday hits and you become a legend."),
    Rule("subscription_hoarder", "Subscription Hoarder", "📺", "subscription_count", 6,
         "You collect streaming services like Infinity Stones. Do you remember all of them?"),
    Rule("payday_royalty", "Payday Royalty", "👑", "payday_ratio", 1.8,
         "Payday week you move like royalty. The week before payday? Crix and cheese."),
    Rule("doubles_devotee", "Doubles Devotee", "🥙", "street_food_per_week", 3.5,
         "Slight pepper is not a preference, it's a lifestyle. The doubles man knows your order."),
    Rule("foodie", "The Foodie", "🍽️", "eating_out_share", 0.22,
         "Your kitchen is mostly decorative. Restaurants know you by name."),
    Rule("steady_saver", "The Steady Saver", "🐢", "savings_rate", 0.15,
         "Slow and steady. Future you is sending a thank-you card."),
    Rule("retail_therapist", "Retail Therapist", "🛍️", "shopping_share", 0.18,
         "Add to cart is your cardio. The delivery guy is basically family."),
    Rule("loyal_regular", "The Loyal Regular", "🤝", "top_merchant_visits", 200,
         "When you find a place you like, you commit. Some would call it a relationship."),
    Rule("cash_ghost", "The Cash Ghost", "👻", "cash_share", 0.18,
         "A big chunk of your money disappears at the ATM, never to be seen again."),
    Rule("social_butterfly", "Social Butterfly", "🦋", "entertainment_share", 0.12,
         "Fetes, movies, events: if something is happening, you have a ticket."),
    Rule("road_runner", "The Road Runner", "🚗", "transport_share", 0.18,
         "Between fuel and rides, you're always on the move."),
]

BALANCED = Personality(key="balanced", name="The Balanced One", emoji="⚖️",
                       blurb="No wild extremes here. Annoyingly sensible, honestly.")


def _strength(rule: Rule, stats: dict[str, float]) -> float:
    value = stats.get(rule.stat)
    if value is None or rule.threshold == 0:
        return 0.0
    return value / rule.threshold if rule.higher_is_trigger else rule.threshold / max(value, 1e-9)


def ranked(stats: dict[str, float]) -> list[tuple[Rule, float]]:
    scores = [(r, _strength(r, stats)) for r in RULES]
    return sorted([s for s in scores if s[1] >= 1.0], key=lambda s: s[1], reverse=True)


def _to_model(rule: Rule) -> Personality:
    return Personality(key=rule.key, name=rule.name, emoji=rule.emoji, blurb=rule.blurb)


def pick_personality(stats: dict[str, float]) -> tuple[Personality, Personality | None]:
    winners = ranked(stats)
    if not winners:
        return BALANCED, None
    first = _to_model(winners[0][0])
    second = _to_model(winners[1][0]) if len(winners) > 1 else None
    return first, second
