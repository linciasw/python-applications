# Money Wrapped: What to Learn to Run This Codebase

This guide covers everything you need to understand, change and maintain Money Wrapped. It's in the order you should learn it, and each topic points to the exact files where it's used.

**Size of the project:** about 3,100 lines. Roughly 2,000 are Python, 700 are JavaScript and CSS, and 400 are tests. That's small enough to read all of it in a few weeks.

---

## Contents

1. [The big picture](#1-the-big-picture)
2. [Your learning path at a glance](#2-your-learning-path-at-a-glance)
3. [Python language features used](#3-python-language-features-used)
4. [Python libraries, one by one](#4-python-libraries-one-by-one)
5. [Front-end skills (HTML, CSS, JavaScript)](#5-front-end-skills-html-css-javascript)
6. [Tooling: environments, packaging, Git, CI, deployment](#6-tooling)
7. [Guided tour of the code, file by file](#7-guided-tour-of-the-code)
8. [How the clever bits work](#8-how-the-clever-bits-work)
9. [How to make common changes](#9-how-to-make-common-changes)
10. [Running, testing and debugging](#10-running-testing-and-debugging)
11. [A week-by-week study plan](#11-a-week-by-week-study-plan)
12. [Self-check questions](#12-self-check-questions)

---

## 1. The big picture

Money Wrapped has two halves that talk over HTTP.

```
BROWSER  (src/money_wrapped/static/)
  index.html   the page structure
  styles.css   how it looks
  app.js       uploads the file, draws the results
      |
      |  POST /api/analyze  (the CSV file)
      v
SERVER  (Python)
  api.py             FastAPI: receives the request
    pipeline.py      runs every step below in order
      1. parsers/        CSV text   -> Transactions
      2. merchants.py    messy text -> shop name
      3. categorize.py   shop       -> category
      4. insights.py     numbers    -> Insights
      5. slides.py, captions.py, personality.py,
         roast.py, share_card.py, charts.py
      |
      |  JSON: insights + slides + charts + transactions
      v
BROWSER shows the story, Nerd Mode and Roast
```

**Three design rules run through everything:**

1. **The server is stateless.** It forgets everything after each request. When the browser needs a roast or a share card, it sends the insights back to the server.
2. **Python does the thinking, JavaScript only draws.** All logic, wording and decisions live in Python, where they're tested. `app.js` just puts what it receives on screen.
3. **Real data never touches the repo.** Your statements go in `data/private/`, which is git-ignored. Tests use fake data from `sample_data.py`.

---

## 2. Your learning path at a glance

| Order | Topic | Why you need it | Where it's used | Effort |
| --- | --- | --- | --- | --- |
| 1 | Python features you may not know yet | They appear in every file | Everywhere | 1 week |
| 2 | **pydantic** | Every piece of data is a pydantic model | `models.py`, `insights.py`, `slides.py`, `api.py` | 2–3 days |
| 3 | **pandas** | All the analysis | `insights.py`, `charts.py` | 2 weeks |
| 4 | **regex** + **PyYAML** | Cleaning shop names, rule files | `merchants.py`, `categorize.py`, `rules/` | 3–4 days |
| 5 | **pytest** | Knowing you didn't break anything | `tests/` | 3–4 days |
| 6 | **FastAPI** + uvicorn | The web server | `api.py` | 1 week |
| 7 | **Plotly** | Nerd Mode charts | `charts.py`, `app.js` | 3–4 days |
| 8 | **Pillow** | Share card image | `share_card.py` | 2 days |
| 9 | HTML, CSS, JavaScript | The website | `static/` | 2–3 weeks |
| 10 | Anthropic SDK + python-dotenv | Optional AI features | `ai.py` | 2 days |
| 11 | Git, GitHub Actions, Render | Shipping it | `.github/workflows/money-wrapped-tests.yml`, `render.yaml` | 2–3 days |

You already know some of this from your Python course, SQL and data analytics background, so parts will go faster.

---

## 3. Python language features used

These go beyond beginner Python. Learn them first, because they're in almost every file.

### 3.1 Type hints

```python
def money(value: float, currency: str = "TT$") -> str: ...
def parse_date(raw: str, day_first: bool = True) -> date: ...
balance: Decimal | None = None          # "Decimal or nothing"
dict[str, list[str]]                    # a dict of string → list of strings
```

Type hints don't change how code runs. They document what goes in and out, and pydantic and FastAPI *do* use them to validate data.

**Learn:** basic hints, `X | None`, `list[...]`, `dict[...]`, `tuple[...]`.

### 3.2 `from __future__ import annotations`

This is the first line of most files. It lets type hints refer to classes defined later in the file. You can treat it as boilerplate.

### 3.3 Enums (`models.py`)

```python
class Category(str, Enum):
    GROCERIES = "Groceries"
    EATING_OUT = "Eating Out"
```

An enum is a fixed list of allowed values. Because it also inherits from `str`, `Category.GROCERIES == "Groceries"` is true, which makes JSON easy. `Category("Groceries")` looks one up by its value.

### 3.4 Dataclasses (`pipeline.py`, `personality.py`)

```python
@dataclass(frozen=True)
class Rule:
    key: str
    name: str
    threshold: float
```

A dataclass is a lightweight class that just holds data, with `__init__` written for you. `frozen=True` means it can't be changed after creation. The project uses pydantic models for data that crosses boundaries (validated, turned into JSON) and dataclasses for simple internal containers.

### 3.5 `Decimal` for money (`models.py`, `parsers/base.py`)

```python
from decimal import Decimal
0.1 + 0.2                          # 0.30000000000000004  (float: wrong)
Decimal("0.1") + Decimal("0.2")    # Decimal('0.3')       (exact)
```

Parsed amounts are `Decimal`, so totals reconcile exactly with the bank. They're converted to `float` only inside `insights.to_dataframe()`, because pandas works in floats and small rounding doesn't matter for statistics.

### 3.6 `datetime` and `strptime` (`parsers/base.py`)

```python
datetime.strptime("03/12/2026", "%d/%m/%Y").date()   # 3 December 2026
```

Learn the format codes `%d %m %Y %y %b`. The parser tries a list of formats in order.

### 3.7 Protocols (`parsers/base.py`)

```python
class StatementParser(Protocol):
    bank_name: str
    def can_parse(self, text: str) -> bool: ...
    def parse(self, text: str) -> ParseResult: ...
```

A Protocol describes the *shape* a class must have, without inheritance. Any class with these methods counts as a `StatementParser`. This is called "duck typing with type hints".

### 3.8 `functools.lru_cache` (`merchants.py`, `categorize.py`, `captions.py`)

```python
@lru_cache(maxsize=1)
def load_rules(): ...
```

The function runs once, and later calls return the saved result. It's used so the YAML rule files are read once, not on every transaction.

### 3.9 `importlib.resources` (`merchants.py` and others)

```python
resources.files("money_wrapped").joinpath("rules/merchants.yaml").read_text("utf-8")
```

This reads a file that ships *inside the package*. It works whether the code runs from your folder or is installed on a server, which is more reliable than building paths by hand.

### 3.10 Comprehensions and generator expressions

```python
[t for t in transactions if t.direction == Direction.CREDIT]
{m: (Category.SHOPPING, 0.9) for m in merchants}
any(contains_term(text, k) for k in keywords)
sum(s.yearly_cost for s in ins.subscriptions)
```

These are everywhere. Get very comfortable with `any()`, `all()`, `sum()` and `next(..., default)`.

### 3.11 Callables as arguments (`categorize.py`)

```python
AIClassifier = Callable[[list[str]], dict[str, tuple[Category, float]]]
def categorize(transactions, ai_classifier: AIClassifier | None = None): ...
```

The AI function is *passed in* rather than imported directly. That's why tests can pass a fake AI function (`fake_ai`) without calling the internet. This pattern is called **dependency injection**.

### 3.12 Other standard library modules used

| Module | Used for | File |
| --- | --- | --- |
| `csv`, `io.StringIO` | Reading CSV text and writing sample CSVs | `parsers/generic_csv.py`, `sample_data.py` |
| `re` | Regular expressions | `merchants.py` |
| `random.Random(seed)` | Repeatable "random" sample data and captions | `sample_data.py`, `captions.py`, `roast.py` |
| `json` | AI replies, cache file | `ai.py`, `api.py` |
| `pathlib.Path` | File paths | `scripts/`, `api.py`, `share_card.py` |
| `os.environ` | Reading the API key | `ai.py` |
| `textwrap` | Wrapping text on the share card | `share_card.py` |
| `argparse` | Command-line options for scripts | `scripts/` |

---

## 4. Python libraries, one by one

### 4.1 pydantic (version 2): data models and validation

**What it is:** classes that check their own data. If something's wrong, you get a clear error instead of bad data spreading through the program.

**Where:** `models.py` (Transaction), `insights.py` (Insights and its parts), `slides.py` (Slide), `api.py` (request bodies), `ai.py` (AI replies).

**What to learn:**

| Concept | Example in the code |
| --- | --- |
| `BaseModel` with typed fields | `class Transaction(BaseModel): date: date; amount: Decimal` |
| Default values | `currency: str = "TTD"` |
| `@field_validator` | `amount_positive` rejects zero or negative amounts |
| Inheritance | `CategorizedTransaction(Transaction)` adds merchant and category |
| `.model_dump()` | Model → dict (`mode="json"` makes dates into strings) |
| `.model_validate(data)` | Dict → model, validating as it goes (used on AI replies) |
| `Field(ge=0, le=1)` | Number must be between 0 and 1 (AI confidence) |
| `ValidationError` | What you catch when data is bad |

**Try this:** in a Python shell, create a `Transaction` with `amount=Decimal("-5")` and read the error.

**Resource:** the official pydantic docs, "Models" and "Validators" pages.

### 4.2 pandas: the analysis engine

**Where:** `insights.py` (almost all of it) and `charts.py`.

**The DataFrame columns** (built in `to_dataframe`): `date, description, merchant, category, amount, direction, balance, method, signed_amount, weekday, weekday_name, month, is_weekend`.

**What to learn, in this order:**

| Skill | Example in the code | Function |
| --- | --- | --- |
| Make a DataFrame from a list of dicts | `pd.DataFrame(rows, columns=[...])` | `to_dataframe` |
| Filter rows with conditions | `df[(df["direction"] == "debit") & (~df["category"].isin(...))]` | `spending_frame` |
| `.dt` accessor on dates | `df["date"].dt.weekday`, `.dt.to_period("M")` | `to_dataframe` |
| `groupby` + `agg` with named outputs | `.agg(total=("amount", "sum"), visits=("amount", "size"))` | `top_merchants` |
| `sort_values`, `head`, `idxmax`, `idxmin` | Biggest day, quietest week | `wildest_day` |
| `iterrows()` | Turning results into pydantic models | several |
| `reindex` with a full date range | Adds zero-spend days so averages are honest | `daily_spend` |
| `resample("W-SUN")` | Weekly totals | `quietest_week` |
| Time slicing with `pd.Timedelta` | `daily[start:start + pd.Timedelta(days=6)]` | `payday_ratio` |
| `.diff()` on dates | Days between charges | `detect_recurring` |
| `median()`, `mean()` | Typical amounts | `detect_recurring`, `detect_anomalies` |
| `.where()` | `signed_amount` (negative for debits) | `to_dataframe` |
| `ffill()` | Carries the last payday forward | `days_since_payday` |
| `pivot_table`, `pivot`, `div` | Month × category shares, heatmap grid | `charts.category_drift`, `charts.calendar_heatmap` |

**The two most important ideas:**

1. **Boolean masks:** `df[df["amount"] > 100]`. Combine them with `&` and `|`, always in brackets.
2. **groupby → aggregate → sort:** about 70% of the analysis is this pattern.

**Try this:** open a Jupyter notebook, run `from money_wrapped import analyze_file`, load the sample statement, then explore `a.df` with your own `groupby` questions. ("Which month had the most eating out?")

**Resource:** the pandas "10 minutes to pandas" guide, then the "Group by" and "Time series" user guide pages.

### 4.3 Regular expressions (`re`)

**Where:** `merchants.py`.

**What to learn:**

| Pattern | Meaning | Used to remove |
| --- | --- | --- |
| `^POS\s+` | "POS" at the start, then spaces | Card terminal prefixes |
| `#\s?\d+` | `#` then digits | Store numbers like `#12` |
| `\b\d{3,}\b` | A standalone run of 3+ digits | Terminal IDs, references |
| `\b\d{2}/\d{2}(/\d{2,4})?\b` | Dates like `12/03` or `12/03/2026` | Dates |
| `(?=...)` | Lookahead: "followed by", without consuming | Mixed codes like `P1A2B3` |
| `(?<![A-Z0-9])...(?![A-Z0-9])` | Not preceded/followed by a letter or digit | Whole-word matching |

Functions used: `re.sub` (replace), `re.search` (find), `re.escape` (treat text literally).

**Try this:** paste the patterns into regex101.com with real-looking descriptions and watch what they match.

### 4.4 PyYAML: the rule files

**Where:** `src/money_wrapped/rules/*.yaml`, loaded with `yaml.safe_load`.

YAML is a friendlier JSON. In the project:

```yaml
Massy Stores: ["MASSY STR", "MASSY STORES"]    # key: list
- name: "a return flight to Miami"             # list of dicts
  price: 3500
```

**Why rules are in YAML and not Python:** you can teach the app new shops without touching code.

Always use `safe_load`, never `load`, because `load` can run code hidden in a file.

### 4.5 pytest: tests

**Where:** `tests/` (75 tests).

| Concept | Example |
| --- | --- |
| Test functions start with `test_` and use `assert` | `assert result.transactions[0].amount == Decimal("50.00")` |
| `pytest.raises` | Checking that bad input raises an error |
| `@pytest.mark.parametrize` | One test, many inputs (`test_clean_amount`) |
| Fixtures | Shared setup, e.g. `sample_analysis` in `conftest.py` |
| `scope="session"` | Build the fixture once for all tests (speed) |
| `conftest.py` | Fixtures every test file can use, found automatically |
| `monkeypatch` | Temporarily replace a function (the fake AI in `test_ai.py`) |
| `tmp_path` | A throwaway folder (the AI cache test) |
| `TestClient` | Calling the API without a running server (`test_api.py`) |

**Commands:**

```bash
pytest                       # everything
pytest -q                    # quiet
pytest tests/test_parsers.py # one file
pytest -k payday             # tests with "payday" in the name
pytest -x                    # stop at first failure
pytest -vv                   # very detailed output
```

### 4.6 FastAPI and uvicorn: the web server

**Where:** `api.py`.

**FastAPI** turns Python functions into web endpoints. **uvicorn** is the program that actually listens for web traffic and hands requests to FastAPI.

| Concept | Example in `api.py` |
| --- | --- |
| Create the app | `app = FastAPI(title="Money Wrapped")` |
| Routes | `@app.get("/api/health")`, `@app.post("/api/sample")` |
| File uploads | `file: UploadFile = File(...)` (needs `python-multipart`) |
| Form fields | `use_ai: bool = Form(False)` |
| Query parameters | `profile: Literal["weekend", "saver", "subscriber"] = "weekend"` |
| JSON bodies via pydantic | `def roast(req: RoastRequest)` |
| `async def` and `await` | `await file.read(...)` |
| Errors | `raise HTTPException(status_code=422, detail="...")` |
| Custom responses | `Response(content=png, media_type="image/png")` |
| Middleware | `privacy_headers` adds headers to every response |
| Serving files | `app.mount("/", StaticFiles(directory=STATIC_DIR, html=True))` |
| Auto docs | Visit `/docs` while the server runs |

**HTTP basics to learn alongside:** GET vs POST, status codes (200 OK, 413 too large, 422 bad input, 500 server error), headers, JSON, and `multipart/form-data` for uploads.

**Resource:** the official FastAPI tutorial. Do "First Steps" through "Request Files" and "Handling Errors".

### 4.7 Plotly: charts

**Where:** `charts.py` builds charts in Python. `app.js` draws them with Plotly.js.

**How the hand-off works:** Python builds a `go.Figure`, `fig.to_json()` turns it into JSON, the API sends it, and the browser calls `Plotly.newPlot(node, fig.data, layout)`. The same chart description works in both languages.

**What to learn:**

| Concept | Example |
| --- | --- |
| `go.Figure(go.Bar(...))` | Weekday bars |
| `go.Heatmap`, `go.Sankey`, `go.Scatter` | Calendar, money flow, payday curve |
| `fig.add_trace(...)` | Category drift adds one bar trace per category |
| `fig.update_layout(...)` | Size, margins, legend, stacking |
| `update_xaxes` / `update_yaxes` | Tick format (`tickprefix="TT$"`), gridlines, `automargin` |
| `hovertemplate` | What shows when you hover or tap |

`_style()` in `charts.py` gives every chart the same look. Change it there to restyle them all.

### 4.8 Pillow (PIL): the share card

**Where:** `share_card.py`.

| Concept | Example |
| --- | --- |
| `Image.new`, `.resize` | Making the gradient (a 1×2 image stretched to 1080×1920) |
| `ImageDraw.Draw(img)` | Drawing text and shapes |
| `draw.text`, `draw.textlength` | Writing text, measuring width to wrap it |
| `draw.rounded_rectangle` | The stat panels |
| `ImageFont.truetype` | Loading fonts |
| RGBA and `Image.alpha_composite` | Translucent panels on their own layer |
| Saving to `BytesIO` | Producing PNG bytes without writing a file |

### 4.9 Anthropic SDK and python-dotenv (optional AI)

**Where:** `ai.py`.

- `anthropic.Anthropic(api_key=...)` then `client.messages.create(model=..., system=..., messages=[...])`
- `python-dotenv` loads `ANTHROPIC_API_KEY` from your `.env` file into `os.environ`
- **Prompting for JSON:** the system prompt asks for JSON only. `_extract_json` digs it out even if the model adds extra words, and pydantic validates it.
- **Caching:** answers are saved to `cache/merchant_categories.json`, so each shop is only ever sent once.
- **Fail-safe design:** every AI call is wrapped so a failure falls back to rules or templates. The app never breaks because the AI is down.

### 4.10 Library summary table

| Library | Install group | One-line job |
| --- | --- | --- |
| pandas | core | Analysis |
| pydantic | core | Data models and validation |
| PyYAML | core | Rule files |
| fastapi | `web` | API endpoints |
| uvicorn | `web` | Runs the server |
| python-multipart | `web` | Lets FastAPI read uploaded files |
| plotly | `web` | Charts (Python side) and serves Plotly.js |
| pillow | `web` | Share card PNG |
| anthropic | `ai` | Claude API |
| python-dotenv | `ai` | Loads `.env` |
| pytest | `dev` | Tests |
| httpx | `dev` | Needed by FastAPI's `TestClient` |

---

## 5. Front-end skills (HTML, CSS, JavaScript)

The front end is **three plain files** with no framework and no build step. That makes it the best possible place to learn web basics.

### 5.1 HTML (`index.html`)

The page holds **all five screens at once**: `#landing`, `#loading`, `#story`, `#nerd` and `#roast`. JavaScript shows one and hides the rest using the `hidden` attribute.

**What to learn:**

- Semantic tags: `<main>`, `<section>`, `<header>`, `<nav>`, `<article>`, `<details>`/`<summary>`
- Forms: `<form>`, `<input type="file">`, `<label for="...">`, `<button type="submit">`
- `id` (unique, used by JavaScript) vs `class` (shared, used by CSS)
- `data-*` attributes: `data-go="nerd"` tells JavaScript where a button leads
- **Accessibility (ARIA):** `role="tab"`, `aria-selected`, `aria-controls`, `role="radiogroup"`, `aria-live="polite"` (screen readers announce changes), `aria-label`
- `<script defer>`: load scripts without blocking the page

### 5.2 CSS (`styles.css`)

| Concept | Where |
| --- | --- |
| Custom properties (variables) | `:root { --night: #1B1446; ... }`, used as `var(--night)` |
| `@font-face` | Self-hosted fonts at the top |
| Flexbox | `.actions`, `.end-actions`, `.tabs` |
| Grid | `.hero` (two columns), `.totals` (three columns) |
| `clamp(min, preferred, max)` | Text that scales with screen size: `clamp(2.6rem, 6.4vw, 5rem)` |
| Media queries | `@media (max-width: 860px)` switches to one column |
| `position: fixed` / `absolute` | The full-screen story and its tap zones |
| Gradients | `.theme-0` … `.theme-7` slide colours |
| `@keyframes` animations | Receipt printing, slide entrance |
| `prefers-reduced-motion` | Turns animation off for people who ask for that |
| `:focus-visible` | Keyboard focus outline |
| Specificity | Why `.story .btn-hot` overrides `.btn-hot` |

**Design tokens:** the colours (night, hibiscus, mango, sea, violet) and the type scale are defined once in `:root`. Change them there.

### 5.3 JavaScript (`app.js`)

The file is organised in sections: helpers, upload, story, share card, Nerd Mode, roast, navigation.

| Concept | Example in `app.js` |
| --- | --- |
| Selecting elements | `$("#slide")` is shorthand for `document.querySelector` |
| Creating elements safely | `el("p", { text: s.caption })` sets `textContent`, which can't run injected code |
| Events | `addEventListener("click", ...)`, `"submit"`, `"keydown"`, `"touchstart"` |
| `async` / `await` and `fetch` | `await fetch("/api/sample", { method: "POST" })` |
| Sending a file | `new FormData()` then `form.append("file", file)` |
| Sending JSON | `body: JSON.stringify({ insights, tone })` with a `Content-Type` header |
| Error handling | `try { ... } catch (err) { showError(err.message) }` |
| Blobs and object URLs | The share card image and CSV download, made in the browser |
| Drag and drop | `dragover` / `drop` events and `DataTransfer` |
| One state object | `state` holds the current results, slide and theme |
| Array methods | `map`, `filter`, `reduce`, `slice` |
| Template literals | `` `${money(v)} a year` `` |
| Spread and destructuring | `{ ...fig.layout, title: undefined }`, `([label, value]) =>` |

**Security point:** the code uses `textContent` (through `el()`), never `innerHTML`, for anything that came from a statement. A shop name like `<script>` is shown as plain text instead of running. Keep it that way.

**Resource:** MDN Web Docs (developer.mozilla.org), specifically the "JavaScript first steps", "Fetching data" and "CSS layout" guides.

---

## 6. Tooling

### 6.1 Virtual environments

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # Mac/Linux
```

A virtual environment keeps this project's packages separate from everything else on your computer.

### 6.2 `pyproject.toml` and editable installs

`pyproject.toml` is the project's ID card: its name, version, required packages, optional groups (`dev`, `web`, `ai`), and settings for pytest.

```bash
pip install -e ".[dev,web]"
```

- `-e` means **editable**: your code changes take effect immediately, with no reinstall
- `[dev,web]` installs the optional groups
- After this, `import money_wrapped` works from anywhere

**The `src/` layout:** code lives in `src/money_wrapped/`. That forces imports to go through the installed package, which catches packaging mistakes early (like a rules file not being included).

**`package-data`:** tells setuptools to include the non-Python files (`rules/*.yaml`, `static/*`, fonts) when the package is installed.

### 6.3 Git and `.gitignore`

Learn `status`, `add`, `commit`, `push`, `pull`, branches and `git log`. Read `.gitignore`, which keeps out `.env` (your key), `data/private/` (statements), `cache/` and other build junk.

**Habit:** run `git status` before every commit, and check that no real statement is listed.

### 6.4 GitHub Actions (`.github/workflows/money-wrapped-tests.yml`, at the repo root)

GitHub only runs workflow files kept at the root of the repo, so this one lives in `python-applications/.github/workflows/` and uses `working-directory` to step into this folder. It only runs when files in `# practice applications/money-wrapped/` change. Every such push runs the tests on GitHub's servers. If something breaks, you'll see a red ✗ on the commit. Learn to read the logs in the **Actions** tab.

### 6.5 Deployment (`render.yaml`, `requirements.txt`)

- `requirements.txt` contains `.[web,ai]`, which tells the host to install this project with those groups
- `render.yaml` gives Render the app's folder (`rootDir`), the build command, the start command (`uvicorn money_wrapped.api:app --host 0.0.0.0 --port $PORT`) and the health check URL
- Render only reads `render.yaml` from the repo root, so copy it there when you're ready to deploy
- Secrets like `ANTHROPIC_API_KEY` go in the host's dashboard, **never** in the repo

**Concepts to learn:** environment variables, `0.0.0.0` vs `127.0.0.1`, ports, health checks, and reading server logs.

---

## 7. Guided tour of the code

Read the files **in this order**. Each one only depends on files above it.

### Step 1: `models.py` (the vocabulary)

- `Direction`: debit (money out) or credit (money in)
- `Category`: the 15 categories
- `NON_SPENDING`: Transfers and Income, which are excluded from "spending"
- `Transaction`: one line from a statement, with validators for positive amounts and non-blank descriptions
- `CategorizedTransaction`: a Transaction plus `merchant`, `category`, `method` (`rule` / `ai` / `default`) and `confidence`
- `ParseError`, `ParseResult`: what a parser returns

### Step 2: `parsers/` (reading files)

- `base.py`: `clean_amount()` handles `TT$1,250.00`, `(85.50)`, `120 DR`. `parse_date()` tries known formats. `detect_day_first()` decides day/month order.
- `generic_csv.py`: `GenericCSVParser` finds the header row, matches columns using `COLUMN_ALIASES`, handles Debit/Credit or a single Amount column, skips junk and footer rows, and collects bad rows as errors instead of crashing.
- `__init__.py`: `parse_statement()` tries each parser in `KNOWN_BANKS`, then the generic one. `read_text()` handles different file encodings.

### Step 3: `merchants.py` (cleaning names)

- `normalize()`: upper-cases the text and strips noise with `NOISE_PATTERNS`
- `contains_term()`: whole-word matching (so "BAR" doesn't match "BARBER")
- `merchant_name()`: checks `rules/merchants.yaml`, otherwise tidies the cleaned text

### Step 4: `categorize.py` (choosing categories)

- `rule_category()`: checks `rules/categories.yaml` top to bottom, and the first match wins
- `categorize()`: rules, then unknown credits become Income, then the optional AI, then Other
- `coverage()`: what share of transactions each method handled

### Step 5: `insights.py` (the analysis, and the biggest file)

Read the result models at the top first (`MerchantStat`, `RecurringCharge`, `Insights`...), then:

| Function | What it finds |
| --- | --- |
| `to_dataframe` | List of transactions → DataFrame with helper columns |
| `spending_frame` | Only real spending (debits, not transfers/income) |
| `daily_spend` | Spend for every calendar day, with an option to ignore fixed bills |
| `top_merchants` | Most-visited shops (ignoring bills, fees, cash) |
| `top_categories` | Spending by category with shares |
| `wildest_day`, `quietest_week` | Extremes |
| `detect_recurring` | Subscriptions and regular payments |
| `detect_payday`, `payday_ratio`, `days_since_payday` | Salary timing and its effect |
| `detect_anomalies` | Unusually large charges |
| `no_spend_stats` | Days with no day-to-day spending |
| `compute_stats` | A dict of numbers the personality rules use |
| `build_insights` | Calls everything and returns one `Insights` object |

### Step 6: the fun layer

- `personality.py`: `RULES` (11 personalities), `pick_personality()`
- `captions.py`: `TEMPLATES`, `Captioner` (stable random choices), `what_if()`, `build_captions()`
- `slides.py`: `build_slides()` decides which slides appear and what they say
- `roast.py`: `NEVER_LIST`, `safe_summary()` (the only data the AI sees), `template_roast()`, `make_roast()`
- `share_card.py`: `render_share_card()`
- `charts.py`: one function per chart, plus `_style()` and `CATEGORY_COLORS`

### Step 7: wiring

- `pipeline.py`: `analyze_file()` = parse → categorize → DataFrame → insights, returned as an `Analysis`
- `ai.py`: optional AI helpers
- `api.py`: endpoints, `build_response()` (bundles everything for the browser), upload checks, privacy headers
- `sample_data.py`: the fake statement generator (three profiles)

### Step 8: the front end

Read `index.html` (structure), then `app.js` top to bottom, then `styles.css`.

### Step 9: tests and scripts

- `tests/conftest.py`: shared fixtures and helpers (`make_txn`, `monthly`, `weekly`)
- Read one test file next to each source file, since tests are the best documentation of what code is meant to do
- `scripts/summary.py`: check your own statement
- `scripts/evaluate_categories.py`: measure accuracy
- `scripts/make_sample_data.py`: regenerate fake CSVs

---

## 8. How the clever bits work

### 8.1 Finding the header row (`generic_csv.py`)

Bank CSVs often start with junk like "Account Statement" or an account number. The parser checks each of the first 30 rows, and the first row that has a **date**, a **description** and **money** column (by name) is treated as the header.

### 8.2 Day-first or month-first? (`detect_day_first`)

If any date's first number is over 12 (e.g. `25/03`), the file must be day-first. If any second number is over 12 (`03/25`), it's month-first. If every date is ambiguous, it defaults to day-first, which is the T&T convention.

### 8.3 Whole-word matching (`contains_term`)

```python
re.search(rf"(?<![A-Z0-9]){re.escape(term)}(?![A-Z0-9])", text)
```

"Not preceded by a letter/digit, the term, not followed by a letter/digit." This stops `ATM` from matching inside `BATMAN`.

### 8.4 Rules → AI → default (`categorize`)

The cheap, predictable method goes first. The AI only sees what rules couldn't handle, only shop names are sent, low-confidence answers (below 0.6) are ignored, and if the AI crashes the transaction becomes Other.

### 8.5 Detecting subscriptions (`detect_recurring`)

For each shop with 3+ charges:

1. Combine same-day charges.
2. Work out the gaps in days between charges.
3. The **median** gap picks the frequency: 6–8 days is weekly, 26–35 monthly, 85–97 quarterly, 355–375 yearly.
4. At least **75% of gaps** must fit that frequency.
5. At least **75% of amounts** must be within **15%** of the median amount.
6. The "typical amount" uses the **last three** charges, so price increases are reflected.

That's why Netflix is detected but your grocery store isn't: the gaps are regular, but the amounts aren't.

### 8.6 Discretionary spending (`daily_spend(..., discretionary=True)`)

Rent, bills and subscriptions land on fixed dates, which would distort "payday week" or "weekend" comparisons. Those comparisons use **day-to-day spending only** (`FIXED_COSTS` removed).

### 8.7 The payday effect (`payday_ratio`)

1. Find the biggest regular monthly income source.
2. For each pay cycle, compare average daily spending in the **7 days after payday** with the **7 days before the next payday**.
3. Average the cycles. A ratio of 2.0 means "twice as much per day right after payday."

### 8.8 Unusual charges (`detect_anomalies`)

For shops with 5+ visits, a charge is flagged if it's **more than 3× the median** for that shop **and** at least TT$100 above it. The median is used instead of the average because one huge charge would drag an average up and hide itself.

### 8.9 Choosing a personality (`personality.py`)

Each rule has a stat and a threshold. The **strength** is `stat ÷ threshold`, so 0.70 weekend share against a 0.62 threshold gives 1.13. Anything at 1.0 or above qualifies, and the strongest wins, with the next one as runner-up. If none qualify, the result is "The Balanced One". Dividing by the threshold is what makes very different stats (a share, a count, a ratio) comparable.

### 8.10 Stable "random" captions (`Captioner`)

`random.Random(seed)` always produces the same sequence for the same seed. The seed comes from the statement's start date, so the same statement always gets the same captions, but different people get different ones.

### 8.11 A stateless server

The API keeps no memory. When you tap "Roast me", the browser sends the `insights` JSON back. FastAPI turns it back into an `Insights` model (`RoastRequest`), which also validates it. That means nothing about a user exists on the server after a request finishes.

---

## 9. How to make common changes

| I want to... | Do this | Then |
| --- | --- | --- |
| Recognise a new shop | Add to `rules/merchants.yaml`, e.g. `Tru Valu: ["TRU VALU", "TRUVALU"]` | Add its keyword to a category in `categories.yaml` |
| Change a shop's category | Move its keyword in `categories.yaml` (order matters: first match wins) | Run `pytest tests/test_categorize.py` |
| Add a category | Add it to `Category` in `models.py`, add a rule block in `categories.yaml`, add a colour in `charts.CATEGORY_COLORS` | Run all tests |
| Support a new bank's CSV | Add a `GenericCSVParser("bank", columns={...})` to `KNOWN_BANKS` in `parsers/__init__.py` | Add a small **fake** fixture CSV and a test in `test_parsers.py` |
| Add a personality | Add a `Rule(...)` to `RULES` in `personality.py`, using a stat from `compute_stats` | Check the sample profiles still get the expected personalities |
| Add a new stat | Add it to the dict returned by `compute_stats` in `insights.py` | Use it in a personality, caption or slide |
| Add a slide | Add a caption template in `captions.py`, then add a `Slide(...)` in `build_slides()` in `slides.py` | No JavaScript change needed |
| Add a chart | Write a function in `charts.py`, add it to `"charts"` in `api.build_response`, add a `<div class="chart" id="c-name">` in `index.html` and the name to `PANELS` in `app.js` | Check it in the browser |
| Change colours | Edit the variables in `:root` in `styles.css`, and `THEMES` in `share_card.py` | Look at every screen |
| Add an endpoint | Add a function with `@app.get` or `@app.post` in `api.py` **above** the `app.mount(...)` line | Add a test in `test_api.py` |
| Change the upload size limit | `MAX_UPLOAD_BYTES` in `api.py` | Update `test_upload_too_big` if needed |
| Change what-if prices | Edit `rules/what_if.yaml` | None needed |

**Golden rule:** after any change, run `pytest`. Before any commit, run `git status`.

---

## 10. Running, testing and debugging

### Everyday commands

```bash
# one-time setup
python -m venv .venv && .venv\Scripts\activate
pip install -e ".[dev,web]"

# run the app (auto-restarts when you save a file)
uvicorn money_wrapped.api:app --reload
# → http://127.0.0.1:8000        the website
# → http://127.0.0.1:8000/docs   interactive API docs

# tests
pytest -q

# check your own statement
python scripts/summary.py data/private/statement_2026.csv

# measure categorization accuracy
python scripts/evaluate_categories.py tests/fixtures/labels_sample.csv
```

### Exploring in a notebook (the fastest way to learn the analysis)

```python
from money_wrapped import analyze_file
a = analyze_file(open("data/sample/sample_statement.csv", "rb").read())

a.insights.personality          # who you are
a.insights.top_merchants        # pydantic models
a.df.head()                     # the DataFrame
a.df.groupby("category")["amount"].sum().sort_values()
```

### Debugging checklist

| Symptom | Where to look |
| --- | --- |
| "Couldn't read this statement" | Run `scripts/summary.py` and compare your CSV header with `COLUMN_ALIASES` |
| Dates come out wrong (March vs December) | `detect_day_first`, or force it with `GenericCSVParser(day_first=True)` |
| A shop has the wrong category | `merchant_name()` result first, then the order in `categories.yaml` |
| Missing subscription | Check its dates and amounts against the rules in section 8.5 |
| Website button does nothing | Browser DevTools (F12) → **Console** tab for errors |
| Website shows an error message | DevTools → **Network** tab → click the `/api/...` request → **Response** |
| Server error (500) | The terminal running uvicorn shows the Python traceback |
| Chart missing | Check `charts.<name>` in the JSON response under DevTools → Network |
| A test fails | `pytest -x -vv tests/that_file.py` and read the assertion |

**Python debugging:** put `breakpoint()` on a line and run the code. It pauses there, so you can inspect variables (`p variable`, `n` for next line, `c` to continue). VS Code's debugger does the same thing with a nicer interface.

---

## 11. A week-by-week study plan

Assumes about 5–6 hours a week. Each week ends with a small, real change to the app, so you learn by owning it.

| Week | Learn | Read | Do |
| --- | --- | --- | --- |
| 1 | Setup, venv, pytest basics | `README.md`, `tests/conftest.py` | Get it running, run tests, click through the sample |
| 2 | Type hints, enums, dataclasses, `Decimal`, pydantic | `models.py`, `test_models.py` | Add a `Category` called "Pets", give it rules and a colour |
| 3 | `csv`, `datetime`, Protocols | `parsers/` | Run `summary.py` on your own statement and fix any problems |
| 4 | Regex, YAML, `lru_cache` | `merchants.py`, `categorize.py` | Add 10 shops from your statement, then label 100 transactions and measure accuracy |
| 5 | pandas 1: filtering, groupby | `insights.py` (first half) | In a notebook, answer 5 of your own questions about the sample data |
| 6 | pandas 2: time series, resample, diff | `insights.py` (second half) | Add a stat: "most expensive month" |
| 7 | The fun layer | `personality.py`, `captions.py`, `slides.py`, `roast.py` | Add a personality and a slide using your new stat |
| 8 | HTTP and FastAPI | `api.py`, `test_api.py` | Add an endpoint `GET /api/categories` that lists all categories |
| 9 | HTML and CSS | `index.html`, `styles.css` | Restyle one screen: colours, spacing or a font size |
| 10 | JavaScript: DOM, events, fetch | `app.js` | Add a filter dropdown (by category) to the transaction table |
| 11 | Plotly and Pillow | `charts.py`, `share_card.py` | Add a chart for your "most expensive month" stat |
| 12 | Git workflow, CI, deployment | `.github/workflows/money-wrapped-tests.yml`, `render.yaml` | Deploy to Render and share the link with a friend |

By week 12, you'll have touched every file and changed each layer, which is exactly what you'd need to talk about it confidently in an interview.

---

## 12. Self-check questions

Try to answer these without looking. If you can't, reread the section shown.

**Python and data (sections 3–4)**

1. Why are amounts `Decimal` when parsed but `float` in the DataFrame?
2. What happens if you create a `Transaction` with `amount=Decimal("0")`?
3. What's the difference between `model_dump()` and `model_dump(mode="json")`?
4. Why is the AI classifier passed into `categorize()` instead of imported inside it?
5. What does `reindex(full_range, fill_value=0.0)` do in `daily_spend`, and why does it matter for averages?

**Logic (sections 7–8)**

6. Why doesn't a weekly grocery trip count as a subscription?
7. Why is the median used for anomalies instead of the average?
8. What would happen to the "Weekend Warrior" score if rent were included in weekend spending?
9. How does the parser handle a file where every date is like `05/06/2026`?
10. A shop is called "SUPERBAR LTD". Does the Eating Out keyword `BAR` match it? Why or why not?

**Web (sections 4.6, 5)**

11. Why does the browser send `insights` back to `/api/roast` instead of the server remembering them?
12. Why must new endpoints go above `app.mount("/", ...)`?
13. Why does `app.js` use `textContent` and never `innerHTML` for shop names?
14. What status code does the API return for a 6 MB upload, and where is that decided?
15. How does a Plotly chart built in Python end up drawn in the browser?

**Maintenance (sections 6, 9, 10)**

16. Which two files do you edit to teach the app a new shop and its category?
17. Where would you look first if the website showed "Something went wrong (500)"?
18. What stops your real statement from being committed to GitHub?
19. What does `pip install -e` give you that a normal install doesn't?
20. What runs automatically when you push to GitHub?

---

*Keep this file in `docs/` and update it when you change how something works. Future you will thank you.*
