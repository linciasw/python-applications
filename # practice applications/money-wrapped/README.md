# Money Wrapped 💸

**Spotify Wrapped for your bank account.** Upload a bank statement and get a funny, shareable story of your money year, plus a **Nerd Mode** with real analytics for people who want the data.

- 🎁 **Wrapped:** spending personality, your #1 spot, biggest habit, wildest day, subscriptions on autopilot, payday effect, "what if" comparisons, and a share card
- 🤓 **Nerd Mode:** money-flow Sankey, calendar heatmap, weekday and payday patterns, category drift, recurring payments, unusual charges, burn-rate estimate, cleaned CSV export
- 🔥 **Roast Mode:** jokes about your habits (never about income, debt or you as a person)
- 🔒 **Private by design:** statements are processed in memory and never stored

> Status: in development. Python (FastAPI, pandas, pydantic, Plotly) on the back end, plain HTML/CSS/JavaScript on the front end. No build step, no database.

---

## Quick start

```bash
git clone https://github.com/linciasw/python-applications.git
cd "python-applications/# practice applications/money-wrapped"
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
pip install -e ".[dev,web]"

pytest                                     # 75 tests should pass
python scripts/make_sample_data.py         # fake statements in data/sample/
uvicorn money_wrapped.api:app --reload     # then open http://127.0.0.1:8000
```

Click **Try a sample year** to see the whole thing with fake data. The API docs are at http://127.0.0.1:8000/docs.

Optional AI features (unknown-merchant categorization, fresh roasts):

```bash
pip install -e ".[ai]"
cp .env.example .env    # then paste your ANTHROPIC_API_KEY into .env
```

Without a key, everything still works using rules and built-in roast templates.

---

## Using your own statement

1. Export a CSV from online banking (a full year is best).
2. Save it in `data/private/` (this folder is git-ignored, so it can never be committed).
3. Check it parses:
   ```bash
   python scripts/summary.py data/private/statement_2026.csv
   ```
   This prints totals, top merchants, and a list of **merchants it didn't recognise**.
4. Add unrecognised merchants to `src/money_wrapped/rules/merchants.yaml` and `categories.yaml`, then run the summary again.
5. If your bank uses unusual column names, add an entry to `KNOWN_BANKS` in `src/money_wrapped/parsers/__init__.py` (see the example there).

### Measure categorization accuracy

```bash
# 1. Pull 100 random transactions into a labelling file
python scripts/evaluate_categories.py --export data/private/statement_2026.csv data/private/labels.csv
# 2. Open labels.csv and fill in the true_category column by hand
# 3. Score it
python scripts/evaluate_categories.py data/private/labels.csv
```

Paste the results table into `docs/accuracy.md`.

---

## How it works

```
Browser (static/index.html + app.js)
  │  POST /api/analyze (CSV)        POST /api/roast, /api/share-card (insights sent back)
  ▼
api.py (FastAPI, stateless)
  │
CSV bytes
  └─ parsers/        find the header, match columns, read dates & amounts  → Transaction
      └─ merchants.py   "POS 4471 MASSY STR #12" → "Massy Stores"
          └─ categorize.py  rules first, optional AI for unknowns       → CategorizedTransaction
              └─ insights.py  top spots, wildest day, recurring, payday, anomalies → Insights
                  ├─ slides.py, personality.py, captions.py, roast.py, share_card.py  (Wrapped)
                  └─ charts.py  → Plotly JSON, drawn by Plotly.js in the browser   (Nerd Mode)
```

### API

| Endpoint | What it does |
| --- | --- |
| `POST /api/analyze` | Upload a CSV (`file`, optional `use_ai`). Returns insights, slides, charts and cleaned transactions |
| `POST /api/sample?profile=weekend` | Same, using a fake statement (`weekend`, `saver`, `subscriber`) |
| `POST /api/roast` | Body: `{insights, tone, use_ai}`. Returns a roast and a compliment |
| `POST /api/share-card` | Body: `{insights, theme}`. Returns a PNG |
| `GET /api/health` | Status, and whether AI is switched on |

The server never remembers anything between requests. The browser holds the results and sends the insights back when it needs a roast or a card.

| File | What it does |
| --- | --- |
| `models.py` | `Transaction`, `CategorizedTransaction`, `Category`. Money is `Decimal` (exact). |
| `parsers/base.py` | `clean_amount()`, `parse_date()`, day-first detection |
| `parsers/generic_csv.py` | Works with Debit/Credit or single Amount layouts, skips junk lines |
| `merchants.py` | Cleans descriptions and maps them to friendly names |
| `categorize.py` | Rules → AI fallback → default. Tracks which method was used |
| `ai.py` | Optional Anthropic calls. Sends merchant names only, caches answers |
| `insights.py` | All the analysis, returned as one `Insights` object |
| `personality.py` | 11 spending personalities, picked by strongest signal |
| `captions.py` | Caption templates and "what if" comparisons |
| `roast.py` | Template roasts, optional AI roasts, never-list safety check |
| `share_card.py` | 1080×1920 story image with no balances or totals |
| `charts.py` | Plotly charts for Nerd Mode |
| `sample_data.py` | Realistic fake statements (3 personalities) |
| `pipeline.py` | `analyze_file()`: one call from file to finished analysis |
| `slides.py` | Picks the story slides and their words from `Insights` |
| `api.py` | FastAPI app: endpoints, upload limits, privacy headers, serves the front end |
| `static/` | The website: `index.html`, `styles.css`, `app.js`, self-hosted fonts |
| `rules/*.yaml` | Merchant names, category keywords, what-if prices: edit freely |

---

## Privacy

- Real statements live only in `data/private/` (git-ignored). The repo contains **fake data only**.
- The app processes uploads in memory and doesn't save them.
- AI categorization sends **only cleaned merchant names**. AI roasts send **only** personality, top merchant names and category percentages: no income, balances or raw transactions.
- Share cards show names and percentages, never balances or totals.
- API responses are sent with `Cache-Control: no-store`, so browsers don't keep them.
- Fonts and Plotly.js are served by the app itself, so no third party (Google Fonts, a CDN) sees visitors.

## Deploy

**Render (free tier):** push the repo to GitHub, then in Render choose **New → Blueprint** and pick the repo. `render.yaml` has the build and start commands. Add `ANTHROPIC_API_KEY` in the dashboard if you want AI features.

Any host that runs Python works the same way:

```bash
pip install -r requirements.txt
uvicorn money_wrapped.api:app --host 0.0.0.0 --port 8000
```

Before going public, consider adding rate limiting (e.g. `slowapi`) so nobody can spam the AI endpoints with your key.

*Insights, not financial advice.*
