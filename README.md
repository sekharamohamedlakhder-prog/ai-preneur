# Cash Assistant

**Will your cash stay above your cushion in the next 30 days? If not: when, why, and what to do.**

A shop owner sets the cash they have today, adds bills and money expected, and enters the day's sales each evening.
The app answers with one word (Safe / Careful / Danger), the day, the amount, the cause and one action.

Everything runs on the shop's own computer. No internet, no bank access to the data, and no AI writes the numbers or the sentences.

---

## Run it

You need **Python 3.10+** ([python.org](https://www.python.org/downloads/), tick "Add to PATH" on Windows).

| Windows | macOS / Linux |
|---|---|
| Double-click **`run.bat`** | `sh run.sh` |

The first start installs the packages (about 1 minute), creates the database and the demo shop, and opens **http://127.0.0.1:8000**.
Demo login: **`demo` / `demo1234`** (made-up data).

No internet at the jury table? Put the packages in a `wheels/` folder beforehand (`pip download -r requirements.txt -d wheels`).

---

## How a shop owner uses it

1. **New shop** → name, cash today (drawer + bank), cushion (the minimum to keep).
2. **Bills & income** → rent, suppliers, salaries with their due dates; money customers owe.
3. **Sales today** → one number each evening.
4. **Forecast** → the answer. It updates after every change.

With no sales yet, the forecast is simply *cash today − bills + money expected*. Each day of sales makes it sharper.
Every page has a **?** next to its title that says how to use it.

## Jury path (10 minutes)

The demo shop **Green Store** has small round numbers you can check by hand:
first balance 105,000 DA, sales 5,000 DA a day (3,000 DA on Fridays), cushion 50,000 DA.

0. **Jury page** (<http://localhost:8000/jury/>, no login). Type your own numbers: past sales, bills, days late, cushion. You get the answer, then every step of the calculation, so you can check it by hand.
1. **Forecast.** Danger: on Fri 1 Jan the cash may drop to **31,000 DA**, 19,000 DA under the cushion. Cause: shop rent 60,000 DA. Action: the school canteen owes 30,000 DA; paid before 1 Jan, the lowest becomes 56,000 DA.
2. **Sales today.** Enter a number: the forecast moves by exactly that amount.
3. **Test lab.** Pick a past day: the app hides what came after, forecasts with the frozen model, then shows what really happened.
4. **Your own file.** *Import a file*: any CSV or Excel (French bank statements `Date;Libellé;Débit;Crédit` work). Then open the Test lab on it.
   The 30 exam shops are in [demo_data/test_files](demo_data/test_files/README.md) with their cushions.
5. **Model results.** The official exam numbers, recomputed live from `evidence/replay_exam.csv`.
6. **Extras** (separate menu): late payment test (canteen never pays → 26,000 DA, 11 days under the cushion), who to chase, safe to spend, long term.
7. Switch to **العربية** or **FR** at the top.

---

## Official results (final exam, run once)

30 new made-up shops, 450 forecasts, 13,500 days, main threshold 30%:

| | Our model | Simple guess |
|---|---|---|
| Danger days caught (recall) | **91.0%** | 87.6% |
| Warnings right (precision) | **82.4%** | 79.2% |
| F1 | **86.5%** | 83.1% |
| When it shows **Danger** (40%+), it is right | **85.3%** | |
| Average gap 7 days ahead | **12,656 DA** (59% closer) | 31,088 DA |
| Average gap 30 days ahead | **20,070 DA** (19% closer) | 24,681 DA |
| Real cash inside the likely range | **80%** (target 80%) | |

Details and honest limits: [evidence/FINAL_RESULTS.md](evidence/FINAL_RESULTS.md) · method in plain words: [evidence/HOW_IT_WORKS_SIMPLE.md](evidence/HOW_IT_WORKS_SIMPLE.md).

---

## Code

```
model/      the trained model (frozen) + sentences      → no Django
extras/     add-on features, kept apart (+ ocr/, agent/ for later)
backend/    Django: database, actions, JSON API, pages
frontend/   reference front end (templates, CSS, JS)
docs/       STRUCTURE.md (folders, infrastructure check) · API.md (for a Next.js front end)
```

Full map: [docs/STRUCTURE.md](docs/STRUCTURE.md). API for another front end: [docs/API.md](docs/API.md).

## Tests

```
python manage.py test tests     # 35 tests: model bit-identical to the exam code, pages x 3 languages, API, privacy
```

Use `.venv\Scripts\python` (Windows) or `.venv/bin/python` after the first run.

## Useful commands

```
python manage.py load_demo --reset    # reload the demo shop
python manage.py createsuperuser      # admin at /admin/
```

`CASH_DEBUG=1` for developer error pages; `CASH_SECRET_KEY` to set the key (otherwise one is generated into `.secret_key`, never committed).
