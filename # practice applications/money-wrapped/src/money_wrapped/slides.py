"""Turn Insights into a list of story slides (plain data, no HTML).

The front end only has to draw these. Keeping the words and the choice of
slides in Python means the logic is tested and the JavaScript stays simple.
"""

from __future__ import annotations

from pydantic import BaseModel

from money_wrapped.captions import build_captions, money, nice_date, what_if
from money_wrapped.insights import Insights

BORING_CATEGORIES = {"Bills & Utilities", "Fees"}


class Slide(BaseModel):
    key: str
    kicker: str
    headline: str
    caption: str = ""
    small: str = ""
    items: list[str] = []
    numbered_from: int | None = None  # list starts at this number (None = bullets)
    big: bool = False                 # headline is a big number
    theme: int = 0                    # which gradient the front end uses


def build_slides(ins: Insights, seed: int = 7) -> list[Slide]:
    cap = build_captions(ins, seed=seed)
    slides: list[Slide] = []

    slides.append(Slide(
        key="intro", kicker="Your Money Wrapped", headline=str(ins.period_end.year),
        caption=cap["intro"], big=True,
        small=f"{nice_date(ins.period_start)} → {nice_date(ins.period_end)}"))

    p = ins.personality
    slides.append(Slide(
        key="personality", kicker="Your spending personality", headline=f"{p.emoji} {p.name}",
        caption=p.blurb, small=f"Runner-up: {ins.runner_up.name}" if ins.runner_up else ""))

    if "top_merchant" in cap:
        m = ins.top_merchants[0]
        slides.append(Slide(
            key="top_merchant", kicker="Your #1 spot", headline=m.merchant,
            caption=cap["top_merchant"], numbered_from=2,
            items=[f"{o.merchant} · {o.visits} visits" for o in ins.top_merchants[1:5]]))

    fun = [c for c in ins.top_categories if c.category not in BORING_CATEGORIES]
    if "top_category" in cap and fun:
        top = fun[0]
        slides.append(Slide(
            key="top_category", kicker="Your biggest habit", headline=top.category,
            caption=cap["top_category"],
            small=f"{money(top.total)} across {top.count} purchases"))
        comparison = what_if(top.total)
        if comparison:
            name, times = comparison
            shown = f"{times:.0f}" if times >= 3 else f"{times:g}"
            slides.append(Slide(
                key="what_if", kicker="The what-if", headline=f"{shown}× {name}",
                caption=(f"What you spent on {top.category.lower()} this year could have paid "
                         f"for {name}… about {shown} times over."),
                small="Rough reference prices, just for fun."))

    if "street_food" in cap:
        slides.append(Slide(
            key="street_food", kicker="Street food check",
            headline=f"{int(ins.stats['street_food_visits'])} stops",
            caption=cap["street_food"], big=True))

    if "wildest_day" in cap:
        d = ins.wildest_day
        slides.append(Slide(
            key="wildest_day", kicker="Your wildest day", headline=money(d.total),
            caption=cap["wildest_day"], big=True,
            items=[f"{it.merchant} · {money(it.total)}" for it in d.items]))

    slides.append(Slide(
        key="subscriptions", kicker="On autopilot",
        headline=f"{len(ins.subscriptions)} subscription{'s' if len(ins.subscriptions) != 1 else ''}",
        caption=cap["subscriptions"],
        items=[f"{s.merchant} · {money(s.typical_amount)}/{s.frequency[:-2]}"
               for s in ins.subscriptions[:6]]))

    if "payday" in cap:
        slides.append(Slide(
            key="payday", kicker="Payday effect", headline=f"{ins.payday_ratio:.1f}×",
            caption=cap["payday"], big=True,
            small="Day-to-day spending (not bills) in the week after payday vs the week "
                  "before the next one."))

    if "no_spend" in cap:
        slides.append(Slide(
            key="no_spend", kicker="Self-control report", headline=f"{ins.no_spend_days} days",
            caption=cap["no_spend"], small=cap.get("quiet_week", ""), big=True))

    slides.append(Slide(
        key="outro", kicker="That's a wrap", headline="Your year, in one picture",
        caption=cap["outro"], small="Download your card and share it."))

    for i, s in enumerate(slides):
        s.theme = i
    return slides
