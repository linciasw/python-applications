# Money Wrapped: Step-by-Step Build

This takes you from an empty folder to a working web app. Every step tells you which file to open, exactly what to type, what the code means, and what you should see when you run it.

**What you're building:** someone uploads a bank statement and gets a Spotify-Wrapped-style story about their money. Nerd Mode shows the data behind it. There are no accounts, and nothing is stored.

## How to use this guide

- **Type the code instead of pasting it.** It's slower, and that's how it sticks.
- **Create** means make a new file with exactly this content.
- **Add to the bottom** means keep the file and put this at the end. In Python, leave two blank lines first.
- **Replace** means find the old part shown and swap it for the new part.
- Run the command at the end of each step. If your result differs, fix it before moving on.
- Each section ends with a **Your turn** task and exam questions. Answers are at the end.
- Test counts assume only the tests in this guide. If you've added your own, your number will be higher.

## The sections

| # | Section | What works when you finish |
|---|---|---|
| 0 | Setup | Your project runs Python and tests |
| 1 | Fake data | A year of pretend transactions |
| 2 | Categories | KFC becomes "Fast food" |
| 3 | Stats | Totals, top merchants, streaks |
| 4 | Story cards | Wrapped, in your terminal |
| 5 | Backend | Your Python answers web requests |
| 6 | Front end | The story in your browser |
| 7 | Nerd Mode | Charts, table, category fixes |
| 8 | Real statements | Upload your own CSV |
| 9 | Privacy and launch | It's online |

## How the pieces fit

```
CSV -> parser -> transactions -> categories
    -> stats -> cards -> API -> browser
```

Each piece hands its result to the next one. Fake data skips the parser, so you can build everything else first and leave the messy bank files for later.

---

# Section 0: Setup

### Step 0.1: Make the folders

You need Python 3.11 or newer. Check with `python --version`.

In VS Code, open a terminal inside your repo's `# practice applications` folder and run these one at a time:

```
mkdir money-wrapped-from-scratch
cd money-wrapped-from-scratch
mkdir app
mkdir tests
mkdir static
```

- `app` holds your Python code.
- `tests` holds the code that checks your code.
- `static` holds the web page.

Then open the `money-wrapped-from-scratch` folder in VS Code. Run every command in this guide from that folder.

### Step 0.2: Create a virtual environment

A virtual environment is a private set of Python packages for this project, so it can't clash with your others.

```
python -m venv .venv
```

Turn it on. In Windows PowerShell:

```
.venv\Scripts\Activate.ps1
```

On Mac or Linux:

```
source .venv/bin/activate
```

**You should see** `(.venv)` at the start of your terminal line. Turn it on again every time you open a new terminal.

If PowerShell says scripts are disabled, run this and try again. It only affects the current window:

```
Set-ExecutionPolicy -Scope Process RemoteSigned
```

### Step 0.3: Install the test tool

```
python -m pip install pytest
```

### Step 0.4: Protect your private files

Your repo is public, so do this before anything else.

**Create** `.gitignore`:

```
.venv/
__pycache__/
.pytest_cache/
.env
private/
*.csv
```

Git now ignores anything in a `private` folder, and every CSV file. Your real statement can't be committed by accident.

### Step 0.5: Mark `app` as a package

**Create** `app/__init__.py` and leave it empty. It lets you write `from app.models import ...` in other files.


### Step 0.6: Save your progress

```
git add .
git commit -m "Set up Money Wrapped project"
```

Do this at the end of every section, with a message about what you added.

---

# Section 1: Fake data

**Goal:** a year of believable transactions, with no bank involved.

### Step 1.1: Describe a transaction

Every bank's file looks different. You'll turn them all into one shape, so the rest of the app only ever has to understand this one.

**Create** `app/models.py`:

```python
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Transaction:
    date: date
    description: str
    amount: Decimal
    merchant: str = ""
    category: str = "Uncategorised"
```

**What it means:**

- `@dataclass` writes the boring setup code for you, so you can call `Transaction(day, "KFC", amount)`.
- `frozen=True` means a transaction can't be changed after it's made. That prevents one function from quietly spoiling data another one is using.
- `Decimal` stores money exactly. With ordinary decimals (`float`), Python says `0.1 + 0.2` is `0.30000000000000004`.
- `amount` is negative for money out and positive for money in.
- `merchant` and `category` have default values because you don't know them yet. Section 2 fills them in.

**Try it.** Type `python` to open the Python prompt, then enter these lines:

```python
from datetime import date
from decimal import Decimal
from app.models import Transaction
t = Transaction(date(2026, 1, 5), "KFC", Decimal("-45.50"))
t
t.amount = 5
```

**You should see** the transaction printed, then an error ending in `cannot assign to field 'amount'`. That error is what you want. Type `exit()` to leave.

### Step 1.2: Start the generator with the regular payments

**Create** `app/demo_data.py`:

```python
import random
from datetime import date, timedelta
from decimal import Decimal

from app.models import Transaction

YEAR = 2026


def random_price(rng, low, high):
    """Return a money-out amount between low and high dollars."""
    cents = rng.randint(low * 100, high * 100)
    return -Decimal(cents) / 100


def monthly_payments(rng):
    """Salary, rent, bills, a subscription and savings, every month."""
    result = []
    for month in range(1, 13):
        result += [
            Transaction(date(YEAR, month, 1), "RENT PAYMENT", Decimal("-3200.00")),
            Transaction(date(YEAR, month, 5), "T&TEC BILL 99812", random_price(rng, 150, 260)),
            Transaction(date(YEAR, month, 12), "STREAMFLIX.COM", Decimal("-65.00")),
            Transaction(date(YEAR, month, 25), "SALARY ACME LTD", Decimal("9500.00")),
            Transaction(date(YEAR, month, 26), "TRANSFER TO SAVINGS", Decimal("-1000.00")),
        ]
    return result
```

**What it means:**

- `rng` is a random number generator that you pass in. You'll see why in Step 1.4.
- `random_price` picks a whole number of cents, then divides by 100. Whole numbers are exact, so the result is too.
- `range(1, 13)` counts 1 to 12. Python stops before the last number.

### Step 1.3: Add everyday spending

**Add to the bottom** of `app/demo_data.py`:

```python
# description, lowest price, highest price, chance of it happening each day
EVERYDAY = [
    ("KFC #0423 POS", 35, 90, 0.16),
    ("MASSY STORES #12", 80, 450, 0.14),
    ("NP STATION 44", 100, 200, 0.08),
    ("CINEMA ONE", 60, 150, 0.04),
    ("PHARMACY PLUS 7", 30, 180, 0.03),
    ("JN ENTERPRISES 221", 40, 120, 0.03),
]


def everyday_purchases(rng):
    """Walk through the year one day at a time and roll the dice for each shop."""
    result = []
    quiet_start, quiet_end = date(YEAR, 7, 13), date(YEAR, 7, 24)
    day = date(YEAR, 1, 1)
    while day.year == YEAR:
        if not quiet_start <= day <= quiet_end:
            for description, low, high, chance in EVERYDAY:
                if rng.random() < chance:
                    result.append(Transaction(day, description, random_price(rng, low, high)))
        day += timedelta(days=1)
    return result
```

**What it means:**

- `rng.random()` gives a number from 0 to 1. It's below `0.16` about 16% of the time, so KFC happens on roughly 16% of days.
- `timedelta(days=1)` moves to the next day and handles month ends for you.
- The quiet period in July is a **planted story**. In Section 3 you'll check that your code finds it.

### Step 1.4: Add the special events and join it all up

**Add to the bottom** of `app/demo_data.py`:

```python
def special_events(rng):
    """Stories we plant on purpose, so we can check the app finds them."""
    result = [
        Transaction(date(YEAR, 8, 3), "CARIBBEAN AIRLINES", Decimal("-3850.00")),
        Transaction(date(YEAR, 9, 9), "SHOE WORLD REFUND", Decimal("250.00")),
        Transaction(date(YEAR, 9, 2), "SHOE WORLD", Decimal("-250.00")),
    ]
    for day in range(10, 24):
        result.append(Transaction(date(YEAR, 12, day), "GIFT SHOP", random_price(rng, 80, 400)))
    return result


def generate_demo(seed=42):
    """Return a year of fake transactions, oldest first."""
    rng = random.Random(seed)
    transactions = monthly_payments(rng) + everyday_purchases(rng) + special_events(rng)
    return sorted(transactions, key=lambda t: t.date)
```

**What it means:**

- `random.Random(seed)` makes the "random" numbers repeatable. Seed 42 gives the same year every time, so you can test against it.
- `key=lambda t: t.date` tells `sorted` to compare transactions by their date.

### Step 1.5: Look at it

**Create** `show_demo.py` in the main folder:

```python
from app.demo_data import generate_demo

transactions = generate_demo()
print("How many:", len(transactions))
for t in transactions[:5]:
    print(t.date, f"{t.amount:>10,.2f}", t.description)
print("Net for the year:", f"{sum(t.amount for t in transactions):,.2f}")
```

`f"{t.amount:>10,.2f}"` means right-align in 10 spaces, add commas, and show 2 decimal places.

**Run it:**

```
python show_demo.py
```

**You should see:**

```
How many: 243
2026-01-01  -3,200.00 RENT PAYMENT
2026-01-01     -42.67 KFC #0423 POS
2026-01-01     -92.57 CINEMA ONE
2026-01-05    -254.76 T&TEC BILL 99812
2026-01-05    -272.13 MASSY STORES #12
Net for the year: 30,706.84
```

### Step 1.6: Write your first tests

A test is a function that runs your code and uses `assert` to say what must be true.

**Create** `tests/test_demo_data.py`:

```python
from app.demo_data import generate_demo


def test_same_seed_gives_same_data():
    assert generate_demo(seed=1) == generate_demo(seed=1)


def test_different_seed_gives_different_data():
    assert generate_demo(seed=1) != generate_demo(seed=2)


def test_oldest_comes_first():
    dates = [t.date for t in generate_demo()]
    assert dates == sorted(dates)
```

**Run them:**

```
python -m pytest
```

**You should see** `3 passed`. Commit your work.

### Your turn

Add a shop you use to `EVERYDAY`, run `show_demo.py`, and watch the count change. Then take it out again so your numbers keep matching this guide.

### Exam questions

1. Why is `Decimal(0.1)` wrong when `Decimal("0.1")` is right?
2. What would go wrong with your tests if the generator had no seed?

---

# Section 2: Categories

**Goal:** turn `KFC #0423 POS` into merchant "KFC", category "Fast food".

### Step 2.1: Write the rules

You'll use a simple list of rules instead of AI. Rules are free and fast, you can explain every answer, and no bank data leaves your server.

**Create** `app/categories.py`:

```python
import re
from dataclasses import replace

# keyword to look for, name to show, category. The first match wins.
RULES = [
    ("TRANSFER TO", "Transfer", "Transfers"),
    ("SALARY", "Salary", "Income"),
    ("RENT", "Rent", "Housing"),
    ("T&TEC", "T&TEC", "Bills"),
    ("WASA", "WASA", "Bills"),
    ("DIGICEL", "Digicel", "Bills"),
    ("STREAMFLIX", "Streamflix", "Subscriptions"),
    ("KFC", "KFC", "Fast food"),
    ("MASSY STORES", "Massy Stores", "Groceries"),
    ("NP", "NP", "Transport"),
    ("CINEMA", "Cinema One", "Entertainment"),
    ("PHARMACY", "Pharmacy Plus", "Health"),
    ("CARIBBEAN AIRLINES", "Caribbean Airlines", "Travel"),
    ("SHOE WORLD", "Shoe World", "Shopping"),
    ("GIFT SHOP", "Gift Shop", "Shopping"),
]

CATEGORIES = sorted({category for _, _, category in RULES} | {"Uncategorised"})
```

**What it means:**

- Each rule is a group of three values. Adding a merchant later means adding one line.
- **Order matters**, because the first match wins. Put specific keywords above general ones.
- `{... for ...}` builds a set, which removes duplicates. `_` means "I don't need this value".

### Step 2.2: Clean up the text

**Add to the bottom** of `app/categories.py`:

```python
def normalise(description):
    """'KFC #0423 pos' becomes 'KFC POS'."""
    text = re.sub(r"[^A-Z& ]", " ", description.upper())
    return " ".join(text.split())
```

**What it means:**

- `re.sub(pattern, " ", text)` replaces every match with a space.
- `[^A-Z& ]` means "any character that is **not** a letter, `&` or space". The `&` stays so that `T&TEC` survives.
- `" ".join(text.split())` squashes several spaces into one.

### Step 2.3: Apply the rules

**Add to the bottom** of `app/categories.py`:

```python
def categorise(transaction):
    """Return a copy of the transaction with merchant and category filled in."""
    text = normalise(transaction.description)
    for keyword, merchant, category in RULES:
        if re.search(rf"\b{re.escape(keyword)}\b", text):
            return replace(transaction, merchant=merchant, category=category)

    merchant = text.title() or "Unknown"
    category = "Income" if transaction.amount > 0 else "Uncategorised"
    return replace(transaction, merchant=merchant, category=category)
```

**What it means:**

- `\b` means "edge of a word". Without it, the rule `RENT` would also match `CURRENT`.
- `re.escape` treats symbols in the keyword as plain text.
- `replace` makes a copy with some fields changed, because the original is frozen.
- If nothing matches, money in counts as income, and money out is honestly labelled `Uncategorised`. A blank is better than a wrong guess.
- A refund from a shop you have a rule for keeps that shop's category. That way it cancels out the purchase instead of looking like income.

### Step 2.4: Test it

**Create** `tests/test_categories.py`:

```python
from datetime import date
from decimal import Decimal

from app.categories import categorise, normalise
from app.models import Transaction


def run(description, amount="-10"):
    return categorise(Transaction(date(2026, 1, 1), description, Decimal(amount)))


def test_normalise_removes_numbers_and_symbols():
    assert normalise("KFC #0423 pos") == "KFC POS"
    assert normalise("T&TEC BILL 99812") == "T&TEC BILL"


def test_known_merchant():
    result = run("KFC #0423 POS")
    assert result.merchant == "KFC"
    assert result.category == "Fast food"


def test_keyword_must_be_a_whole_word():
    assert run("CURRENT AFFAIRS LTD").category == "Uncategorised"


def test_unknown_money_in_is_income():
    assert run("MYSTERY PAYER", "50").category == "Income"


def test_refund_keeps_the_shop_category():
    assert run("SHOE WORLD REFUND", "250").category == "Shopping"
```

`run` is a small helper, so each test only mentions the part it cares about.

**Run** `python -m pytest`. **You should see** `8 passed`.

### Step 2.5: Find what your rules miss

**Create** `show_unknown.py`:

```python
from collections import Counter

from app.categories import categorise
from app.demo_data import generate_demo

transactions = [categorise(t) for t in generate_demo()]
unknown = Counter(t.merchant for t in transactions if t.category == "Uncategorised")
print("Uncategorised:", sum(unknown.values()), "of", len(transactions))
for merchant, count in unknown.most_common(20):
    print(count, merchant)
```

`Counter` counts how often each value appears, and `most_common` sorts the result.

**Run** `python show_unknown.py`. **You should see:**

```
Uncategorised: 11 of 243
11 Jn Enterprises
```

That one is left unknown on purpose. With your real statement, this list tells you which rule to write next. Commit.

### Your turn

Add rules for five places you really spend money, and write a test for one of them.

### Exam questions

3. The rules are `("MASSY", "Massy", "Shopping")` and then `("MASSY STORES", "Massy Stores", "Groceries")`. What happens to your groceries, and how do you fix it?
4. Why should moving money to savings not count as spending?

---

# Section 3: Stats

**Goal:** turn the list into numbers you trust. Each function takes transactions and returns an answer. It doesn't print anything, which makes it easy to test.

### Step 3.1: Decide what counts as spending

**Create** `app/stats.py`:

```python
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal

ZERO = Decimal("0")
NOT_SPENDING = {"Income", "Transfers"}
FIXED = {"Housing", "Bills"}


def spending(transactions):
    """Everything except income and transfers. Refunds stay in, so they cancel out."""
    return [t for t in transactions if t.category not in NOT_SPENDING]


def everyday(transactions):
    """Spending you choose, so no rent or bills."""
    return [t for t in spending(transactions) if t.category not in FIXED]


def total_spent(transactions):
    return -sum((t.amount for t in spending(transactions)), ZERO)


def total_income(transactions):
    return sum((t.amount for t in transactions if t.category == "Income"), ZERO)
```

**What it means:**

- `everyday` exists because "your biggest spending day was rent day" isn't a fun fact.
- `sum(..., ZERO)` starts from a `Decimal`, so an empty list still gives a `Decimal`.
- The minus sign in `total_spent` turns the negative total into a normal positive number.

### Step 3.2: Group by category and month

**Add to the bottom** of `app/stats.py`:

```python
def by_category(transactions):
    """{'Groceries': 8200.50, ...}, largest first."""
    totals = defaultdict(lambda: ZERO)
    for t in spending(transactions):
        totals[t.category] -= t.amount
    return dict(sorted(totals.items(), key=lambda item: item[1], reverse=True))


def by_month(transactions):
    """{'2026-01': 5100.00, ...}, in date order."""
    totals = defaultdict(lambda: ZERO)
    for t in spending(transactions):
        totals[t.date.strftime("%Y-%m")] -= t.amount
    return dict(sorted(totals.items()))
```

**What it means:**

- `defaultdict(lambda: ZERO)` is a dictionary where every new key starts at zero, so you can add to it straight away.
- `-=` with a negative amount makes the total go up.
- `item[1]` is the value in each key and value pair, so this sorts by amount.

### Step 3.3: Find the interesting things

**Add to the bottom** of `app/stats.py`:

```python
def top_merchants(transactions, limit=5):
    """[('KFC', 58), ...] by number of visits. Health is private, so we skip it."""
    visits = Counter(
        t.merchant
        for t in everyday(transactions)
        if t.amount < 0 and t.category != "Health"
    )
    return visits.most_common(limit)


def biggest_day(transactions):
    """(date, amount) for the day with the most everyday spending, or None."""
    totals = defaultdict(lambda: ZERO)
    for t in everyday(transactions):
        totals[t.date] -= t.amount
    if not totals:
        return None
    return max(totals.items(), key=lambda item: item[1])


def quiet_streak(transactions):
    """The longest run of days in a row with no everyday purchase."""
    if not transactions:
        return 0
    busy_days = {t.date for t in everyday(transactions) if t.amount < 0}
    day = min(t.date for t in transactions)
    last_day = max(t.date for t in transactions)
    best = current = 0
    while day <= last_day:
        current = 0 if day in busy_days else current + 1
        best = max(best, current)
        day += timedelta(days=1)
    return best
```

**What it means:**

- `biggest_day` returns `None` when there's nothing to report. Whoever uses it has to handle that.
- `quiet_streak` walks through the calendar. A purchase resets the counter to 0, and a quiet day adds 1. `best` remembers the highest it reached.

### Step 3.4: Find subscriptions

A subscription is the same merchant, the same amount, about a month apart, at least three times.

**Add to the bottom** of `app/stats.py`:

```python
def recurring(transactions):
    """[('Streamflix', 65.00, 12), ...]: merchant, amount, number of payments."""
    groups = defaultdict(list)
    for t in everyday(transactions):
        if t.amount < 0:
            groups[(t.merchant, -t.amount)].append(t.date)

    found = []
    for (merchant, amount), dates in groups.items():
        dates.sort()
        gaps = [(later - earlier).days for earlier, later in zip(dates, dates[1:])]
        if len(dates) >= 3 and all(26 <= gap <= 35 for gap in gaps):
            found.append((merchant, amount, len(dates)))
    return found
```

**What it means:**

- The dictionary key is a pair, `(merchant, amount)`, so $65 and $80 payments to the same company are separate groups.
- `zip(dates, dates[1:])` pairs each date with the next one: 1st with 2nd, 2nd with 3rd, and so on.
- 26 to 35 days allows for short months, weekends and holidays.

### Step 3.5: Collect everything in one place

**Add to the bottom** of `app/stats.py`:

```python
def compute_stats(transactions):
    dates = [t.date for t in transactions]
    income = total_income(transactions)
    spent = total_spent(transactions)
    return {
        "days": (max(dates) - min(dates)).days + 1 if dates else 0,
        "total_income": income,
        "total_spent": spent,
        "net": income - spent,
        "by_category": by_category(transactions),
        "by_month": by_month(transactions),
        "top_merchants": top_merchants(transactions),
        "biggest_day": biggest_day(transactions),
        "quiet_streak": quiet_streak(transactions),
        "recurring": recurring(transactions),
    }
```

The `+ 1` is there because 1 January to 3 January is three days, but subtracting the dates gives 2.

### Step 3.6: Test with small lists

Use lists so small that you can work out the answer in your head.

**Create** `tests/test_stats.py`:

```python
from datetime import date
from decimal import Decimal

from app.models import Transaction
from app.stats import compute_stats, quiet_streak, recurring, total_spent


def tx(month, day, merchant, amount, category="Fast food"):
    return Transaction(date(2026, month, day), merchant, Decimal(amount), merchant, category)


def test_transfers_do_not_count_as_spending():
    items = [tx(1, 1, "KFC", "-40"), tx(1, 2, "Transfer", "-1000", "Transfers")]
    assert total_spent(items) == Decimal("40")


def test_refund_reduces_spending():
    items = [tx(1, 1, "Shop", "-100"), tx(1, 5, "Shop", "30")]
    assert total_spent(items) == Decimal("70")


def test_quiet_streak_counts_the_days_between():
    items = [tx(1, 1, "KFC", "-40"), tx(1, 5, "KFC", "-40")]
    assert quiet_streak(items) == 3


def test_recurring_finds_monthly_payments():
    items = [tx(m, 12, "Streamflix", "-65") for m in (1, 2, 3)]
    assert recurring(items) == [("Streamflix", Decimal("65"), 3)]


def test_recurring_ignores_random_visits():
    items = [tx(1, d, "KFC", "-40") for d in (1, 3, 9)]
    assert recurring(items) == []


def test_no_transactions_does_not_crash():
    stats = compute_stats([])
    assert stats["total_spent"] == 0
    assert stats["biggest_day"] is None
```

**Run** `python -m pytest`. **You should see** `14 passed`.

### Step 3.7: Check it finds your planted stories

**Create** `show_stats.py`:

```python
from app.categories import categorise
from app.demo_data import generate_demo
from app.stats import compute_stats

transactions = [categorise(t) for t in generate_demo()]
for name, value in compute_stats(transactions).items():
    if isinstance(value, dict):
        print(name)
        for key, amount in value.items():
            print(f"   {key:<15}{amount:>12,.2f}")
    else:
        print(name, "=", value)
```

**Run** `python show_stats.py`. **You should see:**

```
days = 365
total_income = 114000.00
total_spent = 71293.16
net = 42706.84
by_category
   Housing           38,400.00
   Groceries         11,176.05
   Transport          4,418.94
   Fast food          3,977.08
   Travel             3,850.00
   Shopping           3,241.94
   Bills              2,357.94
   Entertainment      1,513.07
   Uncategorised        804.42
   Subscriptions        780.00
   Health               773.72
by_month
   2026-01            5,803.37
   2026-02            5,584.70
   2026-03            4,167.80
   2026-04            4,334.09
   2026-05            5,447.19
   2026-06            6,204.33
   2026-07            4,520.11
   2026-08            9,146.59
   2026-09            4,769.01
   2026-10            6,424.33
   2026-11            4,881.86
   2026-12           10,009.78
top_merchants = [('KFC', 62), ('Massy Stores', 42), ('NP', 30), ('Cinema One', 14), ('Gift Shop', 14)]
biggest_day = (datetime.date(2026, 8, 3), Decimal('3850.00'))
quiet_streak = 15
recurring = [('Streamflix', Decimal('65.00'), 12)]
```

Find each planted story: the KFC habit, the August flight, the quiet July, the December spike and the subscription. Commit.

### Your turn

Write `average_per_day(transactions)`: total spent divided by the number of days covered. Test it with two purchases a week apart, and make sure an empty list doesn't crash it.

### Exam questions

5. Someone spends $700 over 5 days in a 7-day week. What's the daily average, and what's the common mistake?
6. Why would "exactly 30 days apart" miss real subscriptions?

---

# Section 4: Story cards

**Goal:** turn numbers into something fun. You'll read your Wrapped in the terminal.

Two rules shape this section:

- **Each card is its own function.** It returns a card, or `None` when there's nothing interesting to say. You can add one without touching the others.
- **Only `body` may contain dollar amounts.** `share_text` is the safe version for showing other people.

### Step 4.1: Describe a card

**Create** `app/cards.py`:

```python
from dataclasses import dataclass
from datetime import datetime

from app.stats import FIXED


@dataclass(frozen=True)
class Card:
    title: str
    headline: str
    body: str        # may contain amounts, for the owner only
    share_text: str  # never contains amounts


def money(amount):
    return f"${amount:,.0f}"


def chosen_categories(stats):
    """Categories that say something about the person, largest first."""
    skip = FIXED | {"Uncategorised", "Health"}
    return [name for name, total in stats["by_category"].items() if name not in skip and total > 0]
```

`FIXED | {...}` joins two sets. Health is skipped because a card about medical spending could embarrass someone.

### Step 4.2: Write the first three cards

**Add to the bottom** of `app/cards.py`:

```python
def loyal_card(stats):
    if not stats["top_merchants"]:
        return None
    merchant, visits = stats["top_merchants"][0]
    if visits < 5:
        return None
    every = round(stats["days"] / visits)
    text = f"You went {visits} times. That's about once every {every} days."
    return Card("Your most loyal relationship", merchant, text, text)


def biggest_day_card(stats):
    if stats["biggest_day"] is None:
        return None
    day, amount = stats["biggest_day"]
    return Card(
        "Your wildest day",
        f"{day.day} {day:%B}",
        f"{money(amount)} gone in a single day.",
        "We don't talk about what happened that day.",
    )


def top_category_card(stats):
    names = chosen_categories(stats)
    if not names:
        return None
    name = names[0]
    return Card(
        "Your money's favourite place",
        name,
        f"You spent {money(stats['by_category'][name])} on {name.lower()}.",
        f"Your money keeps finding its way to {name.lower()}.",
    )
```

**What it means:**

- Every function starts by checking whether there's enough data. Five visits is the minimum for a "relationship".
- `stats["top_merchants"][0]` is the first pair, and Python unpacks it into `merchant, visits`.
- `{day:%B}` prints the month's full name.

### Step 4.3: Write four more

**Add to the bottom** of `app/cards.py`:

```python
def quiet_card(stats):
    days = stats["quiet_streak"]
    if days < 4:
        return None
    text = "No takeout, no shopping, nothing. Your wallet had a holiday."
    return Card("Your longest quiet streak", f"{days} days", text, text)


def subscription_card(stats):
    if not stats["recurring"]:
        return None
    merchant, amount, times = min(stats["recurring"], key=lambda item: item[1])
    return Card(
        "Remember this one?",
        merchant,
        f"{money(amount)} a time, {times} times. That's {money(amount * times)}.",
        f"It quietly came back {times} times.",
    )


def month_card(stats):
    months = stats["by_month"]
    if len(months) < 3:
        return None
    key = max(months, key=months.get)
    name = datetime.strptime(key, "%Y-%m").strftime("%B")
    return Card(
        "Your most expensive month",
        name,
        f"{money(months[key])} in one month.",
        f"{name} did not come to play.",
    )


PERSONALITIES = {
    "Fast food": "The Drive-Thru Regular",
    "Groceries": "The Home Chef",
    "Entertainment": "The Main Character",
    "Shopping": "The Treat-Yourself Expert",
    "Transport": "The Road Runner",
    "Travel": "The Frequent Flyer",
    "Subscriptions": "The Subscription Collector",
}


def personality_card(stats):
    for category in chosen_categories(stats):
        if category in PERSONALITIES:
            text = f"Your {category.lower()} spending gave you away."
            return Card("Your money personality", PERSONALITIES[category], text, text)
    return None
```

**What it means:**

- `min(..., key=lambda item: item[1])` picks the cheapest subscription, because small ones are the easiest to forget.
- `max(months, key=months.get)` returns the key with the largest value.

### Step 4.4: Put the story together

**Add to the bottom** of `app/cards.py`:

```python
BUILDERS = [
    loyal_card,
    top_category_card,
    quiet_card,
    subscription_card,
    month_card,
    biggest_day_card,
    personality_card,
]


def build_cards(stats):
    cards = [Card("Money Wrapped", "Your year in money", "Ready? No judgement.", "Ready? No judgement.")]
    for builder in BUILDERS:
        card = builder(stats)
        if card is not None:
            cards.append(card)
    cards.append(
        Card(
            "That's a wrap",
            "You made it",
            f"{money(stats['total_income'])} came in and {money(stats['total_spent'])} went out.",
            "Same time next year?",
        )
    )
    return cards
```

`BUILDERS` is a list of functions with no brackets after the names, so nothing runs yet. The loop calls them one by one. To add a card, write a function and add its name to this list.

### Step 4.5: Test the privacy rule

**Create** `tests/test_cards.py`:

```python
from app.cards import build_cards
from app.categories import categorise
from app.demo_data import generate_demo
from app.stats import compute_stats


def demo_cards():
    return build_cards(compute_stats([categorise(t) for t in generate_demo()]))


def test_demo_gets_every_card():
    assert len(demo_cards()) == 9


def test_shared_text_never_shows_amounts():
    for card in demo_cards():
        assert "$" not in card.title + card.headline + card.share_text


def test_empty_account_still_works():
    assert len(build_cards(compute_stats([]))) == 2
```

**Run** `python -m pytest`. **You should see** `17 passed`.

### Step 4.6: Read your Wrapped

**Create** `show_story.py`:

```python
from app.cards import build_cards
from app.categories import categorise
from app.demo_data import generate_demo
from app.stats import compute_stats

transactions = [categorise(t) for t in generate_demo()]
for card in build_cards(compute_stats(transactions)):
    print(card.title.upper())
    print("  ", card.headline)
    print("  ", card.body)
    print()
```

**Run** `python show_story.py`. **You should see:**

```
MONEY WRAPPED
   Your year in money
   Ready? No judgement.

YOUR MOST LOYAL RELATIONSHIP
   KFC
   You went 62 times. That's about once every 6 days.

YOUR MONEY'S FAVOURITE PLACE
   Groceries
   You spent $11,176 on groceries.

YOUR LONGEST QUIET STREAK
   15 days
   No takeout, no shopping, nothing. Your wallet had a holiday.

REMEMBER THIS ONE?
   Streamflix
   $65 a time, 12 times. That's $780.

YOUR MOST EXPENSIVE MONTH
   December
   $10,010 in one month.

YOUR WILDEST DAY
   3 August
   $3,850 gone in a single day.

YOUR MONEY PERSONALITY
   The Home Chef
   Your groceries spending gave you away.

THAT'S A WRAP
   You made it
   $114,000 came in and $71,293 went out.
```

Commit. The brain of the app is finished. Everything after this is about showing it to people.

### Your turn

Write `weekend_card`. You'll need a new stat first: the share of everyday purchases made on a Saturday or Sunday. Hint: `t.date.weekday()` gives 5 for Saturday and 6 for Sunday. Update the card count in your test when it's working.

### Exam questions

7. Why do card functions return `None` instead of raising an error when there isn't enough data?
8. Name one way a card could embarrass someone even with the amounts hidden.

---

# Section 5: The backend

**Goal:** let a browser ask your Python for a report.

A backend is a program that waits for requests and sends back answers. FastAPI handles the waiting and sending, and you write the answers.

### Step 5.1: Install the web packages

```
python -m pip install fastapi uvicorn python-multipart httpx2
```

- `fastapi` connects web addresses to your functions.
- `uvicorn` is the server that runs it.
- `python-multipart` reads uploaded files, for Section 8.
- `httpx2` lets your tests send pretend requests.

### Step 5.2: Build one complete report

The server sends everything in one go: cards, stats and transactions. Switching to Nerd Mode then needs no second request, and the server has nothing to remember.

**Create** `app/report.py`:

```python
from dataclasses import asdict

from app.cards import build_cards
from app.categories import CATEGORIES
from app.stats import compute_stats


def build_report(transactions, problems=()):
    """Everything the browser needs. Transactions must already be categorised."""
    stats = compute_stats(transactions)
    return {
        "cards": [asdict(card) for card in build_cards(stats)],
        "stats": stats,
        "transactions": [asdict(t) for t in transactions],
        "categories": CATEGORIES,
        "problems": list(problems),
    }
```

`asdict` turns a dataclass into a dictionary, which is easy to send as JSON. `problems` stays empty until Section 8.

### Step 5.3: Describe what goes over the web

Pydantic models are like dataclasses that also check the data. You use them at the edge of the app, where data arrives from outside.

**Create** `app/schemas.py`:

```python
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class CardData(BaseModel):
    title: str
    headline: str
    body: str
    share_text: str


class TransactionData(BaseModel):
    date: date
    description: str = Field(max_length=500)
    amount: Decimal
    merchant: str = Field(max_length=500)
    category: str = Field(max_length=50)


class StatsData(BaseModel):
    days: int
    total_income: Decimal
    total_spent: Decimal
    net: Decimal
    by_category: dict[str, Decimal]
    by_month: dict[str, Decimal]
    top_merchants: list[tuple[str, int]]
    biggest_day: tuple[date, Decimal] | None
    quiet_streak: int
    recurring: list[tuple[str, Decimal, int]]


class Report(BaseModel):
    cards: list[CardData]
    stats: StatsData
    transactions: list[TransactionData]
    categories: list[str]
    problems: list[str]
```

`tuple[date, Decimal] | None` means "a date and an amount, or nothing".

### Step 5.4: Create a placeholder page

**Create** `static/index.html`. You'll replace it in Section 6.

```html
<h1>Money Wrapped is running</h1>
```

### Step 5.5: Create the server

**Create** `app/main.py`:

```python
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.categories import categorise
from app.demo_data import generate_demo
from app.report import build_report
from app.schemas import Report

app = FastAPI(title="Money Wrapped")


@app.get("/api/demo", response_model=Report)
def demo():
    return build_report([categorise(t) for t in generate_demo()])


# Keep this line last. It answers every address that nothing above has claimed.
app.mount("/", StaticFiles(directory="static", html=True), name="static")
```

**What it means:**

- `@app.get("/api/demo")` means "when a browser asks for this address, run the function below".
- `response_model=Report` checks the answer against your description and turns it into JSON.
- `StaticFiles` serves your web page.

### Step 5.6: Run it

```
python -m uvicorn app.main:app --reload
```

`app.main:app` means "in `app/main.py`, use the variable called `app`". `--reload` restarts the server whenever you save a file. Press `Ctrl+C` to stop it.

Open these in your browser:

- `http://127.0.0.1:8000` shows your heading.
- `http://127.0.0.1:8000/api/demo` shows the whole report as JSON.
- `http://127.0.0.1:8000/docs` shows a test page FastAPI made for you. Open the route, then press **Try it out** and **Execute**.

In the JSON, amounts have quotes around them, like `"-3200.00"`. That's on purpose: text stays exact, while JavaScript would turn a number into a `float`.

### Step 5.7: Test it

**Create** `tests/test_api.py`:

```python
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_demo_returns_a_full_report():
    response = client.get("/api/demo")
    assert response.status_code == 200
    report = response.json()
    assert len(report["cards"]) == 9
    assert report["stats"]["top_merchants"][0][0] == "KFC"


def test_money_is_sent_as_text():
    report = client.get("/api/demo").json()
    assert isinstance(report["stats"]["total_spent"], str)
```

Status code `200` means "OK".

**Run** `python -m pytest`. **You should see** `19 passed`. Commit.

### Your turn

Add a route at `/api/health` that returns `{"status": "ok"}`, and write a test for it. Put it above the `app.mount` line, then move it below and see what breaks.

### Exam questions

9. What do you gain, and what do you lose, by storing nothing on the server?
10. Why must `app.mount("/")` come after the API routes?

---

# Section 6: The front end

**Goal:** the story in your browser. You'll use plain HTML (the structure), CSS (the look) and JavaScript (the behaviour).

### Step 6.1: Build the page

The page holds three screens, and only one is visible at a time.

**Replace everything** in `static/index.html` with:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Money Wrapped</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <p id="message" role="status"></p>

  <main id="landing" class="screen">
    <h1>Money Wrapped</h1>
    <p>Your year in money, told like a story.</p>
    <button id="demo-button">Try the demo</button>
    <p class="small">No account. Your statement is never stored.</p>
  </main>

  <main id="story" class="screen" hidden>
    <div id="progress"></div>
    <section id="card" aria-live="polite">
      <p id="card-title"></p>
      <h2 id="card-headline"></h2>
      <p id="card-body"></p>
    </section>
    <nav>
      <button id="back-button">Back</button>
      <button id="next-button">Next</button>
    </nav>
    <label class="small">
      <input type="checkbox" id="hide-amounts"> Hide amounts
    </label>
  </main>

  <main id="nerd" class="screen wide" hidden></main>

  <script src="app.js"></script>
</body>
</html>
```

**What it means:**

- `id` gives an element a name, so JavaScript can find it.
- `hidden` keeps a screen out of sight until you need it.
- The `viewport` line makes the page fit a phone.
- `role="status"` and `aria-live` make screen readers announce changes.
- The script is at the end, so the page exists before the code looks for it.

### Step 6.2: Style it

**Create** `static/style.css`:

```css
* { box-sizing: border-box; }
[hidden] { display: none !important; }

body {
  margin: 0;
  min-height: 100vh;
  font-family: system-ui, sans-serif;
  line-height: 1.5;
  color: #ffffff;
  background: #1b1033;
}

#message { margin: 0; text-align: center; }
#message:not(:empty) { padding: 12px; background: #4a2c8a; }

.screen { max-width: 440px; margin: 0 auto; padding: 24px; }
.small { font-size: 0.9rem; color: #cfc4ec; }

#landing { padding-top: 22vh; text-align: center; }
h1 { margin: 0; font-size: 2.8rem; line-height: 1.1; }

button, .button {
  display: inline-block;
  padding: 12px 24px;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-weight: 700;
  color: #1b1033;
  background: #ffd23f;
  cursor: pointer;
}
button:disabled { opacity: 0.4; cursor: default; }
:focus-visible { outline: 3px solid #ffffff; outline-offset: 3px; }

#progress { display: flex; gap: 4px; margin-bottom: 16px; }
#progress span { flex: 1; height: 4px; border-radius: 2px; background: #56458a; }
#progress span.done { background: #ffd23f; }

#card {
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 60vh;
  padding: 32px;
  border-radius: 24px;
  color: #1b1033;
}
#card h2 { margin: 8px 0; font-size: 2.6rem; line-height: 1.1; overflow-wrap: anywhere; }
#card p { margin: 0; font-size: 1.15rem; }
#card[data-colour="0"] { background: #ffd23f; }
#card[data-colour="1"] { background: #ff9ecb; }
#card[data-colour="2"] { background: #7ee8c7; }
#card[data-colour="3"] { background: #9fc5ff; }

nav { display: flex; justify-content: space-between; margin: 16px 0; }
```

**What it means:**

- `display: flex` lays items out in a row or a column. `justify-content` controls the spacing.
- `60vh` means 60% of the screen's height, so the card fills a phone nicely.
- `[data-colour="0"]` matches an attribute that your JavaScript will set.

### Step 6.3: Remember what's going on

Everything the page knows lives in one object called `state`. One function, `render`, draws the page from it. When something looks wrong, you only have two places to check.

**Create** `static/app.js`:

```javascript
const state = {
  report: null,
  screen: "landing",
  card: 0,
  hideAmounts: false,
};

function find(id) {
  return document.getElementById(id);
}

function showMessage(text) {
  find("message").textContent = text;
}

function render() {
  for (const name of ["landing", "story", "nerd"]) {
    find(name).hidden = state.screen !== name;
  }
  if (state.screen === "story") renderStory();
  if (state.screen === "nerd") renderNerd();
}
```

`renderStory` comes in Step 6.5 and `renderNerd` in Section 7. Nothing calls them before then.

### Step 6.4: Ask the server for a report

**Add to the bottom** of `static/app.js`:

```javascript
async function requestReport(url, options) {
  showMessage("Working on it...");
  try {
    const response = await fetch(url, options);
    const data = await response.json();
    if (!response.ok) {
      throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong.");
    }
    showMessage("");
    return data;
  } catch (error) {
    showMessage(error.message);
    return null;
  }
}

function openStory(report) {
  state.report = report;
  state.card = 0;
  state.screen = "story";
  render();
}

async function loadDemo() {
  const report = await requestReport("/api/demo");
  if (report) openStory(report);
}
```

**What it means:**

- `fetch` sends a request. `await` waits for the answer without freezing the page, and only works inside an `async` function.
- `response.ok` is true when the status code is a success.
- If anything fails, the `catch` part shows the message to the user.

### Step 6.5: Draw a card

**Add to the bottom** of `static/app.js`:

```javascript
function renderStory() {
  const cards = state.report.cards;
  const card = cards[state.card];

  find("card").dataset.colour = state.card % 4;
  find("card-title").textContent = card.title;
  find("card-headline").textContent = card.headline;
  find("card-body").textContent = state.hideAmounts ? card.share_text : card.body;

  find("back-button").disabled = state.card === 0;
  find("next-button").disabled = state.card === cards.length - 1;

  find("progress").replaceChildren(
    ...cards.map((_, index) => {
      const bar = document.createElement("span");
      if (index <= state.card) bar.className = "done";
      return bar;
    })
  );
}

function move(step) {
  const last = state.report.cards.length - 1;
  state.card = Math.min(last, Math.max(0, state.card + step));
  render();
}
```

**What it means:**

- `textContent` shows text exactly as it is. Never use `innerHTML` here. A bank description could contain HTML, and `innerHTML` would run it.
- `state.card % 4` is the remainder after dividing by 4, so the colours go 0, 1, 2, 3, 0, 1...
- `Math.min` and `Math.max` stop the card number from going past either end.
- `condition ? a : b` means "if the condition is true use a, otherwise b".

### Step 6.6: Connect the buttons

**Add to the bottom** of `static/app.js`:

```javascript
find("demo-button").addEventListener("click", loadDemo);
find("back-button").addEventListener("click", () => move(-1));
find("next-button").addEventListener("click", () => move(1));

find("hide-amounts").addEventListener("change", (event) => {
  state.hideAmounts = event.target.checked;
  render();
});

document.addEventListener("keydown", (event) => {
  if (state.screen !== "story") return;
  if (event.key === "ArrowRight") move(1);
  if (event.key === "ArrowLeft") move(-1);
});
```

`addEventListener` means "when this happens, run that".

### Step 6.7: Try it

Start the server again if it's stopped:

```
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000` and refresh. Then check that:

- **Try the demo** opens the story
- **Next**, **Back** and the arrow keys all work
- **Hide amounts** removes every dollar figure

To see it at phone size, press `F12` and click the phone and tablet icon.

If nothing happens when you click, press `F12` and open **Console**. A red message there usually names the file and line with the typo. Ignore one about `favicon.ico`, which is only a missing tab icon.

Commit. **This is the big milestone: you have something to show people.**

### Your turn

Add a "Start again" button that goes back to the landing screen. Hint: set `state.screen`, then call `render()`.

### Exam questions

11. What attack does `textContent` prevent, and how could a bank statement carry it?
12. Why is one `render()` function easier to debug than changing the page from many places?

---

# Section 7: Nerd Mode

**Goal:** charts, a searchable table, and a way to fix wrong categories.

### Step 7.1: Add a button to the story

In `static/index.html`, **replace** this line:

```html
      <button id="next-button">Next</button>
```

with these two:

```html
      <button id="nerd-button">Nerd Mode</button>
      <button id="next-button">Next</button>
```

### Step 7.2: Build the Nerd Mode screen

In `static/index.html`, **replace** this line:

```html
  <main id="nerd" class="screen wide" hidden></main>
```

with:

```html
  <main id="nerd" class="screen wide" hidden>
    <button id="story-button">Back to the story</button>
    <h2>Nerd Mode</h2>
    <p id="totals"></p>

    <h3>Spending by category</h3>
    <div id="category-bars"></div>

    <h3>Spending by month</h3>
    <div id="month-bars"></div>

    <h3>Transactions</h3>
    <div class="tools">
      <input id="search" type="search" placeholder="Search merchants" aria-label="Search merchants">
      <select id="sort" aria-label="Sort by">
        <option value="newest">Newest first</option>
        <option value="largest">Largest first</option>
      </select>
      <button id="export-button">Download CSV</button>
    </div>
    <div class="table-box">
      <table>
        <thead><tr><th>Date</th><th>Merchant</th><th>Category</th><th>Amount</th></tr></thead>
        <tbody id="rows"></tbody>
      </table>
    </div>

    <h3>How this was calculated</h3>
    <ul>
      <li>Transfers between your own accounts don't count as spending.</li>
      <li>Refunds reduce the category they came from.</li>
      <li>Story cards leave out rent and bills when they look at habits.</li>
      <li>Dates are the ones your bank printed, which can be later than the purchase.</li>
    </ul>
  </main>
```

### Step 7.3: Style it

**Add to the bottom** of `static/style.css`:

```css
.wide { max-width: 860px; }

.bar-row {
  display: grid;
  grid-template-columns: 110px 1fr 90px;
  gap: 8px;
  align-items: center;
  margin: 6px 0;
  font-size: 0.9rem;
}
.bar { height: 16px; border-radius: 4px; background: #7ee8c7; }
.number { text-align: right; font-variant-numeric: tabular-nums; }

.tools { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
input[type="search"], select {
  padding: 8px;
  border: 1px solid #8d7bc4;
  border-radius: 8px;
  font: inherit;
  color: #ffffff;
  background: #2a1b4d;
}

.table-box { max-height: 480px; overflow: auto; }
table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
th, td { padding: 8px; border-bottom: 1px solid #3d2c6b; text-align: left; }
th { position: sticky; top: 0; background: #1b1033; }
td:last-child, th:last-child { text-align: right; white-space: nowrap; }
```

`position: sticky` keeps the headings in view while the rows scroll.

### Step 7.4: Draw the bars

**Add to the bottom** of `static/app.js`:

```javascript
function formatMoney(amount) {
  return Number(amount).toLocaleString("en-US", { style: "currency", currency: "USD" });
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function renderBars(id, totals) {
  const entries = Object.entries(totals);
  const largest = Math.max(1, ...entries.map(([, amount]) => Number(amount)));

  find(id).replaceChildren(
    ...entries.map(([label, amount]) => {
      const row = element("div", "", "bar-row");
      const track = element("div", "");
      const bar = element("div", "", "bar");
      bar.style.width = `${Math.max(0, (Number(amount) / largest) * 100)}%`;
      track.append(bar);
      row.append(element("span", label), track, element("span", formatMoney(amount), "number"));
      return row;
    })
  );
}
```

**What it means:**

- `formatMoney` is the only place an amount becomes a JavaScript number, and it's only for display. The "USD" setting is there to get a plain `$` sign. Nothing is converted.
- `element` is a small helper, so you don't repeat three lines for every item you create.
- The largest bar is 100% wide and the rest are measured against it.

### Step 7.5: Draw the table

**Add to the bottom** of `static/app.js`:

```javascript
function visibleTransactions() {
  const search = find("search").value.toLowerCase();
  const found = state.report.transactions.filter((t) => t.merchant.toLowerCase().includes(search));
  if (find("sort").value === "largest") {
    return found.sort((a, b) => Number(a.amount) - Number(b.amount));
  }
  return found.sort((a, b) => b.date.localeCompare(a.date));
}

function categoryPicker(transaction) {
  const picker = document.createElement("select");
  picker.setAttribute("aria-label", `Category for ${transaction.merchant}`);
  for (const name of state.report.categories) {
    picker.append(new Option(name, name, false, name === transaction.category));
  }
  picker.addEventListener("change", () => fixCategory(transaction.merchant, picker.value));
  return picker;
}

function renderRows() {
  find("rows").replaceChildren(
    ...visibleTransactions().map((t) => {
      const row = document.createElement("tr");
      const categoryCell = document.createElement("td");
      categoryCell.append(categoryPicker(t));
      row.append(
        element("td", t.date),
        element("td", t.merchant),
        categoryCell,
        element("td", formatMoney(t.amount))
      );
      return row;
    })
  );
}

function renderNerd() {
  const stats = state.report.stats;
  find("totals").textContent =
    `${formatMoney(stats.total_income)} in, ${formatMoney(stats.total_spent)} out, ` +
    `over ${stats.days} days.`;
  renderBars("category-bars", stats.by_category);
  renderBars("month-bars", stats.by_month);
  renderRows();
}
```

**What it means:**

- `filter` keeps the items that pass a test and gives you a new list, so sorting it doesn't disturb the original.
- The sort turns amounts into numbers first. As text, `"9.00"` would come after `"100.00"`.
- "Largest first" sorts from the most negative amount, because spending is negative.

### Step 7.6: Let the server redo the maths

When someone fixes a category, every total changes. The maths stays in Python, so there's only one version of it.

**Add to the bottom** of `app/schemas.py`:

```python
class CategoryFix(BaseModel):
    transactions: list[TransactionData] = Field(max_length=20000)
    merchant: str
    category: str
```

In `app/main.py`, **replace** this line:

```python
from fastapi import FastAPI
```

with:

```python
from fastapi import FastAPI, HTTPException
```

**Replace** this line:

```python
from app.categories import categorise
```

with:

```python
from app.categories import CATEGORIES, categorise
```

**Replace** these two lines:

```python
from app.report import build_report
from app.schemas import Report
```

with:

```python
from app.models import Transaction
from app.report import build_report
from app.schemas import CategoryFix, Report
```

Then **replace** this line:

```python
# Keep this line last. It answers every address that nothing above has claimed.
```

with the new route and the same comment under it:

```python
@app.post("/api/recalculate", response_model=Report)
def recalculate(fix: CategoryFix):
    if fix.category not in CATEGORIES:
        raise HTTPException(400, "That category doesn't exist.")
    transactions = []
    for item in fix.transactions:
        values = item.model_dump()
        if item.merchant == fix.merchant:
            values["category"] = fix.category
        transactions.append(Transaction(**values))
    return build_report(transactions)


# Keep this line last. It answers every address that nothing above has claimed.
```

**What it means:**

- `post` is for requests that send data. `get` is for requests that only ask for something.
- FastAPI checks the incoming data against `CategoryFix` before your function runs, and rejects anything that doesn't fit.
- `HTTPException(400, ...)` sends an error. `400` means "there's a problem with your request".
- `Transaction(**values)` unpacks a dictionary into named arguments.

### Step 7.7: Call it from the browser and add the download

**Add to the bottom** of `static/app.js`:

```javascript
async function fixCategory(merchant, category) {
  const report = await requestReport("/api/recalculate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ transactions: state.report.transactions, merchant, category }),
  });
  if (report) {
    report.problems = state.report.problems;
    state.report = report;
    state.card = 0;
  }
  render();
}

function csvText(value) {
  const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
  return `"${safe.replaceAll('"', '""')}"`;
}

function downloadCsv() {
  const lines = state.report.transactions.map((t) =>
    [t.date, csvText(t.merchant), csvText(t.category), t.amount].join(",")
  );
  const text = ["Date,Merchant,Category,Amount", ...lines].join("\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  link.download = "money-wrapped.csv";
  link.click();
  URL.revokeObjectURL(link.href);
}

function openScreen(name) {
  state.screen = name;
  render();
}

find("nerd-button").addEventListener("click", () => openScreen("nerd"));
find("story-button").addEventListener("click", () => openScreen("story"));
find("search").addEventListener("input", renderRows);
find("sort").addEventListener("change", renderRows);
find("export-button").addEventListener("click", downloadCsv);
```

**What it means:**

- `JSON.stringify` turns your data into text so it can be sent.
- Excel can run a cell that starts with `=`, `+`, `-` or `@` as a formula. `csvText` puts an apostrophe in front so it stays plain text. This attack is called **CSV injection**.
- The download is made in the browser, so the server isn't involved.

### Step 7.8: Test and try it

**Add to the bottom** of `tests/test_api.py`:

```python
def test_fixing_a_category_changes_the_totals():
    before = client.get("/api/demo").json()
    fix = {"transactions": before["transactions"], "merchant": "KFC", "category": "Groceries"}
    after = client.post("/api/recalculate", json=fix).json()
    assert "Fast food" in before["stats"]["by_category"]
    assert "Fast food" not in after["stats"]["by_category"]
    assert before["stats"]["total_spent"] == after["stats"]["total_spent"]


def test_unknown_category_is_rejected():
    fix = {"transactions": [], "merchant": "KFC", "category": "Nonsense"}
    assert client.post("/api/recalculate", json=fix).status_code == 400
```

**Run** `python -m pytest`. **You should see** `21 passed`.

In the browser, refresh, open the demo and click **Nerd Mode**. Search for `kfc`, then change its category. The bars should move. Commit.

### Your turn

Add a "Smallest first" option to the sort menu. You'll need one new line in the HTML and one new `if` in `visibleTransactions`.

### Exam questions

13. Why recalculate on the server instead of writing the maths again in JavaScript?
14. Changing KFC's category didn't change total spending. Which category *would* have changed it, and why?

---

# Section 8: Real statements

**Goal:** read a CSV downloaded from a bank.

**Ground rules first:**

- Use only your own statement, downloaded the way any customer would.
- Keep it in a folder called `private`, which Git ignores.
- If you work at a bank, keep this project away from work systems, work data and work equipment. Check your employer's policy on outside projects before you launch.

### Step 8.1: Look at your file

Download a CSV from online banking, save it in `private/`, and open it in VS Code rather than Excel, because Excel can change the dates. Write down:

1. The exact names of the columns
2. The date format, such as `25/01/2026`
3. Whether there are separate debit and credit columns, or one amount column

If your bank only offers PDFs, build this section with the made-up file in Step 8.5. PDFs have no real columns, so reading them is a separate project.

### Step 8.2: Read amounts and dates

**Create** `app/parser.py`. Change the settings at the top to match your file:

```python
import csv
import io
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation

from app.models import Transaction

# Change these to match your bank's file. Use None for a column it doesn't have.
COLUMNS = {
    "date": "Date",
    "description": "Description",
    "debit": "Debit",
    "credit": "Credit",
    "amount": None,
    "balance": "Balance",
}
DATE_FORMAT = "%d/%m/%Y"


def parse_amount(text):
    """'1,234.50' becomes 1234.50 and '(45.00)' becomes -45.00. Blank becomes 0."""
    cleaned = text.strip().replace(",", "").replace("$", "")
    if cleaned == "":
        return Decimal("0")
    negative = cleaned.startswith("(") and cleaned.endswith(")")
    try:
        value = Decimal(cleaned.strip("()"))
    except InvalidOperation:
        raise ValueError("the amount isn't a number") from None
    if not value.is_finite():
        raise ValueError("the amount isn't a number")
    return -value if negative else value


def parse_date(text):
    try:
        return datetime.strptime(text.strip(), DATE_FORMAT).date()
    except ValueError:
        raise ValueError("the date isn't in the expected format") from None
```

**What it means:**

- Brackets around a number are an accounting way of writing a negative.
- `strptime` reads a date using the format you give it. `%d/%m/%Y` is day, month, year. Never let the computer guess: `03/04/2026` is 3 April here and 4 March in the US.
- The error messages don't repeat the value, so private data can't leak into them.
- `is_finite` rejects odd values like `NaN`, which `Decimal` would accept.

### Step 8.3: Read one row

**Add to the bottom** of `app/parser.py`:

```python
def cell(row, name):
    """Get a value by our own column name. Missing columns count as blank."""
    return (row.get(COLUMNS[name]) or "").strip()


def row_amount(row):
    if COLUMNS["amount"]:
        text = cell(row, "amount")
    else:
        text = cell(row, "debit") + cell(row, "credit")
    if text == "":
        raise ValueError("there is no amount")

    if COLUMNS["amount"]:
        return parse_amount(text)
    return abs(parse_amount(cell(row, "credit"))) - abs(parse_amount(cell(row, "debit")))


def read_row(row):
    return Transaction(
        date=parse_date(cell(row, "date")),
        description=cell(row, "description")[:500],
        amount=row_amount(row),
    )
```

`abs` removes any minus sign. Some banks write debits as `45.00` and others as `-45.00`, and this handles both.

### Step 8.4: Read the whole file

Banks often put lines like "Account summary" above the real table, so you search for the row that holds the column names.

**Add to the bottom** of `app/parser.py`:

```python
@dataclass
class ParseResult:
    transactions: list
    problems: list


def find_header(rows):
    for index, row in enumerate(rows):
        names = [name.strip() for name in row]
        if COLUMNS["date"] in names and COLUMNS["description"] in names:
            return index, names
    raise ValueError("We couldn't find the column names in this file.")


def parse_statement(text):
    rows = list(csv.reader(io.StringIO(text)))
    header_index, names = find_header(rows)

    transactions, balances, problems = [], [], []
    for number, values in enumerate(rows[header_index + 1:], start=header_index + 2):
        if not any(value.strip() for value in values):
            continue
        row = dict(zip(names, values))
        try:
            transaction = read_row(row)
            balance = parse_amount(cell(row, "balance")) if cell(row, "balance") else None
        except ValueError as error:
            problems.append(f"Row {number} was skipped: {error}.")
            continue
        transactions.append(transaction)
        balances.append(balance)

    problems += check_balances(transactions, balances)
    return ParseResult(sorted(transactions, key=lambda t: t.date), problems)


def check_balances(transactions, balances):
    """Each balance should equal the one before it plus the transaction."""
    if len(transactions) < 2 or None in balances:
        return []
    if transactions[0].date > transactions[-1].date:  # newest first, so flip it
        transactions, balances = transactions[::-1], balances[::-1]
    wrong = sum(
        before + transaction.amount != after
        for before, transaction, after in zip(balances, transactions[1:], balances[1:])
    )
    return [f"{wrong} balances don't add up, so some amounts may be wrong."] if wrong else []
```

**What it means:**

- `csv.reader` understands quotes. Splitting on commas yourself would break `"1,234.50"` into two values.
- `enumerate` gives you each row with its number, so a problem message can say which row to look at.
- A bad row is **reported**, never skipped in silence. A total that's quietly wrong is the worst bug this app could have.
- `check_balances` uses the bank's own running balance to prove you read the amounts correctly.
- `[::-1]` reverses a list.

### Step 8.5: Test with a made-up statement

**Create** `tests/test_parser.py`. Never use a real statement in a test.

```python
from datetime import date
from decimal import Decimal

import pytest

from app.parser import parse_amount, parse_statement

GOOD = """My Bank
Account summary

Date,Description,Debit,Credit,Balance
01/02/2026,SALARY ACME LTD,,"9,500.00","10,000.00"
03/02/2026,KFC #0423 POS,45.50,,"9,954.50"
"""


@pytest.mark.parametrize(
    "text, expected",
    [
        ("45.50", "45.50"),
        ("-45.50", "-45.50"),
        ("1,234.50", "1234.50"),
        ("(45.00)", "-45.00"),
        ("$1,234.50", "1234.50"),
        ("", "0"),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == Decimal(expected)


def test_reads_a_good_statement():
    result = parse_statement(GOOD)
    assert result.problems == []
    assert [t.amount for t in result.transactions] == [Decimal("9500"), Decimal("-45.50")]
    assert result.transactions[1].date == date(2026, 2, 3)


def test_bad_row_is_reported():
    result = parse_statement(GOOD + "not a date,KFC,10.00,,1.00\n")
    assert len(result.transactions) == 2
    assert result.problems == ["Row 7 was skipped: the date isn't in the expected format."]


def test_wrong_balance_is_reported():
    result = parse_statement(GOOD.replace("9,954.50", "9,000.00"))
    assert "don't add up" in result.problems[0]


def test_wrong_kind_of_file():
    with pytest.raises(ValueError):
        parse_statement("hello,there\n1,2\n")
```

**What it means:**

- `parametrize` runs the same test once for each pair of values.
- `pytest.raises` passes only if the code inside raises that error.
- If you changed `COLUMNS` or `DATE_FORMAT`, change the made-up statement to match.

**Run** `python -m pytest`. **You should see** `31 passed`.

### Step 8.6: Add the upload route

In `app/main.py`, **replace** this line:

```python
from fastapi import FastAPI, HTTPException
```

with:

```python
import csv

from fastapi import FastAPI, HTTPException, UploadFile
```

**Replace** this line:

```python
from app.report import build_report
```

with:

```python
from app.parser import parse_statement
from app.report import build_report
```

**Replace** this line:

```python
app = FastAPI(title="Money Wrapped")
```

with:

```python
MAX_BYTES = 1_000_000

app = FastAPI(title="Money Wrapped")
```

Then **replace** the comment near the end:

```python
# Keep this line last. It answers every address that nothing above has claimed.
```

with:

```python
@app.post("/api/analyze", response_model=Report)
def analyze(file: UploadFile):
    raw = file.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "That file is too big. The limit is 1 MB.")
    try:
        result = parse_statement(raw.decode("utf-8-sig"))
    except (ValueError, csv.Error):
        raise HTTPException(400, "We couldn't read that file. Is it a CSV from your bank?") from None
    if not result.transactions:
        raise HTTPException(400, "We couldn't find any transactions in that file.")
    return build_report([categorise(t) for t in result.transactions], result.problems)


# Keep this line last. It answers every address that nothing above has claimed.
```

**What it means:**

- Reading one byte more than the limit tells you the file is too big without loading all of it.
- `utf-8-sig` removes an invisible marker that Excel sometimes adds at the start of a file.
- If someone renames a photo to `.csv`, decoding fails with a kind of `ValueError`, and they get a friendly message.
- `raw` disappears when the function ends. Nothing is saved.

### Step 8.7: Add the upload button

In `static/index.html`, **replace** this line:

```html
    <p class="small">No account. Your statement is never stored.</p>
```

with:

```html
    <p>or <label for="file">upload a bank statement (CSV)</label></p>
    <input type="file" id="file" accept=".csv">
    <p class="small">No account. Your statement is never stored.</p>
```

In the same file, **replace** this line:

```html
    <p id="totals"></p>
```

with:

```html
    <p id="totals"></p>
    <ul id="problems"></ul>
```

**Add to the bottom** of `static/app.js`:

```javascript
async function uploadFile(event) {
  const file = event.target.files[0];
  if (!file) return;
  const body = new FormData();
  body.append("file", file);
  const report = await requestReport("/api/analyze", { method: "POST", body });
  event.target.value = "";
  if (!report) return;

  find("problems").replaceChildren(...report.problems.map((text) => element("li", text)));
  openStory(report);
  if (report.problems.length > 0) {
    showMessage("Some rows need checking. See Nerd Mode for details.");
  }
}

find("file").addEventListener("change", uploadFile);
```

**What it means:**

- `FormData` packages a file for sending. Don't set the `Content-Type` yourself, because the browser has to add its own details.
- Clearing `event.target.value` lets someone choose the same file twice.

The demo should clear old problems. In `static/app.js`, **replace** this line:

```javascript
  const report = await requestReport("/api/demo");
```

with:

```javascript
  find("problems").replaceChildren();
  const report = await requestReport("/api/demo");
```

### Step 8.8: Test the route and try your statement

**Add to the bottom** of `tests/test_api.py`:

```python
STATEMENT = b"""Date,Description,Debit,Credit,Balance
01/02/2026,SALARY ACME LTD,,9500.00,10000.00
03/02/2026,KFC #0423 POS,45.50,,9954.50
"""


def upload(content):
    return client.post("/api/analyze", files={"file": ("statement.csv", content)})


def test_upload_works():
    response = upload(STATEMENT)
    assert response.status_code == 200
    assert response.json()["stats"]["total_spent"] == "45.50"


def test_bad_uploads_get_friendly_errors():
    assert upload(b"").status_code == 400
    assert upload(b"\x89PNG\xff\xfe").status_code == 400
    assert upload(b"x" * 1_000_001).status_code == 413
```

**Run** `python -m pytest`. **You should see** `33 passed`.

Now upload your own statement in the browser. If it says it couldn't read the file, compare your column names with `COLUMNS`, including capital letters.

Expect plenty of "Uncategorised" the first time. Add rules for your own merchants until the story looks right. Your rules go into a public repo, so leave out anything you'd rather keep private.

Before you commit, run `git status` and make sure your statement isn't listed.

### Your turn

Change `COLUMNS` to use one `Amount` column, and write a second made-up statement to test it. Then change it back.

### Exam questions

15. Why is quietly skipping a bad row worse than crashing?
16. One balance is out by exactly twice a transaction's amount. What probably happened?
17. You commit a real statement, then delete it in the next commit. Is it gone?

---

# Section 9: Privacy and launch

**Goal:** make "never stored" true, then put it online.

### Step 9.1: Add security headers

Headers are instructions the server sends to the browser along with each answer.

In `app/main.py`, **replace** this line:

```python
app = FastAPI(title="Money Wrapped")
```

with:

```python
app = FastAPI(title="Money Wrapped")


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if request.url.path != "/docs":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
    return response
```

**What it means:**

- **Middleware** runs on every request, so you write this once.
- `no-store` tells the browser not to keep a copy of the report.
- `Content-Security-Policy` only allows files from your own site. If someone did sneak a script into the page, the browser would refuse to load it.
- `/docs` is left out because FastAPI's test page loads files from another site.

### Step 9.2: Limit how often people can upload

**Create** `app/limits.py`:

```python
import time
from collections import deque


class RateLimiter:
    """Allow a number of requests per minute, across everyone."""

    def __init__(self, per_minute):
        self.per_minute = per_minute
        self.times = deque()

    def allow(self):
        now = time.monotonic()
        while self.times and now - self.times[0] > 60:
            self.times.popleft()
        if len(self.times) >= self.per_minute:
            return False
        self.times.append(now)
        return True
```

This remembers only the times of recent uploads, and no details about who sent them. Anything older than a minute is thrown away.

In `app/main.py`, **replace** this line:

```python
from app.models import Transaction
```

with:

```python
from app.limits import RateLimiter
from app.models import Transaction
```

**Replace** this line:

```python
MAX_BYTES = 1_000_000
```

with:

```python
MAX_BYTES = 1_000_000
uploads = RateLimiter(per_minute=30)
```

**Replace** this line:

```python
    raw = file.file.read(MAX_BYTES + 1)
```

with:

```python
    if not uploads.allow():
        raise HTTPException(429, "It's busy right now. Please try again in a minute.")
    raw = file.file.read(MAX_BYTES + 1)
```

### Step 9.3: Test both

**Create** `tests/test_privacy.py`:

```python
from fastapi.testclient import TestClient

from app.limits import RateLimiter
from app.main import app

client = TestClient(app)


def test_reports_are_never_cached():
    assert client.get("/api/demo").headers["cache-control"] == "no-store"


def test_page_only_allows_our_own_files():
    assert "default-src 'self'" in client.get("/").headers["content-security-policy"]


def test_limiter_stops_after_the_limit():
    limiter = RateLimiter(per_minute=2)
    assert [limiter.allow() for _ in range(3)] == [True, True, False]
```

**Run** `python -m pytest`. **You should see** `36 passed`.

Open the app and click through everything once more, because a security policy can block something by mistake. Check the `F12` **Console** for red messages.

### Step 9.4: Check that "never stored" is true

- [ ] Search `app/` for `print(`. There should be none.
- [ ] Search `app/` for `open(`. There should be none, because you never write files.
- [ ] Upload a statement and read the terminal. You should see addresses like `/api/analyze`, and no descriptions or amounts.

**A detail to know:** FastAPI may put an upload over about 1 MB in a temporary file while it's arriving, before your size check runs. It deletes the file afterwards. Uploads within your limit stay in memory. If your host lets you set a maximum request size, set it there too.

Your host will normally log visitors' IP addresses. That isn't their statement, but mention it on the page.

### Step 9.5: List what the server needs

**Create** `requirements.txt`:

```
fastapi==0.168.1
python-multipart==0.0.36
uvicorn==0.58.0
```

These are the versions this guide was tested with. `pytest` and `httpx2` aren't listed because the live site doesn't need them.

Commit and push:

```
git add .
git commit -m "Add security headers, rate limit and requirements"
git push
```

### Step 9.6: Put it online

Your finished Money Wrapped project is already set up for Render, so this uses the same host. The wording on their site may change a little.

1. Sign in at render.com and create a new **Web Service**.
2. Connect your `python-applications` repo.
3. Fill in these settings:

| Setting | Value |
|---|---|
| Root directory | `# practice applications/money-wrapped-from-scratch` |
| Build command | `pip install -r requirements.txt` |
| Start command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |

4. Choose a plan after checking its current price and limits, then deploy.
5. Open the address it gives you on your phone.

`0.0.0.0` means "accept visitors from outside". On your own computer you used `127.0.0.1`, which only accepts you.

### Step 9.7: Final checks

- [ ] The demo works on your phone using mobile data
- [ ] The address starts with `https://`
- [ ] A photo renamed to `.csv` gives a friendly message
- [ ] Your repo on GitHub has no real statement in it

Then write a `README.md` with a screenshot, the link, and three decisions you made and why. That's the part employers read.

### Your turn

Explain the "no database" decision out loud in two sentences, as if an interviewer had asked.

### Exam questions

18. Your code saves nothing. Name two other places where data could still be kept.
19. What does the Content Security Policy add if you already use `textContent`?

---

# If something goes wrong

| What you see | What to do |
|---|---|
| `No module named 'app'` | Run the command from the `money-wrapped-from-scratch` folder |
| `No module named 'fastapi'` | Turn on `.venv`, then install again |
| `IndentationError` | Check your spaces. Python uses 4 for each level |
| `Address already in use` | Another server is running. Stop it with `Ctrl+C` |
| A button does nothing | Press `F12`, open **Console** and read the red message |
| Your change doesn't appear | Save the file, then press `Ctrl+Shift+R` |

When you're stuck, read the **last** line of the error first. It usually says what went wrong, and the lines above it say where.

---

# Answers

**1.** `0.1` is already slightly wrong before `Decimal` sees it, so you get `0.1000000000000000055...`. The text `"0.1"` is read exactly.

**2.** The data would change on every run. A test could pass once and fail the next time with no change to your code.

**3.** `MASSY` matches first, so groceries become Shopping. Put `MASSY STORES` above `MASSY`.

**4.** You still have the money. It only moved. Counting it would make your spending look much higher than it was.

**5.** $100, because you divide by all 7 days. Dividing by the 5 spending days gives $140, which is too high.

**6.** Months have 28 to 31 days, and weekends or holidays can move a payment.

**7.** Having too little data is normal, not a fault. With `None`, the other cards still appear.

**8.** The merchant's name can be sensitive, such as a clinic, a bar or a betting shop.

**9.** You gain privacy, simpler code and far less to protect. You lose history and saved corrections, and refreshing the page loses the report.

**10.** It answers every address, so it would catch `/api/...` requests before your routes could.

**11.** Cross-site scripting (XSS). A description could contain HTML with a script, for example in a transfer note that someone else typed.

**12.** The page always matches `state`. If it looks wrong, check `state` first and `render()` second.

**13.** There's only one version of the rules. Two versions drift apart and end up showing different totals.

**14.** `Income` or `Transfers`, because those don't count as spending.

**15.** A crash tells you something is wrong. A silent skip gives you a believable wrong total.

**16.** A money-out amount was read as money in, or the other way round.

**17.** No. It's still in the Git history. You'd have to rewrite the history, and since the repo is public, assume someone has seen it.

**18.** Any two of: the host's logs, browser caches, temporary files, error tracking tools, backups.

**19.** A second layer. If you use `innerHTML` by mistake one day, the browser still blocks scripts from other sites and scripts written into the page.
