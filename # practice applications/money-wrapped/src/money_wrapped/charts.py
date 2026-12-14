"""Nerd Mode charts (Plotly). Each function takes the analysis DataFrame
(or Insights) and returns a Plotly figure ready for st.plotly_chart.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from money_wrapped.insights import Insights, daily_spend, days_since_payday, spending_frame

# One consistent palette for categories so colors mean the same thing everywhere.
CATEGORY_COLORS = {
    "Groceries": "#2E9E6B", "Eating Out": "#E8743B", "Doubles & Street Food": "#F2B134",
    "Transport": "#5B8DEF", "Fuel": "#3A63C9", "Bills & Utilities": "#8A8FA3",
    "Subscriptions": "#B65CD6", "Shopping": "#E0508A", "Entertainment": "#14B8C4",
    "Health & Pharmacy": "#6CC04A", "Cash": "#A07A52", "Fees": "#C94C4C",
    "Transfers": "#B8BCC8", "Income": "#2BB673", "Other": "#C9CCD6",
}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
LAYOUT = dict(template="none", margin=dict(l=10, r=10, t=40, b=10),
              font=dict(family="'Bricolage Grotesque', 'Segoe UI', sans-serif", color="#2A2350"),
              paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def _style(fig: go.Figure, title: str, height: int = 360) -> go.Figure:
    fig.update_layout(title=dict(text=title, x=0, font=dict(size=16)), height=height, **LAYOUT)
    fig.update_xaxes(showgrid=False, automargin=True)
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.15)", automargin=True)
    return fig


def calendar_heatmap(df: pd.DataFrame) -> go.Figure:
    daily = daily_spend(df, discretionary=True)  # bills would just paint the 1st of every month
    frame = pd.DataFrame({"date": daily.index, "spend": daily.values})
    frame["weekday"] = frame["date"].dt.weekday
    frame["week"] = ((frame["date"] - frame["date"].min()).dt.days
                     + frame["date"].min().weekday()) // 7
    top = (spending_frame(df).sort_values("amount", ascending=False)
           .groupby("date")["merchant"].first())
    frame["top"] = frame["date"].map(top).fillna("—")
    z = frame.pivot(index="weekday", columns="week", values="spend")
    text = frame.pivot(index="weekday", columns="week", values="date")
    tops = frame.pivot(index="weekday", columns="week", values="top")
    hover = [[(f"{text.iat[r, c]:%a %d %b}<br>TT${z.iat[r, c]:,.2f}<br>Top: {tops.iat[r, c]}"
               if pd.notna(text.iat[r, c]) else "") for c in range(z.shape[1])]
             for r in range(z.shape[0])]
    weeks = z.columns.tolist()
    month_ticks = frame.groupby(frame["date"].dt.to_period("M"))["week"].min()
    fig = go.Figure(go.Heatmap(
        z=z.values, x=weeks, y=[WEEKDAYS[i][:3] for i in z.index], text=hover,
        hoverinfo="text", colorscale=[[0, "#F1F3F8"], [0.15, "#FFE3B3"], [0.5, "#F59E3D"],
                                      [1, "#B4352B"]],
        xgap=2, ygap=2, showscale=False))
    fig.update_xaxes(tickvals=month_ticks.values,
                     ticktext=[p.strftime("%b") for p in month_ticks.index])
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return _style(fig, "Every day of your year, colored by day-to-day spend", height=260)


def money_flow_sankey(df: pd.DataFrame, max_categories: int = 8) -> go.Figure:
    income = df.loc[df["direction"] == "credit", "amount"].sum()
    out = df[df["direction"] == "debit"]
    by_cat = out.groupby("category")["amount"].sum().sort_values(ascending=False)
    if len(by_cat) > max_categories:
        keep = by_cat.head(max_categories - 1)
        by_cat = pd.concat([keep, pd.Series({"Other": by_cat.iloc[max_categories - 1:].sum()})])
    labels = ["Money in"] + by_cat.index.tolist()
    sources = [0] * len(by_cat)
    targets = list(range(1, len(by_cat) + 1))
    values = by_cat.values.tolist()
    leftover = income - out["amount"].sum()
    if leftover > 0:
        labels.append("Left over")
        sources.append(0)
        targets.append(len(labels) - 1)
        values.append(leftover)
    colors = ["#2BB673"] + [CATEGORY_COLORS.get(lbl, "#C9CCD6") for lbl in labels[1:]]
    fig = go.Figure(go.Sankey(
        node=dict(label=[f"{lbl}" for lbl in labels], color=colors, pad=14, thickness=16),
        link=dict(source=sources, target=targets, value=values,
                  color=[_rgba(c, 0.35) for c in colors[1:]],
                  hovertemplate="TT$%{value:,.0f}<extra></extra>")))
    return _style(fig, "Where your money went", height=420)


def category_bars(ins: Insights) -> go.Figure:
    cats = ins.top_categories[::-1]
    fig = go.Figure(go.Bar(
        x=[c.total for c in cats], y=[c.category for c in cats], orientation="h",
        marker_color=[CATEGORY_COLORS.get(c.category, "#999") for c in cats],
        text=[f"{c.share * 100:.0f}%" for c in cats], textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: TT$%{x:,.0f}<extra></extra>"))
    fig.update_xaxes(tickprefix="TT$", tickformat=",.0f")
    fig = _style(fig, "Spending by category", height=60 + 32 * len(cats))
    fig.update_layout(margin=dict(l=10, r=44, t=40, b=10))  # room for the % labels
    return fig


def weekday_bars(df: pd.DataFrame) -> go.Figure:
    daily = daily_spend(df, discretionary=True)
    avg = daily.groupby(daily.index.day_name()).mean().reindex(WEEKDAYS).fillna(0)
    colors = ["#5B8DEF" if d not in ("Friday", "Saturday", "Sunday") else "#E8743B"
              for d in WEEKDAYS]
    fig = go.Figure(go.Bar(x=[d[:3] for d in WEEKDAYS], y=avg.values, marker_color=colors,
                           hovertemplate="%{x}: TT$%{y:,.0f} avg<extra></extra>"))
    fig.update_yaxes(tickprefix="TT$")
    return _style(fig, "Average day-to-day spend by weekday (no bills)")


def payday_curve(df: pd.DataFrame, paydays: list[pd.Timestamp]) -> go.Figure | None:
    since = days_since_payday(df, paydays)
    if since.empty:
        return None
    daily = daily_spend(df, discretionary=True)
    frame = pd.DataFrame({"spend": daily, "since": since}).dropna()
    curve = frame.groupby("since")["spend"].mean()
    curve = curve[curve.index <= 31]
    fig = go.Figure(go.Scatter(x=curve.index, y=curve.values, mode="lines+markers",
                               line=dict(color="#B65CD6", width=3), fill="tozeroy",
                               fillcolor="rgba(182,92,214,0.12)",
                               hovertemplate="Day %{x} after payday: TT$%{y:,.0f}<extra></extra>"))
    fig.update_xaxes(title="Days since payday")
    fig.update_yaxes(tickprefix="TT$")
    return _style(fig, "The payday curve (no bills)")


def category_drift(df: pd.DataFrame) -> go.Figure:
    spend = spending_frame(df)
    pivot = spend.pivot_table(index="month", columns="category", values="amount",
                              aggfunc="sum", fill_value=0)
    shares = pivot.div(pivot.sum(axis=1), axis=0)
    order = pivot.sum().sort_values(ascending=False).index
    fig = go.Figure()
    for cat in order:
        fig.add_trace(go.Bar(x=shares.index, y=shares[cat], name=cat,
                             marker_color=CATEGORY_COLORS.get(cat, "#999"),
                             hovertemplate=f"{cat}: %{{y:.0%}}<extra></extra>"))
    fig.update_yaxes(tickformat=".0%")
    fig = _style(fig, "How your spending mix changed month to month", height=520)
    fig.update_layout(barmode="stack", margin=dict(l=10, r=10, t=40, b=150),
                      legend=dict(orientation="h", yanchor="top", y=-0.12, x=0))
    return fig


def monthly_in_out(df: pd.DataFrame) -> go.Figure:
    g = df.groupby(["month", "direction"])["amount"].sum().unstack(fill_value=0)
    fig = go.Figure()
    if "credit" in g:
        fig.add_trace(go.Bar(x=g.index, y=g["credit"], name="In", marker_color="#2BB673"))
    if "debit" in g:
        fig.add_trace(go.Bar(x=g.index, y=g["debit"], name="Out", marker_color="#E8743B"))
    fig.update_yaxes(tickprefix="TT$", tickformat=",.0f")
    fig = _style(fig, "Money in vs out by month")
    fig.update_layout(barmode="group", legend=dict(orientation="h", yanchor="top", y=-0.12, x=0))
    return fig


def balance_line(df: pd.DataFrame) -> go.Figure | None:
    if df["balance"].isna().all():
        return None
    bal = df.dropna(subset=["balance"]).groupby("date")["balance"].last()
    fig = go.Figure(go.Scatter(x=bal.index, y=bal.values, mode="lines",
                               line=dict(color="#3A63C9", width=2),
                               hovertemplate="%{x|%d %b}: TT$%{y:,.0f}<extra></extra>"))
    fig.update_yaxes(tickprefix="TT$", tickformat=",.0f")
    return _style(fig, "Balance over time")
