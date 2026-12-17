# Money Wrapped: Build Guide

A step-by-step guide to building it yourself. Each section gives you the design decisions and the reasons for them, then steps to code. Hints are included, but full solutions are not.

**What you're building:** a web app where someone uploads a bank statement and gets a fun, Spotify-Wrapped-style story about their money. Nerd Mode shows the data behind it. There are no accounts, and nothing is stored.

## How to use this guide

1. Read the decisions first. If you disagree with one, write down why before you change it.
2. Do the steps without looking up a full solution.
3. Don't move on until every "Done when" item is true.
4. Answer the exam questions from memory, then check the answers at the end.
5. Commit at the end of each section, with a message saying what changed and why.

If code already exists in your repo folder, build fresh beside it and compare afterwards.

## Roadmap

| # | Section | What you'll have |
|---|---|---|
| 1 | Transactions and fake data | A year of demo data |
| 2 | Stats | Real numbers, tested |
| 3 | Categories | Merchants sorted |
| 4 | Story cards | Wrapped in your terminal |
| 5 | FastAPI backend | A working API |
| 6 | Front end | **A demo you can share** |
| 7 | Nerd Mode | The data layer |
| 8 | Real statement | It works on your own data |
| 9 | Privacy and launch | It's live |

Section 6 is the big milestone. From there you can show it to employers, even if you never finish Section 8.

## The big picture

Data moves in one direction:

```
CSV file -> parser -> transactions -> categories
         -> stats -> cards -> API -> browser
```

Each stage only knows about the stage before it. Demo data skips the parser and joins at "transactions", so you can build everything else first.

## Project layout

```
money-wrapped/
  app/
    models.py
    demo_data.py
    stats.py
    categories.py
    cards.py
    report.py
    main.py
    parsers/
  static/
    index.html
    style.css
    app.js
  tests/
  requirements.txt
  .gitignore
  README.md
```

Create each file when you reach its section, not all at once.

**Before you start:**

1. Create the folder and a virtual environment, then activate it.
2. Install `pytest`.
3. Add `.venv/`, `__pycache__/` and `private/` to `.gitignore`. Real statements will only ever go in `private/`.

---

## Section 1: Transactions and fake data

**Goal:** generate a believable year of transactions with no bank involved.

### Decisions

**One standard shape.** Every bank's format becomes the same `Transaction` object, and the rest of the app only knows that object. A new bank then means one new parser and no other changes.

**`Decimal`, not `float`.** In Python, `0.1 + 0.2` gives `0.30000000000000004`. Money needs exact decimals.

**Signed amounts.** Negative is money out and positive is money in, so net cash flow is just a sum.

**Immutable transactions.** A transaction is a record of something that happened, so nothing should quietly edit it.

### Steps

1. In `app/models.py`, write a frozen dataclass `Transaction` with `date`, `description` and `amount`.
2. In `app/demo_data.py`, write `generate_demo(seed=42)`, which returns a list of transactions.
3. Add a monthly salary and regular bills.
4. Add random small purchases: groceries, food, gas, entertainment.
5. Plant stories you'll look for later:
   - a fast food habit
   - a December spike
   - a small subscription charged every month
   - one very expensive day
6. Make some descriptions messy, like `KFC #0423 POS`. Real statements look like that.
7. Sort by date. Print the count, the first five and the net total.

### Hints

- Use `random.Random(seed)` rather than the global `random` functions.
- Build amounts from strings: `Decimal("45.50")`.
- For random prices, pick a whole number of cents and divide by `Decimal(100)`.

### Done when

- [ ] Two runs with the same seed give identical lists
- [ ] A different seed gives a different list
- [ ] Assigning to `transaction.amount` raises an error

### Exam questions

1. Why is `Decimal(0.1)` wrong when `Decimal("0.1")` is right?
2. What bug does `frozen=True` prevent here?
3. Why does the generator need a seed?

---

## Section 2: Stats

**Goal:** turn transactions into numbers you trust.

### Decisions

**Pure functions.** Each stat takes a list of transactions and returns a result. It doesn't print, read files or use global state, which makes it easy to test.

**Stats don't know about jokes.** This file says "47 visits". Section 4 decides how to make that funny. Keeping them apart means you can rewrite the humour without risking the maths.

**Test with tiny lists.** Use three to six transactions you can add up by hand. Demo data is too big to check by eye.

### Steps

1. In `app/stats.py`, write:
   - `total_spent`, `total_income`, `net`
   - `spend_by_month`
   - `top_merchants_by_visits` and `top_merchants_by_amount`
   - `biggest_day`
   - `longest_no_spend_streak`
2. Write a test for each in `tests/test_stats.py`.
3. Test the edges: an empty list, one transaction, and a tie.
4. Run the stats on your demo data and check they find the stories you planted.
5. **Challenge:** write `find_subscriptions`. Look for the same merchant, a similar amount, and gaps of roughly a month, at least three times.

### Hints

- `collections.Counter` and `defaultdict(Decimal)` do most of the work.
- `sum()` starts from the integer `0`. Use `sum(amounts, Decimal("0"))` so that an empty list still returns a `Decimal`.
- For streaks, use a sorted set of dates and compare each one with the one before it.
- For subscriptions, accept gaps of about 26 to 35 days. Weekends and short months shift the date.

### Watch out

- **Averages:** "average per day" means dividing by calendar days, not by days with a purchase.
- **Posting dates:** many banks show the date a purchase was processed, not the date it was made. Be careful with claims like "you spend most on Mondays".

### Done when

- [ ] Every function has a test, including the empty list
- [ ] The stats find every story you planted
- [ ] You can explain each result by hand on a small list

### Exam questions

4. Why keep the jokes out of `stats.py`?
5. Someone spends $700 across 5 days in a 7-day week. What is the daily average, and what is the common mistake?
6. Why would a check for "exactly 30 days apart" miss real subscriptions?

---

## Section 3: Categories

**Goal:** turn messy descriptions into categories people recognise.

### Decisions

**Keyword rules, not AI.** Rules are free and instant, and you can explain every result. They also keep bank data on your server. Sending descriptions to an outside AI service would break your privacy promise.

**Clean first, then match.** `KFC #0423 POS` and `KFC Independence Sq 12/03` should both be recognised as KFC. Tidy the text once so your rules stay simple.

**Order matters.** Rules run from specific to general, and the first match wins.

**Transfers are not spending.** Moving money to savings, or paying a credit card bill, isn't a purchase. If you count it, every total is wrong. This is the most important rule in the section.

**Admit what you don't know.** Unmatched merchants become `Uncategorised`. A wrong guess costs more trust than a blank.

### Steps

1. Add a fourth field to `Transaction`: `category: str = "Uncategorised"`.
2. In `app/categories.py`, write `normalise(description)`: uppercase, remove digits and symbols, collapse spaces.
3. Write your rules as an ordered list of keyword and category pairs. Start with about 30 local merchants.
4. Write `categorise(transaction)`, which returns a **new** transaction with its category filled in.
5. Add a `Transfers` category, and leave it out of the spending and income stats.
6. Decide how refunds work. My suggestion is that they reduce spending in their category and don't count as income.
7. Print every uncategorised merchant, sorted by number of visits. That list tells you which rule to write next.

### Hints

- `dataclasses.replace(tx, category="Food")` copies a frozen object with one change.
- Keep `&` when you remove symbols, or `T&TEC` turns into `T TEC`.
- Short keywords are risky: `NP` also matches inside other words. Match whole words with the regex `\bNP\b`.

### Done when

- [ ] At least 80% of your demo spending is categorised
- [ ] A transfer to savings doesn't change total spending
- [ ] You have a test for a short keyword that should *not* match

### Exam questions

7. Someone spends $2,000 on a credit card, then pays the $2,000 bill from chequing. Both statements are uploaded. What goes wrong without a Transfers rule?
8. Why does rule order matter? Give an example with two rules.
9. You cover 80% of *transactions*. Why might you cover much less of the *spending*?

---

## Section 4: Story cards

**Goal:** make the numbers fun. By the end you'll have Wrapped in your terminal.

### Decisions

**One function per card.** Each builder takes the stats and returns a card, or `None` if there's nothing interesting to say. Adding a card never touches the others.

**Weak cards stay home.** "Your longest streak was 1 day!" is worse than no card. Give every card a minimum bar.

**Playful, never judgemental.** You don't know what someone is going through. Tease the habit and not the person, and make no jokes about being broke, medical spending or debt.

**Private by default.** Each card has two versions of its text: one with amounts for the owner, and one without for sharing.

### Steps

1. Write a `Card` dataclass with `id`, `title`, `headline`, `body`, `share_text` and `score`.
2. In `app/cards.py`, write these builders:
   - most loyal merchant, by visits
   - biggest day
   - top category
   - longest no-spend streak
   - forgotten subscription
   - most expensive month
   - money personality, from the category mix
3. Give each card a `score` for how surprising it is.
4. Write `build_cards(stats)`: run every builder, drop the `None`s, and keep the best six to eight.
5. Fix the first and last cards: open with an intro and close with a summary.
6. Print the whole story in the terminal.

### Hints

- Keep the builders in a list and loop over it.
- A comparison beats a raw number. "47 visits, almost once a week" lands better than "47 visits".
- Read the cards aloud to a friend. If you have to explain one, rewrite it.

### Done when

- [ ] The terminal story makes someone smile
- [ ] An account with five transactions doesn't crash or show silly cards
- [ ] No `share_text` contains an amount, and a test proves it

### Exam questions

10. Why should a builder return `None` instead of raising an error when there isn't enough data?
11. Which design choice lets you add a card without editing existing ones?
12. Name two ways a card could embarrass someone even with the amounts hidden.

---

## Section 5: FastAPI backend

**Goal:** put your Python behind an API.

### Decisions

**Nothing stored.** The server gets a file, works out the answer, sends it back and forgets it. There's no database and no session. This removes your biggest security risk, because you can't leak what you don't have.

**One report object.** The server sends everything at once: cards, stats and transactions. The browser keeps it in memory, so switching to Nerd Mode needs no new request.

**Pydantic at the edge, dataclasses inside.** Pydantic checks and describes what crosses the API. Your core code stays plain Python.

**Thin routes.** A route reads the request, calls `build_report()` and returns the result. The logic lives in `report.py`, where you can test it without a server.

### The endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/demo` | Report from fake data |
| POST | `/api/analyze` | Report from an uploaded file |
| POST | `/api/recalculate` | Report after category fixes |

Build the first one now. The second comes in Section 8 and the third in Section 7.

### Steps

1. Install `fastapi`, `uvicorn`, `httpx` and `python-multipart`.
2. In `app/report.py`, write `build_report(transactions)`. It categorises, runs the stats and builds the cards.
3. Write Pydantic models for the report.
4. In `app/main.py`, add `GET /api/demo` with a `response_model`.
5. Run `uvicorn app.main:app --reload` and open `/docs`. FastAPI builds that page for you.
6. Serve the `static/` folder with `StaticFiles`.
7. Test the demo route with `TestClient`.

### Hints

- Pydantic sends a `Decimal` as a string, like `"45.50"`. That's good, because it stays exact. Convert it in the browser only when you display it.
- Mount the static files at `/` **after** your API routes. Otherwise the mount catches the API requests first.

### Done when

- [ ] `/api/demo` returns the full report
- [ ] `main.py` contains no calculations
- [ ] Your route test passes

### Exam questions

13. What do you gain and lose by storing nothing?
14. Why send money as a string in JSON?
15. Why is it useful to test `build_report()` without starting a server?

---

## Section 6: Front end

**Goal:** the Wrapped experience. After this, you have something to show people.

### Decisions

**Plain HTML, CSS and JavaScript.** The app has three screens, so a framework would add setup without teaching you the basics. You can move to React later if you outgrow it.

**Phone first.** People will open this on a phone and share from a phone. Design for a narrow screen, then let it grow.

**One idea per screen.** Each card has one big number or phrase and one line under it.

**The first screen has to earn trust.** Put "Try the demo" ahead of the upload button, and say in plain words what happens to the file.

### The screens

1. **Landing:** what it is, the privacy promise, demo button, upload button
2. **Story:** full-screen cards you tap through
3. **Nerd Mode:** tables and charts, built in Section 7

### Steps

1. Sketch the three screens on paper.
2. Build the landing page in HTML and CSS.
3. Fetch `/api/demo` and print it with `console.log`.
4. Keep everything in one `state` object: the report, the current card and the current screen.
5. Write one `render()` function that draws the page from `state`.
6. Move between cards: tap right for next and tap left for back.
7. Add progress bars at the top, then colours and animation.
8. Add loading and error messages.
9. Add a "Hide amounts" switch that swaps `body` for `share_text`.

### Hints

- Put text on the page with `textContent`, never `innerHTML`. Descriptions come from an uploaded file, so treat them as untrusted input.
- Support the arrow keys as well as taps.
- Respect `prefers-reduced-motion` for people who turn animation off.
- For sharing, design cards that look good as a screenshot. Generated images can come later.

### Done when

- [ ] The demo works from start to finish on your phone
- [ ] You can use it with only a keyboard
- [ ] A description containing `<b>test</b>` shows as plain text
- [ ] Two people have tried it without your help

### Exam questions

16. What attack does `textContent` prevent, and how could a bank statement carry it?
17. Why is a single `render()` from `state` easier to debug than updating parts of the page in many places?
18. Why put the demo ahead of the upload button?

---

## Section 7: Nerd Mode

**Goal:** show the data, and show how you got the answers.

### Decisions

**Same report, different view.** Nerd Mode reads the same object as the story, so the two can never disagree.

**Show your working.** Each stat says how it was calculated, including what was left out. That's what makes a nerd trust it.

**Fixes go through the server.** When someone corrects a category, the browser sends the transactions and the corrections to `/api/recalculate`. The maths stays in Python, in one place. Writing it again in JavaScript would give you two versions to keep in step.

### Steps

1. Build a transaction table with search and sorting.
2. Add a bar chart of spending by month.
3. Add a category breakdown sorted from largest to smallest.
4. Add a "How this was calculated" panel.
5. Let people change a merchant's category, and apply it to every transaction from that merchant.
6. Build `POST /api/recalculate` and refresh both views from its answer.
7. Add a CSV export.

### Hints

- Use bars for categories. People compare lengths more easily than pie slices.
- Sort amounts as numbers. As text, `"9.00"` sorts after `"100.00"`.
- In the CSV export, put an apostrophe in front of any **text** cell starting with `=`, `+`, `-` or `@`. Spreadsheets can run those as formulas. Leave the amount column alone, because real amounts start with `-`.
- `/api/recalculate` accepts data from the browser, so validate it like any other input and limit the number of rows.

### Done when

- [ ] The category totals add up to total spending
- [ ] Changing a category updates the story too
- [ ] Every stat has an explanation

### Exam questions

19. Why recalculate on the server instead of in JavaScript?
20. What is CSV injection, and which field in your app could carry it?
21. Your category totals are $40 less than total spending. Name two possible causes.

---

## Section 8: A real statement

**Goal:** make it work with one real bank.

### Decisions

**One bank first.** Get your own bank's format fully right. A second bank will then show you what is really shared between them.

**CSV before PDF.** A CSV has columns. A PDF only has text at positions on a page, which is much harder to read reliably. Check which formats your bank lets you download. If it's PDF only, treat that as a separate project and look at `pdfplumber`.

**Fail loudly.** Never skip a bad row in silence. Say how many rows were read and how many weren't. A total that is quietly wrong is the worst bug this app can have.

**Check against the balance.** If the statement shows balances, then opening balance plus all transactions should equal the closing balance. That one check catches most parser mistakes.

### Ground rules

- Use only your own statement, downloaded as a customer.
- Keep it in `private/`, and run `git status` before every commit.
- For tests, write a fake file in the same format. Don't use a blanked-out real one.
- If you work at a bank, keep this project away from work systems, data and equipment, and check your employer's policy on outside projects before you launch.
- Don't use a bank's logo or suggest that it's involved.

### Steps

1. Open your statement and write down the columns, the date format, how debits are shown, and any extra header or footer lines.
2. Make a fake file in the same format in `tests/`.
3. Write `parse_amount(text)` with tests first, using the table below.
4. Write `parse_date(text)` with one explicit format.
5. Give each parser two functions: `can_parse(header)` and `parse(text)`.
6. Return the transactions **and** a list of rows that failed.
7. Add the balance check.
8. Build `POST /api/analyze` with a file size limit, and connect the upload button.

### Amounts to test

| Input | Expected |
|---|---|
| `45.50` | `45.50` |
| `-45.50` | `-45.50` |
| `1,234.50` | `1234.50` |
| `(45.00)` | `-45.00` |
| `$1,234.50` | `1234.50` |
| empty | an error, or zero if your bank uses separate debit and credit columns |

### Hints

- Use the `csv` module. Splitting on commas breaks on `"1,234.50"`.
- Decode with `utf-8-sig`, which removes the invisible marker Excel can add to the start of a file.
- `03/04/2026` is 3 April here and 4 March in the US. Use `strptime(text, "%d/%m/%Y")` and never guess.
- To enforce the size limit, read one byte more than the maximum. If you get that extra byte, reject the file with status `413`.
- Don't remove "duplicates" automatically. Two identical coffees on the same day can both be real.

### Done when

- [ ] Your own statement passes the balance check
- [ ] A broken row is reported, not hidden
- [ ] An image renamed to `.csv` gives a friendly error
- [ ] No real data appears anywhere in your git history

### Exam questions

22. Why is a silent skip worse than a crash here?
23. Your balance check is out by exactly twice one transaction's amount. What probably happened?
24. You committed a real statement, then deleted it in the next commit. Is it gone?

---

## Section 9: Privacy and launch

**Goal:** put it online and make "nothing stored" true.

### Decisions

**The promise has to be accurate.** "We don't store your statement" needs to hold for logs, error messages, temporary files and your hosting provider, as well as your own code.

**No trackers.** Skip third-party analytics, fonts and scripts. Each one is another company on a page that shows bank data.

**Publish in stages.** Put the demo-only version online first. Turn on uploads once you've been through the checklist.

### A detail worth knowing

FastAPI keeps small uploads in memory, but a file over 1 MB can be written to a temporary file on disk while it's being handled. It's removed afterwards, but it did touch the disk. Keep your limit at 1 MB or lower. Also set a limit at your host or proxy if you can, because your own check only runs after the upload has arrived.

### Steps

1. Search your code for every `print` and log line. None should include a description, an amount or a filename.
2. Check that error pages don't show file contents.
3. Use HTTPS only.
4. Add a Content Security Policy that only allows your own files.
5. Add `Cache-Control: no-store` to the API responses.
6. Add basic rate limiting to the upload route.
7. Write a short privacy page in plain words, including what your host logs.
8. Pin your versions in `requirements.txt`.
9. Deploy the demo-only version.
10. Turn on uploads after the checklist passes.
11. Write the README: a screenshot, a demo link, your design decisions and what you'd do next.

### Launch checklist

- [ ] Demo works on a phone using mobile data
- [ ] Logs contain no personal data after a test upload
- [ ] Oversized, empty and wrong-type files give friendly errors
- [ ] The privacy page matches what the code does
- [ ] All tests pass

### Exam questions

25. Your code saves nothing. Name two places where data could still be kept.
26. Why can't a size check inside your route fully protect the server from huge uploads?
27. In an interview, how would you explain the "no database" decision in two sentences?

---

## Ideas for later

Keep these out of version one:

- A second bank
- PDF statements
- Downloadable share images
- Comparing two years
- Running the parser in the browser, so the file never leaves the person's device

---

## Answers

Try the questions first.

**1.** `0.1` is already an inexact float before `Decimal` sees it, so you get `0.1000000000000000055...`. The string is read exactly.

**2.** One function changing a transaction that another function is still using, which leaves you with wrong totals and no obvious cause.

**3.** It makes the data repeatable. Tests need the same input each time, and a bug you can't reproduce is hard to fix.

**4.** They change for different reasons. You'll rewrite jokes often, and that shouldn't risk breaking a calculation.

**5.** $100, because you divide by all 7 days. Dividing by the 5 spending days gives $140, which is too high.

**6.** Months have 28 to 31 days, and weekends or holidays can delay the charge.

**7.** The $2,000 is counted twice: once as purchases and once as the bill payment.

**8.** The first match wins. With `MASSY STORES` as Groceries and `MASSY` as Shopping, the specific rule must come first. Otherwise every grocery trip becomes Shopping.

**9.** The missing 20% might be a few very large payments, such as rent. Track coverage by amount as well as by count.

**10.** Not having enough data is normal. Errors are for things that shouldn't happen. With `None`, the other cards still appear.

**11.** One independent builder per card, all kept in a list.

**12.** The merchant's name can be sensitive, such as a clinic, bar or betting shop. So can the pattern, such as many late-night visits.

**13.** You gain privacy, simpler code and a much smaller security risk. You lose history, saved corrections and comparisons over time, and a refresh loses the report.

**14.** JavaScript reads JSON numbers as floats, which brings back the precision problem. A string arrives exactly as sent.

**15.** The tests are faster and simpler, and a failure points to your logic rather than the web layer.

**16.** Cross-site scripting (XSS). A description could contain HTML or script, for example from a tampered file or a transfer note that someone else typed.

**17.** The screen always matches `state`. If it looks wrong, you check `state` first and then `render()`, and there's nowhere else to look.

**18.** Uploading a bank statement takes trust. The demo shows people the value before you ask for anything.

**19.** It keeps one version of the rules. Two versions drift apart and eventually show different totals.

**20.** A spreadsheet runs a cell as a formula because it starts with a character like `=`. The description field could carry it.

**21.** Uncategorised spending left out of the breakdown, or refunds or transfers treated differently in the two calculations.

**22.** A crash tells you something is wrong. A silent skip gives a believable wrong total.

**23.** A sign error. A debit was read as a credit, or the other way round.

**24.** No. It's still in the git history. You need to rewrite the history, and if it was pushed, assume it has been seen.

**25.** Any two of: server or host logs, error tracking, temporary files, browser or proxy caches, backups.

**26.** The server has already received the file by the time your route runs. A limit at the host or proxy stops it earlier.

**27.** For example: "The app only needs the statement for a few seconds, so storing it would add risk without adding value. I processed it in memory and accepted the trade-off of no saved history."
