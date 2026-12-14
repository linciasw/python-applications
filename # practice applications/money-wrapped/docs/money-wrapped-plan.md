# Money Wrapped — Project Plan

> **Update (Dec 2026):** the front end is now a FastAPI web app (`src/money_wrapped/api.py` + `src/money_wrapped/static/`) instead of Streamlit. Wherever this plan says Streamlit, read it as the web app. The analysis stages are unchanged.

**What this is:** a consumer app that turns a bank statement into a fun, shareable "Wrapped" story, with a **Nerd Mode** behind it for people who want the real data.

**One-line pitch:** *Spotify Wrapped for your bank account. Funny on the front, serious analytics underneath, and your statement never gets stored.*

**How it relates to TT Finance Index:**

| Project | Analyzes | Data source |
| --- | --- | --- |
| TT Finance Index | Banks' **products** (rates, deposits, terms) | Public bank websites and rate sheets |
| **Money Wrapped** | A person's own **transactions** | The user's uploaded statement |

The two projects use different data but the same tools, so skills move between them. Later they connect (see Stage 7).

---

## 1. The Two Layers

### Layer 1 — Wrapped (the fun front door)

A swipeable, mobile-first story of 6–8 slides:

- **Top merchant:** "You and Massy Stores are in a committed relationship."
- **Spending personality:** e.g. Weekend Warrior, Death by Doubles, Subscription Hoarder, Payday Royalty
- **Wildest day:** the date you spent the most, with a dramatic caption
- **The "what if":** "Your food delivery this year = a return flight to Miami."
- **Subscriptions found:** "You pay for 6 things every month. Do you remember all of them?"
- **Roast mode (optional):** an AI-written roast of your habits
- **Share card:** one image summarizing your year, sized for WhatsApp and Instagram stories

### Layer 2 — Nerd Mode (the real data)

- **Money flow (Sankey):** income splitting into bills, food, savings and "mystery spending"
- **Calendar heatmap:** every day colored by spend
- **Subscription detector:** recurring charges with amount and frequency
- **Patterns:** day of week, before/after payday, weekend vs weekday
- **Anomaly flags:** "This charge is 4x your usual at this merchant"
- **Category drift:** how your spending mix changed month to month
- **Burn rate and forecast:** projected balance at month-end
- **Export:** cleaned, categorized transactions as CSV

---

## 2. What Carries Over from TT Finance Index

| Skill / tool | In TT Finance Index | In Money Wrapped |
| --- | --- | --- |
| `pydantic` | `Product`, `Institution` models | `Transaction`, `Statement` models |
| `pytest` | Tests for calculations | Tests for parsers, categories, insights |
| `pandas` | Filtering and ranking products | Grouping, rolling stats, patterns |
| `pdfplumber` | PDF rate sheets | PDF bank statements |
| LLM structured outputs | Extracting rates from PDFs | Categorizing unknown merchants, writing roasts |
| Streamlit | Comparison page | Wrapped MVP and Nerd Mode |
| Docker, GitHub Actions, Render | CI and deployment | Same |

## 3. What's New for This Project

- [ ] Statement parsers per bank (CSV first, PDF later)
- [ ] Merchant-name cleanup and a categorization engine
- [ ] Pattern detection (recurring, payday cycle, anomalies)
- [ ] Personality rules and headline-stat generator
- [ ] Fun copy: captions, "what if" comparisons, roasts
- [ ] Wrapped slide UI and share-image generation
- [ ] Nerd Mode charts (Sankey, heatmap, drift)
- [ ] Privacy design: no storage, then in-browser processing
- [ ] Realistic **fake** sample statement for demos

---

## 4. The Build Stages

Each stage has a **Learn** list, a **Build** list, and a **Done when** test. Don't move on until the "Done when" is true.

Time estimates assume **~5–6 hours/week** alongside the Master's and job applications.

### Stage 0 — Project setup (1 week)

**Learn:** project layout, `pyproject.toml`, virtual environments.

**Build:**
- [ ] Create a standalone repo, `money-wrapped`
- [ ] Layout: `src/`, `tests/`, `data/sample/`, `docs/`
- [ ] Add `data/private/` to `.gitignore` **before** putting any real statement in the folder
- [ ] `pytest` runs (even with zero tests)

**Done when:** you can clone, install and run `pytest` on a fresh machine, and `git status` never shows a real statement.

> ⚠️ Never commit a real statement, and never use anything from work. Only your own data locally, and fake data in the repo.

---

### Stage 1 — Ingest (2 weeks)

**Learn:** `csv` and `pandas.read_csv`, date parsing, `Decimal` for money, pydantic validators.

**Build:**
- [ ] Export your own statement as CSV
- [ ] `Transaction` model: `date`, `description`, `amount`, `direction` (debit/credit), `balance` (optional), `currency`, `source_bank`
- [ ] A parser for your bank: `parse_<bank>_csv(path) -> list[Transaction]`
- [ ] A parser interface so each new bank is one new function, not a rewrite
- [ ] Tests using a small fake CSV in `tests/fixtures/`

**Done when:** a full year of your transactions loads with zero validation errors, and totals match the statement.

---

### Stage 2 — Categorize (2–3 weeks)

**Learn:** regex, string normalization, rule files (YAML or JSON), LLM structured outputs.

**Build:**
- [ ] Merchant cleanup: `"POS 4471 MASSY STR #12"` → `"Massy Stores"`
- [ ] 10–15 categories: Groceries, Eating Out, Doubles & Street Food, Transport, Fuel, Bills & Utilities, Subscriptions, Shopping, Entertainment, Transfers, Cash, Income, Fees, Other
- [ ] `rules.yaml` mapping merchant patterns to categories (start with T&T merchants you actually see)
- [ ] AI fallback for unknown merchants, returning a pydantic `CategoryGuess` with a confidence score
- [ ] Cache AI answers so the same merchant is never sent twice
- [ ] A small hand-labelled set (~100 transactions) to measure accuracy

**Done when:** more than 90% of the hand-labelled set is categorized correctly, and you can report rules accuracy and AI accuracy separately.

---

### Stage 3 — Insights engine (2 weeks)

**Learn:** `groupby`, rolling windows, date features, simple outlier detection (median and IQR).

**Build:**
- [ ] Top merchants and categories
- [ ] Wildest day and quietest week
- [ ] Recurring charge detector (same merchant, similar amount, regular interval)
- [ ] Payday detection and before/after payday spending
- [ ] Anomaly flags per merchant
- [ ] Personality rules, e.g. *Weekend Warrior = more than 45% of spend on Fri–Sun*
- [ ] `build_insights(transactions) -> Insights` (one pydantic object holding everything the UI needs)

**Done when:** running the engine on your year produces at least three stats that make you laugh, and every insight has a test.

---

### Stage 4 — Wrapped MVP (2–3 weeks)

**Learn:** Streamlit layout and session state, basic CSS, Pillow for images.

**Build:**
- [ ] Upload page with a clear privacy line: *"Processed in memory. Never stored."*
- [ ] **Try with sample data** button using the fake statement
- [ ] 6–8 slides with Next/Back navigation, designed for a phone screen
- [ ] Caption templates with a few variations per stat, so it doesn't feel robotic
- [ ] "What if" comparisons using a small table of fun price references (flight, phone, concert ticket)
- [ ] Share card image generated with Pillow
- [ ] Deploy (Streamlit Community Cloud or Render)

**Done when:** a friend uses it on their phone with sample data and screenshots a slide without being asked.

---

### Stage 5 — Nerd Mode (2–3 weeks)

**Learn:** Plotly (Sankey, heatmaps), chart design basics.

**Build:**
- [ ] Money flow Sankey
- [ ] Calendar heatmap
- [ ] Subscription table with yearly cost
- [ ] Day-of-week and payday-cycle charts
- [ ] Category drift by month
- [ ] Burn rate and month-end forecast
- [ ] CSV export of cleaned data

**Done when:** someone who likes data spends more than five minutes in Nerd Mode and finds something they didn't know.

---

### Stage 6 — Fun upgrades (2–3 weeks)

**Build:**
- [ ] **Roast mode:** AI roast using only the computed `Insights` (send stats, never raw transactions)
- [ ] Tone options: gentle, honest, savage
- [ ] Safety rules for the roast: no jokes about income level, debt or hardship
- [ ] More personalities and caption variations

**Done when:** roasts are funny on your data and on three different fake profiles, and never cross the safety rules.

---

### Stage 7 — Scale and connect (ongoing)

**Build:**
- [ ] PDF statement parsing with `pdfplumber`
- [ ] Parsers for more T&T banks (FCB, Republic, RBC, Scotia, credit unions)
- [ ] **In-browser processing** with Pyodide, so statements never leave the device
- [ ] **TT Finance Index bridge:** a slide like *"You kept TT$8,000 in an account earning almost nothing"*, linking to better options in TT Finance Index
- [ ] Payments: free Wrapped, small one-time fee for full deck, roast mode and year-over-year comparison

---

## 5. Rough Timeline

| Stages | Approx. duration | What you can show afterwards |
| --- | --- | --- |
| 0–1 | ~3 weeks | Tested parser for real statements |
| 2–3 | ~4–5 weeks | Categorization with measured accuracy, insights engine |
| 4 | ~2–3 weeks | **Live Wrapped MVP** you can share |
| 5–6 | ~4–6 weeks | Nerd Mode and roast mode |
| 7 | Ongoing | More banks, privacy upgrade, payments |

About **3 months to a live MVP** you can show people and put on your portfolio.

---

## 6. Portfolio Angle

This project shows data-analyst and engineering skills that hiring managers look for:

- Cleaning messy real-world data (statement formats, merchant names)
- Classification with **measured accuracy** (rules vs AI)
- Pattern and anomaly detection
- Data visualization and product thinking
- Privacy-conscious design

CV bullet example: *"Built a consumer spending-insights app that parses bank statements, categorizes transactions at 9X% accuracy using rules plus LLM fallback, and generates shareable visual summaries."*

---

## 7. Your First Steps (next two weeks)

**Week 1**
1. [ ] Create the `money-wrapped` repo and set up the layout (Stage 0)
2. [ ] Add `data/private/` to `.gitignore`
3. [ ] Export one year of your own statement as CSV into `data/private/`
4. [ ] Write the `Transaction` model

**Week 2**
5. [ ] Write the parser for your bank, with a fake-data test
6. [ ] Print: total in, total out, top 5 merchants
7. [ ] Commit and push. First milestone:

> **"I can load a real year of my transactions, validated and tested, and see my top merchants."**

---

## 8. Ground Rules

- **Never store or commit real statements.** Fake data only in the repo.
- **Nothing from work.** Your own data only.
- **AI gets stats, not raw transactions.** Send the computed `Insights`, never full statements.
- **Fun, not shame.** Roasts poke at habits, never at income, debt or hardship.
- **Insights, not advice.** Show patterns and let people decide.
- **Measure, don't guess.** Report categorization accuracy with a labelled test set.
