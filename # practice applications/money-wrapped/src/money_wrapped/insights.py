"""The insights engine: categorized transactions in, one `Insights` object out.

The UI and the AI roast only ever see `Insights` (or a safe subset of it),
never raw transactions.
"""

from __future__ import annotations

from datetime import date

import pandas as pd
from pydantic import BaseModel

from money_wrapped.models import NON_SPENDING, CategorizedTransaction, Category, Direction

WEEKEND_DAYS = {4, 5, 6}  # Fri, Sat, Sun — the fun weekend
NOT_FUN_FOR_TOP_MERCHANT = {Category.BILLS, Category.FEES, Category.CASH,
                            Category.TRANSFERS, Category.INCOME}


# ---------------------------------------------------------------------------
# Result models
# ---------------------------------------------------------------------------

class MerchantStat(BaseModel):
    merchant: str
    category: str
    total: float
    visits: int


class CategoryStat(BaseModel):
    category: str
    total: float
    share: float  # 0-1 of total spending
    count: int


class DayStat(BaseModel):
    date: date
    total: float
    items: list[MerchantStat]


class WeekStat(BaseModel):
    week_start: date
    total: float


class RecurringCharge(BaseModel):
    merchant: str
    category: str
    typical_amount: float
    frequency: str  # weekly / monthly / yearly
    yearly_cost: float
    occurrences: int
    last_charged: date


class Anomaly(BaseModel):
    date: date
    merchant: str
    amount: float
    usual_amount: float
    times_usual: float


class Personality(BaseModel):
    key: str
    name: str
    emoji: str
    blurb: str


class Insights(BaseModel):
    period_start: date
    period_end: date
    days: int
    transaction_count: int
    total_in: float
    total_out: float
    total_spending: float  # out, excluding transfers
    avg_daily_spend: float
    top_merchants: list[MerchantStat]
    top_categories: list[CategoryStat]
    wildest_day: DayStat | None
    quietest_week: WeekStat | None
    recurring: list[RecurringCharge]
    subscriptions: list[RecurringCharge]
    anomalies: list[Anomaly]
    payday_source: str | None
    payday_ratio: float | None
    no_spend_days: int
    longest_no_spend_streak: int
    stats: dict[str, float]
    personality: Personality
    runner_up: Personality | None = None


# ---------------------------------------------------------------------------
# DataFrame helpers
# ---------------------------------------------------------------------------

def to_dataframe(transactions: list[CategorizedTransaction]) -> pd.DataFrame:
    rows = [{
        "date": pd.Timestamp(t.date),
        "description": t.description,
        "merchant": t.merchant,
        "category": t.category.value,
        "amount": float(t.amount),
        "direction": t.direction.value,
        "balance": float(t.balance) if t.balance is not None else None,
        "method": t.method,
    } for t in transactions]
    df = pd.DataFrame(rows, columns=["date", "description", "merchant", "category", "amount",
                                     "direction", "balance", "method"])
    if df.empty:
        return df
    df["signed_amount"] = df["amount"].where(df["direction"] == "credit", -df["amount"])
    df["weekday"] = df["date"].dt.weekday
    df["weekday_name"] = df["date"].dt.day_name()
    df["month"] = df["date"].dt.to_period("M").astype(str)
    df["is_weekend"] = df["weekday"].isin(WEEKEND_DAYS)
    return df.sort_values("date").reset_index(drop=True)


def spending_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Money out that is actual spending (not transfers to savings etc.)."""
    if df.empty:
        return df
    non_spending = {c.value for c in NON_SPENDING}
    return df[(df["direction"] == "debit") & (~df["category"].isin(non_spending))]


FIXED_COSTS = {Category.BILLS.value, Category.FEES.value, Category.SUBSCRIPTIONS.value}


def daily_spend(df: pd.DataFrame, discretionary: bool = False) -> pd.Series:
    """Spend per calendar day, including zero days, over the whole period.

    discretionary=True leaves out fixed costs (bills, fees, subscriptions), which
    land on set dates and would distort payday and "quiet week" comparisons.
    """
    spend = spending_frame(df)
    if discretionary and not spend.empty:
        spend = spend[~spend["category"].isin(FIXED_COSTS)]
    if df.empty:
        return pd.Series(dtype=float)
    full = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    return spend.groupby("date")["amount"].sum().reindex(full, fill_value=0.0)


# ---------------------------------------------------------------------------
# Individual insights
# ---------------------------------------------------------------------------

def top_merchants(df: pd.DataFrame, n: int = 5, by: str = "visits") -> list[MerchantStat]:
    spend = spending_frame(df)
    spend = spend[~spend["category"].isin({c.value for c in NOT_FUN_FOR_TOP_MERCHANT})]
    if spend.empty:
        return []
    g = spend.groupby("merchant").agg(total=("amount", "sum"), visits=("amount", "size"),
                                      category=("category", "first"))
    g = g.sort_values([by, "total" if by == "visits" else "visits"], ascending=False).head(n)
    return [MerchantStat(merchant=m, category=r.category, total=round(r.total, 2),
                         visits=int(r.visits)) for m, r in g.iterrows()]


def top_categories(df: pd.DataFrame) -> list[CategoryStat]:
    spend = spending_frame(df)
    if spend.empty:
        return []
    total = spend["amount"].sum()
    g = spend.groupby("category").agg(total=("amount", "sum"), count=("amount", "size"))
    g = g.sort_values("total", ascending=False)
    return [CategoryStat(category=c, total=round(r.total, 2), share=round(r.total / total, 4),
                         count=int(r["count"])) for c, r in g.iterrows()]


def wildest_day(df: pd.DataFrame) -> DayStat | None:
    spend = spending_frame(df)
    spend = spend[spend["category"] != Category.BILLS.value]  # rent day isn't "wild"
    if spend.empty:
        return None
    by_day = spend.groupby("date")["amount"].sum()
    day = by_day.idxmax()
    items = spend[spend["date"] == day].groupby("merchant").agg(
        total=("amount", "sum"), visits=("amount", "size"), category=("category", "first")
    ).sort_values("total", ascending=False).head(3)
    return DayStat(date=day.date(), total=round(by_day.max(), 2),
                   items=[MerchantStat(merchant=m, category=r.category, total=round(r.total, 2),
                                       visits=int(r.visits)) for m, r in items.iterrows()])


def quietest_week(df: pd.DataFrame) -> WeekStat | None:
    daily = daily_spend(df, discretionary=True)
    if len(daily) < 14:
        return None
    weekly = daily.resample("W-SUN").agg(["sum", "size"])
    weekly = weekly[weekly["size"] == 7]  # full weeks only
    if weekly.empty:
        return None
    end = weekly["sum"].idxmin()
    return WeekStat(week_start=(end - pd.Timedelta(days=6)).date(),
                    total=round(float(weekly.loc[end, "sum"]), 2))


FREQUENCIES = [  # name, min gap days, max gap days, charges per year
    ("weekly", 6, 8, 52),
    ("monthly", 26, 35, 12),
    ("quarterly", 85, 97, 4),
    ("yearly", 355, 375, 1),
]


def detect_recurring(df: pd.DataFrame, min_occurrences: int = 3,
                     amount_tolerance: float = 0.15, consistency: float = 0.75
                     ) -> list[RecurringCharge]:
    """Same merchant, similar amount, regular gaps => recurring charge."""
    out = df[df["direction"] == "debit"] if not df.empty else df
    found: list[RecurringCharge] = []
    for merchant, group in out.groupby("merchant"):
        per_day = group.groupby("date")["amount"].sum().sort_index()
        if len(per_day) < min_occurrences:
            continue
        gaps = per_day.index.to_series().diff().dt.days.dropna()
        median_gap = gaps.median()
        freq = next((f for f in FREQUENCIES if f[1] <= median_gap <= f[2]), None)
        if freq is None:
            continue
        regular = ((gaps >= freq[1]) & (gaps <= freq[2])).mean()
        median_amt = per_day.median()
        similar = ((per_day - median_amt).abs() <= amount_tolerance * median_amt).mean()
        if regular < consistency or similar < consistency:
            continue
        typical = round(float(per_day.tail(3).median()), 2)  # recent price
        found.append(RecurringCharge(
            merchant=merchant, category=group["category"].iloc[-1], typical_amount=typical,
            frequency=freq[0], yearly_cost=round(typical * freq[3], 2),
            occurrences=len(per_day), last_charged=per_day.index[-1].date()))
    return sorted(found, key=lambda r: r.yearly_cost, reverse=True)


def detect_payday(df: pd.DataFrame) -> tuple[str | None, list[pd.Timestamp]]:
    """The biggest regular monthly income source, and the dates it landed."""
    income = df[(df["direction"] == "credit") & (df["category"] == Category.INCOME.value)] \
        if not df.empty else df
    best: tuple[str | None, list[pd.Timestamp], float] = (None, [], 0.0)
    for source, group in income.groupby("merchant"):
        dates = sorted(group["date"].unique())
        if len(dates) < 3:
            continue
        gaps = pd.Series(dates).diff().dt.days.dropna()
        if not (((gaps >= 26) & (gaps <= 35)).mean() >= 0.7):
            continue
        total = group["amount"].sum()
        if total > best[2]:
            best = (source, [pd.Timestamp(d) for d in dates], total)
    return best[0], best[1]


def payday_ratio(df: pd.DataFrame, paydays: list[pd.Timestamp], window: int = 7) -> float | None:
    """Avg daily spend in the week after payday ÷ the week before the next one."""
    if len(paydays) < 2:
        return None
    daily = daily_spend(df, discretionary=True)
    after, before = [], []
    for this, nxt in zip(paydays, paydays[1:]):
        after.append(daily[this:this + pd.Timedelta(days=window - 1)].mean())
        before.append(daily[nxt - pd.Timedelta(days=window):nxt - pd.Timedelta(days=1)].mean())
    a, b = float(pd.Series(after).mean()), float(pd.Series(before).mean())
    if b <= 0:
        return None
    return round(a / b, 2)


def days_since_payday(df: pd.DataFrame, paydays: list[pd.Timestamp]) -> pd.Series:
    """For each calendar day, how many days since the most recent payday."""
    daily = daily_spend(df, discretionary=True)
    if not paydays:
        return pd.Series(dtype=float)
    pays = pd.Series(1, index=pd.DatetimeIndex(paydays)).reindex(daily.index, fill_value=0)
    last = pd.Series(daily.index.where(pays == 1), index=daily.index).ffill()
    return (daily.index.to_series() - last).dt.days


def detect_anomalies(df: pd.DataFrame, min_history: int = 5, factor: float = 3.0,
                     min_extra: float = 100.0) -> list[Anomaly]:
    spend = spending_frame(df)
    found = []
    for merchant, group in spend.groupby("merchant"):
        if len(group) < min_history:
            continue
        median = group["amount"].median()
        if median <= 0:
            continue
        flagged = group[(group["amount"] > factor * median) & (group["amount"] - median > min_extra)]
        for _, r in flagged.iterrows():
            found.append(Anomaly(date=r["date"].date(), merchant=merchant,
                                 amount=round(r["amount"], 2), usual_amount=round(median, 2),
                                 times_usual=round(r["amount"] / median, 1)))
    return sorted(found, key=lambda a: a.times_usual, reverse=True)


def no_spend_stats(df: pd.DataFrame) -> tuple[int, int]:
    daily = daily_spend(df, discretionary=True)
    zero = (daily == 0)
    longest = current = 0
    for z in zero:
        current = current + 1 if z else 0
        longest = max(longest, current)
    return int(zero.sum()), longest


# ---------------------------------------------------------------------------
# Stats + everything together
# ---------------------------------------------------------------------------

def compute_stats(df: pd.DataFrame, recurring: list[RecurringCharge],
                  ratio: float | None) -> dict[str, float]:
    spend = spending_frame(df)
    total = float(spend["amount"].sum()) or 1.0

    def share(cat: Category) -> float:
        return round(float(spend.loc[spend["category"] == cat.value, "amount"].sum()) / total, 4)

    def visits(cat: Category) -> int:
        return int((spend["category"] == cat.value).sum())

    income = float(df.loc[(df["direction"] == "credit") &
                          (df["category"] == Category.INCOME.value), "amount"].sum())
    to_savings = float(df.loc[(df["direction"] == "debit") &
                              (df["category"] == Category.TRANSFERS.value), "amount"].sum())
    days = max((df["date"].max() - df["date"].min()).days + 1, 1)
    top_visits = top_merchants(df, n=1)
    # Weekend share uses day-to-day spending only: rent landing on a Saturday isn't partying.
    flexible = spend[~spend["category"].isin(FIXED_COSTS)]
    flexible_total = float(flexible["amount"].sum()) or 1.0
    return {
        "weekend_share": round(float(flexible.loc[flexible["is_weekend"], "amount"].sum())
                               / flexible_total, 4),
        "subscription_count": float(sum(r.category == Category.SUBSCRIPTIONS.value
                                        for r in recurring)),
        "payday_ratio": ratio or 0.0,
        "street_food_visits": float(visits(Category.STREET_FOOD)),
        "street_food_per_week": round(visits(Category.STREET_FOOD) / (days / 7), 2),
        "eating_out_share": share(Category.EATING_OUT),
        "groceries_share": share(Category.GROCERIES),
        "shopping_share": share(Category.SHOPPING),
        "entertainment_share": share(Category.ENTERTAINMENT),
        "cash_share": share(Category.CASH),
        "transport_share": round(share(Category.TRANSPORT) + share(Category.FUEL), 4),
        "savings_rate": round(to_savings / income, 4) if income else 0.0,
        "top_merchant_visits": float(top_visits[0].visits) if top_visits else 0.0,
        "avg_transaction": round(float(spend["amount"].mean()), 2) if len(spend) else 0.0,
    }


def build_insights(transactions: list[CategorizedTransaction]) -> Insights:
    from money_wrapped.personality import pick_personality  # avoid import cycle

    df = to_dataframe(transactions)
    if df.empty:
        raise ValueError("No transactions to analyze.")
    spend = spending_frame(df)
    recurring = detect_recurring(df)
    source, paydays = detect_payday(df)
    ratio = payday_ratio(df, paydays)
    no_spend, streak = no_spend_stats(df)
    stats = compute_stats(df, recurring, ratio)
    days = (df["date"].max() - df["date"].min()).days + 1
    personality, runner_up = pick_personality(stats)
    return Insights(
        period_start=df["date"].min().date(),
        period_end=df["date"].max().date(),
        days=days,
        transaction_count=len(df),
        total_in=round(float(df.loc[df["direction"] == "credit", "amount"].sum()), 2),
        total_out=round(float(df.loc[df["direction"] == "debit", "amount"].sum()), 2),
        total_spending=round(float(spend["amount"].sum()), 2),
        avg_daily_spend=round(float(spend["amount"].sum()) / days, 2),
        top_merchants=top_merchants(df),
        top_categories=top_categories(df),
        wildest_day=wildest_day(df),
        quietest_week=quietest_week(df),
        recurring=recurring,
        subscriptions=[r for r in recurring if r.category == Category.SUBSCRIPTIONS.value],
        anomalies=detect_anomalies(df),
        payday_source=source,
        payday_ratio=ratio,
        no_spend_days=no_spend,
        longest_no_spend_streak=streak,
        stats=stats,
        personality=personality,
        runner_up=runner_up,
    )


__all__ = ["Insights", "build_insights", "to_dataframe", "spending_frame", "daily_spend",
           "detect_recurring", "detect_payday", "days_since_payday", "detect_anomalies",
           "top_merchants", "top_categories", "wildest_day", "quietest_week", "Direction"]
