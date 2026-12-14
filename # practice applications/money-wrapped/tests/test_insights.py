from datetime import date

from conftest import make_txn, monthly, weekly

from money_wrapped.categorize import categorize
from money_wrapped.insights import (
    build_insights, detect_anomalies, detect_payday, detect_recurring, payday_ratio,
    to_dataframe,
)


def frame(transactions):
    return to_dataframe(categorize(transactions))


def test_monthly_subscription_detected():
    df = frame(monthly(date(2026, 1, 1), 6, "NETFLIX.COM", "98.50"))
    [r] = detect_recurring(df)
    assert r.merchant == "Netflix" and r.frequency == "monthly"
    assert r.yearly_cost == 98.50 * 12


def test_weekly_charge_detected():
    df = frame(weekly(date(2026, 1, 3), 8, "GYM DUES WEEKLY", "60.00"))
    [r] = detect_recurring(df)
    assert r.frequency == "weekly"


def test_price_increase_still_detected():
    txns = monthly(date(2026, 1, 1), 4, "SPOTIFY", "75.99") + \
        monthly(date(2026, 5, 1), 3, "SPOTIFY", "82.00")
    [r] = detect_recurring(frame(txns))
    assert r.typical_amount == 82.00  # uses the recent price


def test_random_shop_not_recurring():
    days = [date(2026, 1, d) for d in (2, 3, 9, 20, 21, 29)] + [date(2026, 2, 14)]
    txns = [make_txn(d, "POS 1 PRICESMART #2", amt)
            for d, amt in zip(days, ["410", "95", "620", "230", "88", "510", "300"])]
    assert detect_recurring(frame(txns)) == []


def test_payday_detection_and_ratio():
    salary = [make_txn(date(2026, m, 25), "SALARY ACME", "10000.00", "credit") for m in (1, 2, 3, 4)]
    after = [make_txn(date(2026, m, 26), "POS 1 TGI FRIDAYS #2", "700") for m in (1, 2, 3)]
    before = [make_txn(date(2026, m, 20), "POS 1 KFC #2", "100") for m in (2, 3, 4)]
    df = frame(salary + after + before)
    source, paydays = detect_payday(df)
    assert source == "Salary Acme"
    assert len(paydays) == 4
    assert payday_ratio(df, paydays) == 7.0


def test_anomaly_flagged():
    normal = [make_txn(date(2026, 1, d), "POS 1 MASSY STR #2", "300") for d in range(1, 8)]
    huge = make_txn(date(2026, 1, 9), "POS 1 MASSY STR #2", "2400")
    [a] = detect_anomalies(frame(normal + [huge]))
    assert a.merchant == "Massy Stores" and a.times_usual == 8.0


def test_transfers_are_not_spending(sample_analysis):
    ins = sample_analysis.insights
    assert ins.total_spending < ins.total_out
    assert all(c.category not in {"Transfers", "Income"} for c in ins.top_categories)


def test_sample_story(sample_analysis):
    ins = sample_analysis.insights
    assert ins.personality.name == "Weekend Warrior"
    assert ins.top_merchants[0].merchant == "Doubles by Rose"
    assert ins.wildest_day.date == date(2026, 2, 6)
    assert ins.payday_source == "Salary Acme Trading Ltd"
    assert {s.merchant for s in ins.subscriptions} == {"Netflix", "Spotify", "Apple"}
    assert ins.days == 365


def test_subscriber_and_saver_personalities(subscriber_analysis, saver_analysis):
    assert subscriber_analysis.insights.personality.name == "Subscription Hoarder"
    assert len(subscriber_analysis.insights.subscriptions) == 8
    assert saver_analysis.insights.personality.name == "The Steady Saver"


def test_empty_input_raises():
    import pytest
    with pytest.raises(ValueError):
        build_insights([])
