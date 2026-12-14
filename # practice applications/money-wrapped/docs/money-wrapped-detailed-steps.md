# Money Wrapped — Detailed Steps by Stage

> **Update (Dec 2026):** the front end is now a FastAPI web app (`src/money_wrapped/api.py` + `src/money_wrapped/static/`) instead of Streamlit. Wherever this plan says Streamlit, read it as the web app. The analysis stages are unchanged.

**Companion to:** `money-wrapped-plan.md` (the overview). This file is the step-by-step "how".

**How to use this:** work top to bottom. Each step is small enough for one sitting (30–90 minutes). Tick it off, commit, move on. Code snippets are starting skeletons, not finished code. Fill them in yourself so you actually learn it.

**Target layout by the end:**

```
money-wrapped/
├── pyproject.toml
├── README.md
├── .gitignore
├── data/
│   ├── private/          # your real statements (git-ignored)
│   └── sample/           # fake statements (committed)
├── src/money_wrapped/
│   ├── __init__.py
│   ├── models.py
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── <yourbank>.py
│   ├── merchants.py
│   ├── categorize.py
│   ├── ai.py
│   ├── insights.py
│   ├── personality.py
│   ├── captions.py
│   ├── charts.py
│   └── share_card.py
├── rules/
│   ├── merchants.yaml
│   └── categories.yaml
├── app/
│   └── streamlit_app.py
├── scripts/
│   ├── make_sample_data.py
│   ├── summary.py
│   └── evaluate_categories.py
└── tests/
    ├── fixtures/
    └── test_*.py
```

---

## Stage 0 — Project Setup (1 week)

### Step 0.1 — Create the repo
- [ ] On GitHub, create a new **public** repo called `money-wrapped` with a README
- [ ] Clone it to your laptop and open it in VS Code

### Step 0.2 — Create the virtual environment
```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Mac/Linux
source .venv/bin/activate
```

### Step 0.3 — Protect your data first
Create `.gitignore` **before** any real statement touches the folder:

```gitignore
.venv/
__pycache__/
*.pyc
.pytest_cache/
.env
data/private/
*.pdf
cache/
```

- [ ] Create `data/private/` and put an empty `.gitkeep`-free folder there (it stays local only)
- [ ] Run `git status` and confirm `data/private/` never shows up

### Step 0.4 — Add `pyproject.toml`
```toml
[project]
name = "money-wrapped"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "pandas",
    "pydantic>=2",
    "pyyaml",
]

[project.optional-dependencies]
dev = ["pytest"]
app = ["streamlit", "plotly", "pillow"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

```bash
pip install -e ".[dev]"
```

### Step 0.5 — Create the folder layout
- [ ] Create `src/money_wrapped/__init__.py`, `tests/`, `scripts/`, `rules/`, `data/sample/`
- [ ] Add one placeholder test so pytest has something to run:

```python
# tests/test_smoke.py
def test_smoke():
    assert True
```

- [ ] Run `pytest` and confirm it passes

### Step 0.6 — README stub and first commit
- [ ] README: one-line pitch, "Status: in development", and a **Privacy** section saying real statements are never committed
- [ ] `git add . && git commit -m "Project setup" && git push`

**✅ Done when:** a fresh clone installs and `pytest` passes, and `git status` never shows real data.

---

## Stage 1 — Ingest (2 weeks)

### Step 1.1 — Export and inspect your statement
- [ ] Download one year of transactions from online banking as CSV (if only PDF is available, start with a few months typed or copied into a CSV for now, and save PDF parsing for Stage 7)
- [ ] Save it as `data/private/statement_2026.csv`
- [ ] Open it in a text editor (not Excel) and write down in `docs/bank-formats.md`:
  - Column names, exactly as written
  - Date format (e.g. `12/03/2026` — is that 12 March or 3 December?)
  - Are debits and credits in **one column** (negative/positive) or **two columns**?
  - Thousands separators or currency symbols in amounts (`TT$1,250.00`)?
  - Any header or footer junk lines

### Step 1.2 — Write the `Transaction` model
```python
# src/money_wrapped/models.py
from datetime import date
from decimal import Decimal
from enum import Enum
from pydantic import BaseModel, field_validator

class Direction(str, Enum):
    DEBIT = "debit"
    CREDIT = "credit"

class Transaction(BaseModel):
    date: date
    description: str
    amount: Decimal          # always positive; direction says which way
    direction: Direction
    balance: Decimal | None = None
    currency: str = "TTD"
    source_bank: str

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("amount must be positive")
        return v

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("description is blank")
        return v
```

Why `Decimal` and not `float`: floats give results like `0.1 + 0.2 = 0.30000000000000004`. Money needs exact values.

### Step 1.3 — Write tests for the model
- [ ] Valid transaction passes
- [ ] Negative amount fails
- [ ] Blank description fails

```python
# tests/test_models.py
import pytest
from datetime import date
from decimal import Decimal
from money_wrapped.models import Transaction, Direction

def test_valid_transaction():
    t = Transaction(date=date(2026, 3, 1), description="MASSY STORES",
                    amount=Decimal("125.50"), direction=Direction.DEBIT,
                    source_bank="testbank")
    assert t.amount == Decimal("125.50")

def test_negative_amount_fails():
    with pytest.raises(ValueError):
        Transaction(date=date(2026, 3, 1), description="X",
                    amount=Decimal("-5"), direction=Direction.DEBIT,
                    source_bank="testbank")
```

### Step 1.4 — Define the parser interface
```python
# src/money_wrapped/parsers/base.py
from pathlib import Path
from typing import Protocol
from money_wrapped.models import Transaction

class StatementParser(Protocol):
    bank_name: str
    def can_parse(self, path: Path) -> bool: ...
    def parse(self, path: Path) -> list[Transaction]: ...
```

Every bank gets its own class with these two methods. Adding a bank later = one new file.

### Step 1.5 — Write a helper to clean amounts
```python
# src/money_wrapped/parsers/base.py (add)
from decimal import Decimal, InvalidOperation

def clean_amount(raw: str) -> Decimal | None:
    """'TT$1,250.00' -> Decimal('1250.00'); '' -> None"""
    if raw is None:
        return None
    s = str(raw).replace("TT$", "").replace("$", "").replace(",", "").strip()
    if not s:
        return None
    try:
        return Decimal(s)
    except InvalidOperation:
        raise ValueError(f"Can't read amount: {raw!r}")
```

- [ ] Test it with: `"1,250.00"`, `"TT$45.00"`, `""`, `"-30.00"`, and a junk value that should raise

### Step 1.6 — Write your bank's parser
```python
# src/money_wrapped/parsers/yourbank.py
from pathlib import Path
import pandas as pd
from money_wrapped.models import Transaction, Direction
from .base import clean_amount

class YourBankParser:
    bank_name = "yourbank"

    def can_parse(self, path: Path) -> bool:
        header = path.read_text(encoding="utf-8", errors="ignore").splitlines()[0]
        return "Transaction Date" in header   # use your real column names

    def parse(self, path: Path) -> list[Transaction]:
        df = pd.read_csv(path, dtype=str).fillna("")
        transactions = []
        for _, row in df.iterrows():
            debit = clean_amount(row["Debit"])
            credit = clean_amount(row["Credit"])
            # decide amount + direction from your format
            ...
            transactions.append(Transaction(...))
        return transactions
```

- [ ] Parse dates with an explicit format, e.g. `datetime.strptime(s, "%d/%m/%Y").date()`. Never let pandas guess day vs month
- [ ] Skip header/footer junk rows
- [ ] Collect bad rows into an errors list instead of crashing on the first one

### Step 1.7 — Build a fake statement generator
You need fake data for tests, demos and the "Try with sample data" button later.

```python
# scripts/make_sample_data.py
# Generates data/sample/sample_statement.csv in YOUR bank's column format
```

- [ ] Include: monthly salary on the same day each month, rent, utilities (T&TEC, WASA, phone), 4–6 subscriptions (Netflix, Spotify, iCloud…), groceries at 3–4 supermarkets, doubles/food spots several times a week, fuel, a few weekend splurges, one "wildest day"
- [ ] Use `random.seed(42)` so the output is the same every run
- [ ] Use invented amounts that look realistic. **Do not copy your real numbers**
- [ ] Commit the generated CSV in `data/sample/`

### Step 1.8 — Test the parser on fixtures
- [ ] Put a tiny 5–10 row fake CSV in `tests/fixtures/yourbank_small.csv` with one debit, one credit, one junk line
- [ ] Tests: correct count, correct directions, correct totals, junk row reported as an error

### Step 1.9 — Summary script and reconciliation
```python
# scripts/summary.py
# Usage: python scripts/summary.py data/private/statement_2026.csv
# Prints: number of transactions, date range, total in, total out, top 5 descriptions
```

- [ ] Run it on your real statement
- [ ] Compare **total in** and **total out** with the bank's own totals. If they don't match, find out why before moving on

**✅ Done when:** a full year loads with zero errors, totals match the bank, and parser tests pass.

---

## Stage 2 — Categorize (2–3 weeks)

### Step 2.1 — Look at your raw descriptions
- [ ] Print every unique description and how often it appears, sorted by count
- [ ] Save to `data/private/descriptions.txt` and read through it. Note the junk patterns: `POS`, card numbers, terminal IDs, dates, branch codes

### Step 2.2 — Write merchant cleanup
```python
# src/money_wrapped/merchants.py
import re

NOISE_PATTERNS = [
    r"^POS\s+",
    r"^PURCHASE\s+",
    r"\b\d{4,}\b",          # long numbers (terminal/card refs)
    r"#\d+",                # store numbers
    r"\d{2}/\d{2}(/\d{2,4})?",  # dates
]

def normalize(description: str) -> str:
    s = description.upper()
    for p in NOISE_PATTERNS:
        s = re.sub(p, " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s
```

- [ ] Test with 10 real-looking examples (made up, not copied) and their expected output

### Step 2.3 — Map cleaned names to friendly merchant names
```yaml
# rules/merchants.yaml
Massy Stores:
  - "MASSY STR"
  - "MASSY STORES"
PriceSmart:
  - "PRICESMART"
Netflix:
  - "NETFLIX"
```

```python
def merchant_name(description: str, aliases: dict[str, list[str]]) -> str:
    cleaned = normalize(description)
    for friendly, patterns in aliases.items():
        if any(p in cleaned for p in patterns):
            return friendly
    return cleaned.title()   # fallback: tidy version of the raw text
```

### Step 2.4 — Define categories
```python
# src/money_wrapped/categorize.py
from enum import Enum

class Category(str, Enum):
    GROCERIES = "Groceries"
    EATING_OUT = "Eating Out"
    STREET_FOOD = "Doubles & Street Food"
    TRANSPORT = "Transport"
    FUEL = "Fuel"
    BILLS = "Bills & Utilities"
    SUBSCRIPTIONS = "Subscriptions"
    SHOPPING = "Shopping"
    ENTERTAINMENT = "Entertainment"
    TRANSFERS = "Transfers"
    CASH = "Cash"
    INCOME = "Income"
    FEES = "Fees"
    OTHER = "Other"
```

### Step 2.5 — Rules file for categories
```yaml
# rules/categories.yaml
Groceries: ["Massy Stores", "PriceSmart", "Xtra Foods", "JTA"]
Subscriptions: ["Netflix", "Spotify", "Apple", "Google"]
Fuel: ["NP", "Unipet"]
Cash: ["ATM", "CASH WITHDRAWAL"]
Fees: ["SERVICE CHARGE", "FEE"]
```

- [ ] Rule order matters: check more specific rules first
- [ ] Any **credit** that repeats monthly from the same source → Income (handled in Stage 3, but tag obvious ones like "SALARY" here)

### Step 2.6 — The categorize function
```python
def categorize(merchant: str, direction: str, rules: dict) -> tuple[Category, str]:
    """Returns (category, method) where method is 'rule' or 'unknown'."""
    for cat_name, keywords in rules.items():
        if any(k.upper() in merchant.upper() for k in keywords):
            return Category(cat_name), "rule"
    return Category.OTHER, "unknown"
```

- [ ] Add a `CategorizedTransaction` model: the `Transaction` fields plus `merchant`, `category`, `method`, `confidence`
- [ ] Run it on your year and print **% categorized by rules**. Add rules until the obvious stuff is covered

### Step 2.7 — Build a labelled test set
- [ ] Export ~100 random transactions to `data/private/labels.csv` with columns `description, merchant, true_category`
- [ ] Fill in `true_category` by hand. This is your ground truth
- [ ] Also make a ~30-row fake version in `tests/fixtures/labels_sample.csv` for committed tests

### Step 2.8 — Accuracy script
```python
# scripts/evaluate_categories.py
# Prints overall accuracy, accuracy by method (rule / ai), and a list of mistakes
```

### Step 2.9 — AI fallback for unknown merchants
```python
# src/money_wrapped/ai.py
from pydantic import BaseModel
from money_wrapped.categorize import Category

class CategoryGuess(BaseModel):
    category: Category
    confidence: float   # 0.0 to 1.0
    reason: str
```

- [ ] Send **only the cleaned merchant name** (never amounts, dates or account info)
- [ ] Ask for structured output matching `CategoryGuess`
- [ ] Batch unknown merchants (e.g. 20 per request) to save cost
- [ ] If confidence is below 0.6, keep it as Other
- [ ] Put your API key in `.env` (already git-ignored) and load it with `python-dotenv`

### Step 2.10 — Cache AI answers
- [ ] Save results to `cache/merchant_categories.json` (git-ignored) as `{merchant: category}`
- [ ] Check the cache before calling the API. Same merchant → never sent twice
- [ ] When the AI is confidently right on a merchant you see often, move it into `rules/` permanently

### Step 2.11 — Measure again
- [ ] Run `evaluate_categories.py` and record results in `docs/accuracy.md`:

| Method | Share of transactions | Accuracy |
| --- | --- | --- |
| Rules | ?% | ?% |
| AI | ?% | ?% |
| Overall | 100% | ?% |

**✅ Done when:** overall accuracy is above 90% on your labelled set, with rules and AI measured separately.

---

## Stage 3 — Insights Engine (2 weeks)

### Step 3.1 — Convert to a DataFrame
- [ ] Function `to_dataframe(transactions) -> pd.DataFrame` with columns: `date, merchant, category, amount, direction`
- [ ] Add helper columns: `weekday`, `month`, `is_weekend`, `signed_amount` (negative for debits)
- [ ] Convert `Decimal` to `float` **only here**, for analysis. Round results to 2 decimals for display

### Step 3.2 — Top merchants and categories
- [ ] `top_merchants(df, n=5)` → merchant, total spent, number of visits
- [ ] `top_categories(df)` → category, total, % of spending
- [ ] Exclude Transfers and Income from spending totals

### Step 3.3 — Wildest day and quietest week
- [ ] `wildest_day(df)` → date, total, what was bought that day
- [ ] `quietest_week(df)` → the 7-day stretch with the lowest spend (use `resample("W")` or a rolling window)

### Step 3.4 — Recurring charge detector
Logic to implement:
1. Group debits by merchant
2. Keep merchants with 3+ charges
3. Calculate the days between consecutive charges
4. If the gaps are consistent (e.g. all between 26 and 35 days → monthly; 6–8 → weekly; 360–370 → yearly)
5. And the amounts are similar (within ~10% of the median)
6. → It's recurring

- [ ] Return: merchant, typical amount, frequency, yearly cost, last charge date
- [ ] Test with fake data: a clean monthly subscription (detected), a random grocery store (not detected), a subscription with a price increase (still detected)

### Step 3.5 — Payday detection
- [ ] Find credits that repeat monthly from the same source with similar amounts → salary
- [ ] Label every day as "days since payday"
- [ ] Compare average daily spend in the first 7 days after payday vs the last 7 days before the next one

### Step 3.6 — Anomaly flags
- [ ] For each merchant with 5+ transactions, compute the median amount
- [ ] Flag any charge more than 3x the median (keep it simple; tune later)
- [ ] Return: date, merchant, amount, usual amount

### Step 3.7 — Personality rules
```python
# src/money_wrapped/personality.py
PERSONALITIES = [
    {
        "name": "Weekend Warrior",
        "test": lambda s: s["weekend_share"] > 0.45,
        "blurb": "Monday to Thursday you're a monk. Friday, you're a legend.",
    },
    {
        "name": "Subscription Hoarder",
        "test": lambda s: s["subscription_count"] >= 6,
        "blurb": "You collect streaming services like Infinity Stones.",
    },
    {
        "name": "Payday Royalty",
        "test": lambda s: s["payday_ratio"] > 1.8,
        "blurb": "Payday week you live like royalty. The week before, not so much.",
    },
    # Death by Doubles, The Steady Saver, Late Night Shopper, Loyal Regular...
]
```

- [ ] Compute a `stats` dict once (weekend_share, subscription_count, payday_ratio, street_food_visits…)
- [ ] Pick the personality whose rule is strongest, with a fallback ("The Balanced One")
- [ ] Write 6–8 personalities so different people get different results

### Step 3.8 — One `Insights` object
```python
# src/money_wrapped/insights.py
class Insights(BaseModel):
    period_start: date
    period_end: date
    total_in: float
    total_out: float
    top_merchants: list[MerchantStat]
    top_categories: list[CategoryStat]
    wildest_day: DayStat
    recurring: list[RecurringCharge]
    anomalies: list[Anomaly]
    payday_ratio: float | None
    personality: Personality

def build_insights(transactions: list[CategorizedTransaction]) -> Insights: ...
```

The UI and the AI roast only ever see `Insights`, never raw transactions.

### Step 3.9 — Test every insight
- [ ] Use the fake sample statement, where you know the right answers because you generated them
- [ ] Each function gets at least one test

### Step 3.10 — The laugh test
- [ ] Run `build_insights` on your real year
- [ ] Write down the 3 stats that surprised you or made you laugh. These become your first slides

**✅ Done when:** three stats make you laugh and all insight tests pass.

---

## Stage 4 — Wrapped MVP (2–3 weeks)

### Step 4.1 — Install app dependencies
```bash
pip install -e ".[dev,app]"
```

### Step 4.2 — Basic app skeleton
```python
# app/streamlit_app.py
import streamlit as st

st.set_page_config(page_title="Money Wrapped", page_icon="💸", layout="centered")

if "slide" not in st.session_state:
    st.session_state.slide = 0
if "insights" not in st.session_state:
    st.session_state.insights = None

if st.session_state.insights is None:
    show_upload_page()
else:
    show_slide(st.session_state.slide)
```

```bash
streamlit run app/streamlit_app.py
```

### Step 4.3 — Upload page
- [ ] `st.file_uploader("Upload your statement (CSV)", type=["csv"])`
- [ ] Process the upload **in memory** (the uploaded file object), never save it to disk
- [ ] Show the privacy line right under the button: *"Processed in memory. Never stored."*
- [ ] Add a **Try with sample data** button that loads `data/sample/sample_statement.csv`
- [ ] Friendly error if the format isn't recognized: "We don't support this bank yet"

### Step 4.4 — Slide navigation
- [ ] Each slide is a function: `slide_intro`, `slide_top_merchant`, `slide_personality`, `slide_wildest_day`, `slide_subscriptions`, `slide_what_if`, `slide_summary`
- [ ] Next and Back buttons update `st.session_state.slide`
- [ ] Progress dots at the top (e.g. `● ● ○ ○ ○ ○`)

### Step 4.5 — Make it look like Wrapped
- [ ] Big bold numbers, one idea per slide, short text
- [ ] A different background color per slide, using `st.markdown` with a small `<style>` block
- [ ] Test it on your phone (Streamlit prints a Network URL you can open on the same Wi-Fi)

### Step 4.6 — Caption templates
```python
# src/money_wrapped/captions.py
import random

TOP_MERCHANT = [
    "You and {merchant} are in a committed relationship.",
    "{merchant} should send you a Christmas card. {visits} visits!",
    "If {merchant} had a VIP list, you'd be on it.",
]

def caption(templates: list[str], **values) -> str:
    return random.choice(templates).format(**values)
```

- [ ] Write 3 variations for each slide
- [ ] Use a fixed random seed per user session so captions don't change when the page reloads

### Step 4.7 — "What if" comparisons
```yaml
# rules/what_if.yaml
- name: "a return flight to Miami"
  price: 3500
- name: "a new phone"
  price: 6000
- name: "Carnival fete tickets"
  price: 700
```

- [ ] Pick the comparison closest to a category's yearly total (e.g. Eating Out)
- [ ] Mark these as rough reference prices you update yourself

### Step 4.8 — Share card with Pillow
- [ ] 1080×1920 image (story size)
- [ ] Shows: personality name, top merchant, top category, total year, app name
- [ ] **No account numbers, no balances**, nothing sensitive
- [ ] `st.download_button` to save it

### Step 4.9 — Deploy
- [ ] Add `requirements.txt` (Streamlit Community Cloud reads it)
- [ ] Deploy to Streamlit Community Cloud or Render
- [ ] Turn off any logging of uploaded file contents

### Step 4.10 — The friend test
- [ ] Send the link to 2–3 friends and ask them to try **sample data** first
- [ ] Watch for: where they get confused, which slide they screenshot, what they say out loud

**✅ Done when:** a friend screenshots a slide without being asked.

---

## Stage 5 — Nerd Mode (2–3 weeks)

### Step 5.1 — Add the Nerd Mode page
- [ ] A button on the last Wrapped slide: **"Show me the real data 🤓"**
- [ ] Separate page or tab using `st.tabs`

### Step 5.2 — Summary metrics row
- [ ] `st.metric` tiles: Total in, Total out, Net, Average monthly spend, Number of subscriptions

### Step 5.3 — Calendar heatmap
- [ ] Plotly heatmap with weeks as columns, weekdays as rows, color = daily spend
- [ ] Hover shows the date, total and top merchant that day

### Step 5.4 — Money flow Sankey
- [ ] Nodes: Income → categories → (optionally) top merchants
- [ ] Build source/target/value lists from `top_categories`
- [ ] Group tiny categories into "Other" so it stays readable

### Step 5.5 — Subscription table
- [ ] Columns: merchant, typical amount, frequency, yearly cost, last charged
- [ ] Sort by yearly cost, with a total row

### Step 5.6 — Patterns
- [ ] Bar chart: average spend by day of the week
- [ ] Line chart: average daily spend by "days since payday"

### Step 5.7 — Category drift
- [ ] Stacked bar or 100% area chart: category share by month

### Step 5.8 — Burn rate and forecast
- [ ] Average daily spend over the last 30 days
- [ ] Projected month-end balance = current balance − (daily rate × days left), if balance data exists
- [ ] Label it clearly as an estimate

### Step 5.9 — Anomalies list
- [ ] Table of flagged charges with "usual amount" next to each

### Step 5.10 — CSV export
- [ ] `st.download_button` with the cleaned, categorized transactions (date, merchant, category, amount, direction)

**✅ Done when:** a data-loving friend spends five minutes in Nerd Mode and finds something new.

---

## Stage 6 — Fun Upgrades (2–3 weeks)

### Step 6.1 — Roast input
- [ ] Build a small, safe summary from `Insights`: personality, top 3 merchants, top categories as percentages, subscription count, wildest day total
- [ ] **Not included:** income, balances, account details, raw transactions

### Step 6.2 — Roast prompt
- [ ] System instructions: playful, short (4–6 lines), poke at habits only
- [ ] Explicit never-list: income level, debt, money struggles, body, appearance, anything about health
- [ ] Ask for structured output: `{"roast": str, "closing_compliment": str}` so it always ends kindly

### Step 6.3 — Tone options
- [ ] Gentle, Honest, Savage, using a radio button that changes one line in the prompt

### Step 6.4 — Test roasts
- [ ] Create 3 fake profiles in `tests/fixtures/` (big saver, big spender, subscription hoarder)
- [ ] Generate roasts for each tone and read them all
- [ ] Write a simple check that flags roasts containing words from your never-list

### Step 6.5 — More personalities and captions
- [ ] Expand to 10–12 personalities
- [ ] Add T&T flavor where it fits naturally (doubles, fetes, PriceSmart runs, limes)

**✅ Done when:** roasts are funny on your data and all three fake profiles, and the never-list check passes.

---

## Stage 7 — Scale and Connect (ongoing)

### Step 7.1 — PDF statements
- [ ] Use `pdfplumber` to extract tables page by page
- [ ] Write a `YourBankPDFParser` that outputs the same `Transaction` model
- [ ] Reconcile totals exactly like Step 1.9

### Step 7.2 — More banks
- [ ] Ask friends (with permission) for the **column headers only** of their bank's CSV export, or fake a sample in that format
- [ ] One parser per bank; `can_parse()` auto-detects which one to use
- [ ] Document each format in `docs/bank-formats.md`

### Step 7.3 — In-browser processing
- [ ] Look at **stlite**, which runs Streamlit apps in the browser using Pyodide
- [ ] Goal: the statement never leaves the user's device
- [ ] Note the trade-off: AI features need a server call, so keep them optional and send only `Insights`

### Step 7.4 — TT Finance Index bridge
- [ ] Detect money sitting in low-interest savings (needs balance data)
- [ ] Slide: *"You kept TT$X in an account earning almost nothing."*
- [ ] Link to TT Finance Index comparisons, with its "not financial advice" note

### Step 7.5 — Payments
- [ ] Free: basic Wrapped
- [ ] Paid (one-time): full deck, roast mode, year-over-year comparison
- [ ] Check which payment providers support payouts to T&T before choosing one

### Step 7.6 — Launch
- [ ] Short screen-recorded demo using sample data
- [ ] Post on TikTok/Instagram in early January ("I made Spotify Wrapped for my bank account")
- [ ] Add to your portfolio site and CV with the accuracy numbers from `docs/accuracy.md`

---

## Quick Checklist of Ground Rules

- [ ] Real statements only in `data/private/` (git-ignored)
- [ ] Nothing from work, ever
- [ ] AI sees cleaned merchant names (Stage 2) or `Insights` (Stage 6), never raw statements
- [ ] Share cards contain no balances or account details
- [ ] Roasts poke at habits, never at income, debt or hardship
- [ ] Every insight has a test; categorization accuracy is measured, not guessed
