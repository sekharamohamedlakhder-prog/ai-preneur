# Code structure

One rule: **the model decides, the backend stores, the frontend shows.**
Each folder has one job. The front end never computes a number.

```
cash_assistant/
├── model/              THE TRAINED MODEL (frozen). Pure Python + numpy/pandas, no Django.
│   ├── frozen_model.py   the exact code tested in the final exam. Never edit.
│   ├── settings.py       frozen settings: H=30 days, 1,000 futures, thresholds 25% / 40% / 30%
│   ├── forecast.py       run_forecast(table, cushion) → one JSON dict (the whole answer)
│   ├── sentences.py      every sentence shown about money: fixed templates in en / fr / ar
│   └── test_lab.py       "hide the future, forecast, compare with reality"
│
├── extras/             ADD-ON FEATURES, kept apart from the main model
│   ├── what_if.py        late payment, who to chase, safe to spend (same 1,000 futures)
│   ├── long_term.py      month by month review + 12-month plan
│   ├── categories.py     guesses a category from a name (rent, salaries, suppliers...)
│   ├── ocr/              ← future: read a photo of a bill   (see its README)
│   └── agent/            ← future: an assistant that adds lines (see its README)
│
├── backend/            DJANGO: database, logic, HTML pages and JSON API
│   ├── models.py         tables: Shop, Transaction, ImportBatch, ForecastRun (cache)
│   ├── actions.py        everything an owner can do (create shop, add bill, save sales...)
│   ├── extras_actions.py the extras, ready for a page or the API
│   ├── jury.py           Jury page: typed fields -> answer + each step of the calculation
│   ├── choices.py        names in the bill and income dropdowns (en, fr, ar)
│   ├── proof.py          Test lab + official model results
│   ├── forecast_cache.py runs the model once per data change, keeps the result
│   ├── file_import.py    reads any CSV / Excel, guesses columns, refuses bad lines
│   ├── api.py            JSON API  → docs/API.md   (for the Next.js front end)
│   ├── pages.py          HTML pages (the reference front end)
│   ├── urls.py           every address, pages first, then /api/...
│   ├── words.py          interface words en / fr / ar + the "?" help texts
│   └── templatetags/ui.py  small helpers for templates: {% w %}, {% da %} (money), {% help %}
│
├── frontend/           REFERENCE FRONT END (Django templates, plain CSS + JS, works offline)
│   ├── templates/base.html          layout + menu
│   ├── templates/pages/*.html       one file per page
│   ├── templates/parts/*.html       small pieces used by several pages
│   └── static/css/app.css, js/app.js  (chart is a small SVG drawer, no library)
│
├── config/             Django settings, root urls
├── demo_data/          green_store.csv (the demo) + test_files/ (30 exam shops for the jury)
├── evidence/           official exam results (results.json, replay files, FINAL_RESULTS.md)
├── tests/              python manage.py test tests
└── docs/               this file, API.md
```

## How a forecast is made (one request)

```
Transaction rows (database)
   → forecast_cache.shop_table()     7 columns: date, what, money_in, money_out, type, due_date, status
   → model.forecast.run_forecast()   1,000 futures, 30 days
   → JSON dict (status, lowest day, expected, bad, good, chance, planned bills...)
   → model.sentences                 short sentences in the shop language
   → page or API
```

A new shop with no sales yet works the same way: the first balance is a `start` line,
bills are `planned` lines, and with no sales history a normal day counts as 0.
So the forecast is simply *balance − bills + money expected*, which is easy to check by hand.
Each evening the owner adds one `daily` line (sales of the day). After 28 days, the model has
its full history.

## Pages

| Menu | Page | File | Uses |
|---|---|---|---|
| Main | Forecast | pages/forecast.html | actions.forecast |
| Main | Bills & income | pages/bills.html | actions.add_planned / mark_paid / delete_line |
| Main | Sales today | pages/sales.html | actions.save_sales |
| Main | Import a file | pages/import_*.html | file_import |
| Main | Settings | pages/settings.html | actions.update_shop / set_first_balance |
| Proof | Jury page (`/jury/`, no login) | pages/jury.html | jury.run |
| Proof | Test lab | pages/lab.html | proof.test_lab |
| Proof | Model results | pages/results.html | proof.official_results |
| Extras | Late payment test, Who to chase, Safe to spend, Long term | pages/extra_*.html | extras_actions |

Every page has a "?" next to its title (how to use it) and next to hard words.

## Rebuilding the front end in Next.js

Everything a page shows comes from the API (docs/API.md), so a Next.js app can replace `frontend/`
without touching `model/` or `backend/`. Suggested setup:

1. Keep Django running on `127.0.0.1:8000`.
2. In `next.config.js`, proxy `/api/*` to Django, so the browser sees **one origin** and
   the session cookie + CSRF just work:
   ```js
   async rewrites() { return [{ source: "/api/:path*", destination: "http://127.0.0.1:8000/api/:path*" }]; }
   ```
3. On app start: `GET /api/csrf`, keep `csrfToken`, send it as `X-CSRFToken` on every POST / PATCH / DELETE.
4. Show sentences as they come (`text.title`, `text.main`, `text.reason`, `text.action`); they are already
   translated. Ask for a language with `?lang=ar` and set `dir="rtl"` for Arabic.
5. The chart: `forecast.dates`, `forecast.expected` (line), `forecast.bad` / `forecast.good` (band),
   `forecast.cushion` (dashed line), `forecast.events` (dots).

## Infrastructure check

| Point | Today | OK for the jury? | For a real launch |
|---|---|---|---|
| Server | Django dev server on 127.0.0.1 only (run.bat / run.sh) | Yes: local, nothing exposed to the network | gunicorn/uvicorn behind nginx, HTTPS |
| Database | SQLite file `db.sqlite3` | Yes: one user, one laptop | PostgreSQL; backups |
| Secret key | made once in `.secret_key` (git-ignored) or `CASH_SECRET_KEY` | Yes | from a secret store |
| DEBUG | off by default (`CASH_DEBUG=1` to turn on) | Yes | stays off |
| Allowed hosts | 127.0.0.1, localhost only | Yes | the real domain |
| Static files | served with `--insecure` by runserver | Yes, local only | collectstatic + nginx / CDN |
| Uploads | max 20 MB, 50,000 lines, read in memory, never stored | Yes | same, plus virus scan if public |
| Privacy | files never leave the computer; no outside calls; no bank view | Yes | keep: advice stays in the shop |
| Speed | 1,000 futures × 30 days ≈ 0.1–0.3 s; cached until data changes | Yes | same cache; a task queue if many shops |
| Auth | Django sessions + CSRF on every form and API call; each shop visible to its owner only (tested) | Yes | add password reset, rate limit on login |
| Tests | 35 tests: model bit-identical to the exam code, pages × 3 languages, API, owner isolation | Yes | run them in CI |

Known limits, said plainly:
- Sales are entered as **one net number per day**. Small daily spending is not entered separately:
  put regular costs (rent, salaries, suppliers) as bills.
- Under 28 days of sales, the "normal day" uses only the days entered so far (the page says so).
- The long-term page needs a few months of history to say much.
