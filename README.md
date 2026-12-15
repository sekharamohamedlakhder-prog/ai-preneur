# Cash Assistant

**Will your cash stay above the minimum you want to keep? Day by day, for the next 30 days, and what to do if not.**

A small shop owner loads their sales, bills and customer payments. The app answers in one sentence (Safe / Be careful / Danger), shows the day the cash may go too low and why, and what to do: who to chase, which bill to ask to move, how much can be spent safely.

Everything runs on your computer. No internet, no account anywhere, and no AI writes the numbers or the sentences.

---

## Run it (5 minutes)

You need **Python 3.10 or newer** ([python.org](https://www.python.org/downloads/), tick "Add to PATH" on Windows).

| Windows | macOS / Linux |
|---|---|
| Double-click **`run.bat`** | `sh run.sh` |

The first start installs the packages (about 1 minute), creates the database with made-up demo shops, and opens **http://127.0.0.1:8000**. Close the window (or Ctrl+C) to stop.

**Demo accounts** (all made-up data, password for all: `demo1234`):

| User | Role | What they see |
|---|---|---|
| `demo` | Owner | Everything, 2 shops (Green Store, Atlas Bakery) |
| `anis` | Manager | Everything except Settings (people, cushion, deleting data) |
| `helper` | Helper | Only "Today and this week" and "Enter today" |
| `bank` | Bank adviser | Read only: Bank view of all 32 shops, sorted by risk |

No internet at the jury table? Put the packages in a `wheels/` folder beforehand (`pip download -r requirements.txt -d wheels`). `run.bat` / `run.sh` then install from it without the network.

---

## What to try (jury path, 10 minutes)

1. **Log in as `demo`, open Green Store.** Danger: on Fri 1 Jan cash may drop to 31,000 DA, under the 50,000 DA cushion, because of the rent. What to do: the school canteen owes 30,000 DA; if it pays on time the lowest becomes 56,000 DA.
2. **Late payment test.** Choose the canteen payment, slide the days late, tick "Never paid": the chart redraws live (26,000 DA, 11 days under the cushion).
3. **Test lab (the real test).** Open any *Test shop* from the **Bank view** (users `demo` or `bank`). Pick a past day with the slider: the app hides everything after that day, forecasts with the frozen model, then reveals what really happened, day by day (danger caught / missed / false warning) against a simple guess. Then press **Run the test on every past week**.
4. **Your own file.** *Import a file*: any CSV or Excel, any column names (French bank statements with `Date;Libellé;Débit;Crédit` work). You match the columns, see the lines refused with their line number and reason, then get your forecast. Open the Test lab on your own file to see how reliable it is *for you*.
5. **Switch to العربية or FR** at the top (Arabic is right to left; numbers stay `75,000`).
6. **Atlas Bakery → Long term**: 14 months, monthly review (fixed rules R1–R6), month-by-month plan, and "rent every month or every 6 months?".
7. **How reliable is it?** (link on every page): the official exam numbers, **recomputed live** from `evidence/replay_exam.csv`.

---

## Official results (final exam, run once)

30 new made-up shops, 450 forecasts, 13,500 days, main threshold 30%:

| | Our method | Simple guess |
|---|---|---|
| Danger days caught (recall, 30% threshold) | **91.0%** | 87.6% |
| Warnings right (precision, 30% threshold) | **82.4%** | 79.2% |
| F1 | **86.5%** | 83.1% |
| When it shows **Danger** (40%+), it is right | **85.3%** | |
| Average gap 7 days ahead | **12,656 DA** (59% closer) | 31,088 DA |
| Average gap 30 days ahead | **20,070 DA** (19% closer) | 24,681 DA |
| Real cash inside the likely range | **80%** (target 80%) | |

Full tables and honest limits: [evidence/FINAL_RESULTS.md](evidence/FINAL_RESULTS.md). Plain-words method: [evidence/HOW_IT_WORKS_SIMPLE.md](evidence/HOW_IT_WORKS_SIMPLE.md).

Honest limits (also shown in the app):
- On medium and hard shops, F1 is only a little above the simple guess; the big win there is the amount 7 days ahead.
- All test shops are synthetic. Real shops can surprise more; that is why the Test lab runs on your own file.

---

## How it is built

```
engine/            pure Python, no Django: the forecast and everything around it
  model_v3.py        the frozen exam model, copied unchanged (known_at, forecast_v3, real_cash)
  forecast.py        simulate() = forecast_v3 step by step, + what-if moves; run_forecast() -> JSON
  whatif.py          late payment, big purchase, who to chase / who to ask (same 1,000 futures)
  backtest.py        Test lab (test_at), every past week (shop_backtest), truth check
  review.py          long term: months, repeating bills, 12-month plan, advice rules R1-R6
  texts.py           every sentence: fixed templates in EN / FR / AR filled with numbers
  categories.py      rent, salaries, suppliers... guessed from the name, editable
engine_tests/      11 tests: Green Store numbers, bit-identical to forecast_v3, official scores
shops/             Django app: models, roles, importer, pages, words.py (interface in 3 languages)
evidence/          results.json, replay files, final results
demo_data/         Green Store + 30 test shops (until 13 Nov, and the full truth)
```

- **Django 5 + SQLite**, one local process. Forecasts are cached per shop and recomputed when a line changes.
- **The engine contract:** `run_forecast(table, cushion)` takes the 7-column table (`date, what, money_in, money_out, type, due_date, status`) and returns plain JSON (dates, expected, bad, good, chance below cushion per day, status, lowest day, reason, planned list). The pages only read that JSON.
- **The model is untouched:** `simulate()` makes the same random draws in the same order as `forecast_v3`; a test checks the results are identical on 3 exam shops at 3 dates.
- **No AI in the loop:** every sentence comes from `engine/texts.py` templates; every number comes from the engine.
- **Safety:** the app never pays, calls or sends anything. "Copy for WhatsApp" only copies text. Files are read by the local server and stay on the computer.
- Interface: our own CSS and a small SVG chart in plain JavaScript (no CDN, works offline). This replaces Tailwind/HTMX/Chart.js from the first plan so nothing needs the internet.

## Tests

```
python -m unittest engine_tests.test_engine     # 11 engine tests (about 2 s)
python manage.py test shops                     # 9 web tests: every page x 3 languages, roles, import, lab
```

Use `.venv\Scripts\python` (Windows) or `.venv/bin/python` after the first run.

## Useful commands

```
python manage.py load_demo --reset    # reload the made-up demo shops from scratch
python manage.py createsuperuser      # admin at /admin/
```

Settings: `CASH_DEBUG=1` for developer error pages; `CASH_SECRET_KEY` to set the key (otherwise one is generated into `.secret_key`, never committed).
