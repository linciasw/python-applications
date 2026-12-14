"""Personality, captions, what-if, roast and share card."""

from io import BytesIO

from PIL import Image

from money_wrapped.captions import build_captions, money, what_if
from money_wrapped.personality import BALANCED, pick_personality
from money_wrapped.roast import NEVER_LIST, TONES, is_safe, make_roast, safe_summary
from money_wrapped.share_card import H, W, render_share_card


def test_balanced_when_nothing_stands_out():
    personality, runner_up = pick_personality({"weekend_share": 0.3})
    assert personality == BALANCED and runner_up is None


def test_strongest_personality_wins():
    personality, runner_up = pick_personality({"weekend_share": 0.9, "subscription_count": 7})
    assert personality.key == "weekend_warrior"
    assert runner_up.key == "subscription_hoarder"


def test_money_format():
    assert money(1234.5) == "TT$1,234"
    assert money(45.5) == "TT$45.50"
    assert money(-98913) == "-TT$98,913"


def test_what_if_picks_sensible_item():
    name, times = what_if(7000, [{"name": "a flight", "price": 3500},
                                 {"name": "a car", "price": 90000}])
    assert name == "a flight" and times == 2.0
    assert what_if(10, [{"name": "a car", "price": 90000}]) is None


def test_captions_are_stable_and_complete(sample_analysis):
    a = build_captions(sample_analysis.insights, seed=3)
    b = build_captions(sample_analysis.insights, seed=3)
    assert a == b
    for key in ("intro", "top_merchant", "top_category", "wildest_day", "subscriptions", "outro"):
        assert key in a and "{" not in a[key]


def test_roasts_are_safe_for_every_profile(sample_analysis, subscriber_analysis, saver_analysis):
    for analysis in (sample_analysis, subscriber_analysis, saver_analysis):
        for tone in TONES:
            roast, compliment, source = make_roast(analysis.insights, tone)
            assert source == "template"
            assert roast.strip() and compliment.strip()
            assert is_safe(roast) and is_safe(compliment)


def test_is_safe_catches_never_list():
    assert not is_safe("You're basically broke")
    assert all(not is_safe(f"x {w} y") for w in NEVER_LIST)


def test_safe_summary_has_no_money_amounts(sample_analysis):
    summary = safe_summary(sample_analysis.insights)
    flat = str(summary).lower()
    assert "total" not in flat and "balance" not in flat and "income" not in flat


def test_share_card_renders(sample_analysis):
    png = render_share_card(sample_analysis.insights)
    img = Image.open(BytesIO(png))
    assert img.size == (W, H)
