# JSON API

Base: `http://127.0.0.1:8000/api` (through a Next.js rewrite: just `/api`). Code: `backend/api.py`.

- **Auth**: Django session cookie. `POST /api/login` sets it.
- **CSRF**: call `GET /api/csrf` once, then send header `X-CSRFToken: <csrfToken>` on every POST / PATCH / DELETE.
- **Body**: JSON (`Content-Type: application/json`), except file import (multipart).
- **Language**: add `?lang=en|fr|ar` to get sentences in that language (default: the shop's language).
- **Errors**: `{"error": "Short message."}` with status `400` (bad input), `401` (not logged in), `404` (not your shop), `403` (missing CSRF).
- **Money**: plain numbers, in the shop's currency (`shop.currency`, default DA). Dates: `YYYY-MM-DD`.

## Account

| Method | Path | Body | Answer |
|---|---|---|---|
| GET | `/csrf` | | `{"csrfToken": "..."}` |
| POST | `/login` | `{"username", "password"}` | `{"username"}` |
| POST | `/logout` | | `{"ok": true}` |
| GET | `/me` | | `{"username"}` |

## Shops

| Method | Path | Body | Answer |
|---|---|---|---|
| GET | `/shops` | | `[Shop + "status"]` |
| POST | `/shops` | `{"name", "first_balance", "cushion"?, "language"?, "currency"?, "first_balance_date"?}` | `Shop` |
| GET | `/shops/{id}` | | `Shop` |
| PATCH | `/shops/{id}` | any of `name, cushion, language, currency, first_balance, first_balance_date` | `Shop` |
| DELETE | `/shops/{id}` | | `{"ok": true}` |

`Shop` = `{"id", "name", "cushion", "currency", "language", "is_example", "first_balance", "first_balance_date"}`.
A new shop's first balance is dated **yesterday evening** unless `first_balance_date` is given.

## Main: the forecast

`GET /shops/{id}/forecast` →

```json
{
  "shop": { "...": "Shop" },
  "setup": {"balance": true, "bills": true, "sales": true, "done": true},
  "few_sales": false,
  "text": {
    "title": "Danger",
    "main": "Fri 1 Jan: cash may drop to 31,000 DA, 19,000 DA under your cushion.",
    "reason": "Cause: Shop rent, 60,000 DA on Fri 1 Jan.",
    "action": "School canteen order owes you 30,000 DA. Paid before Fri 1 Jan, your lowest becomes 56,000 DA."
  },
  "cards": [
    {"key": "when", "question": "When?", "value": "Fri 1 Jan", "lines": ["Day 19 of 30", "Days at risk: 2 of 30"], "tone": "danger", "link": null},
    {"key": "lowest | missing (or free) | why | do | cash", "...": "same fields; always 6 cards, in this order"}
  ],
  "coming_up": [{"what", "amount", "expected_date", "...": "next 7 days"}],
  "forecast": {
    "today": "2026-12-13", "cushion": 50000, "horizon": 30, "cash_tonight": 75000,
    "status": "danger | careful | safe",
    "dates": ["2026-12-14", "..."],
    "expected": [], "bad": [], "good": [], "chance_below": [], "level": ["ok | watch | danger"],
    "lowest": {"date", "index", "expected", "bad", "bad_date"},
    "missing": {"likely", "bad"},
    "days_at_risk": 7, "days_under": 3, "first_risk_day": "...", "safe_to_spend": 0,
    "planned": [{"id", "what", "amount", "type", "due", "expected_date", "past_delays", "usually_late", "late_now", "in_forecast", "lost", "category"}],
    "events": [{"index", "amount", "what"}],
    "normal_day": {"0": 5000, "...": "Mon..Sun"}, "payday_extra": 0, "history_days": 78
  }
}
```

Show `text.*` as is. Amounts inside sentences are wrapped in invisible Unicode isolates (U+2066 … U+2069) so they read correctly inside Arabic text: keep them. `status` gives the colour. Every number in `text` comes from `forecast`.
If the shop has no first balance yet: `400 {"error": "Set your first balance to start."}`.

## Main: bills, money expected, sales

| Method | Path | Body | Answer |
|---|---|---|---|
| GET | `/shops/{id}/lines?status=planned&type=bill` | | `[Line]` |
| POST | `/shops/{id}/lines` | `{"kind": "bill" \| "income", "what", "amount" (> 0), "due"}` | `Line` |
| POST | `/shops/{id}/lines/{line}/paid` | `{"paid_on"?}` (default today) | `Line` |
| DELETE | `/shops/{id}/lines/{line}` | | `{"ok": true}` |
| GET | `/shops/{id}/sales` | | `{"next_day", "recent": [{"date", "amount"}]}` |
| POST | `/shops/{id}/sales` | `{"day", "amount"}` (same day again = replace) | same as GET |
| POST | `/shops/{id}/import` | multipart: `file`, `save=1` to save (else only checks), `mode=replace\|add`, `mapping`? (JSON), `date_order=day\|month` | `{"saved", "report", "refused", "mapping", "header"}` |

`Line` = `{"id", "date", "what", "money_in", "money_out", "type": "start|daily|bill|customer", "due_date", "status": "done|planned"}`.

## Proof

| Method | Path | Answer |
|---|---|---|
| GET | `/shops/{id}/test-lab?day=YYYY-MM-DD&cushion=` | `{"days", "default_day", "result": {dates, expected, bad, good, real, simple, chance, verdict, scores...}}` |
| GET | `/shops/{id}/test-lab?all=1` | `{"days", "default_day", "every_week": {...}}` |
| GET | `/model-results` | `{"official", "recomputed", "gap_by_day", "inside", "calibration"}` (no login needed) |
| GET | `/jury?lang=` | `{"fields": {example}, "bills": [{key, name}], "income": [{key, name}], "variables": [{name, value, meaning}]}` (no login) |
| POST | `/jury?lang=` body = the same `fields` | `{"forecast", "text", "cards", "steps": {cash, normal_day, payday_extra, payments, days}}` or 400 `{"error", "errors": [{field, message}]}` (no login, nothing saved) |

Jury fields: `today`, `balance`, `paid`, `cushion`, `s28` ... `s1` (sales of the 28 past days, `s1` = `today`),
`b0_` ... `b5_` (bills) and `c0_` ... `c3_` (money expected), each with `name` (a key), `amount`, `due`, `l1` `l2` `l3` (days late).

## Extras

| Method | Path | Answer |
|---|---|---|
| GET | `/shops/{id}/extras/late-payment?line=&days=10` or `&never=1` | `{"ok", "sentence", "status", "lowest_before", "lowest_after", "compare", "alt": [30 values]}` |
| GET | `/shops/{id}/extras/who-to-chase` | `{"chase": [{"text", "gain", ...}], "ask": [...]}` |
| GET | `/shops/{id}/extras/safe-to-spend?amount=&date=` | `{"safe_to_spend", "text", "test", "first_day", "last_day"}` |
| GET | `/shops/{id}/extras/long-term` | `{"months", "plan", "advice", "repeating", "rent", ...}` |

## Example (fetch)

```js
const { csrfToken } = await (await fetch("/api/csrf")).json();
const post = (url, body) => fetch(url, { method: "POST", headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken }, body: JSON.stringify(body) });

await post("/api/login", { username: "demo", password: "demo1234" });
const shops = await (await fetch("/api/shops")).json();
const f = await (await fetch(`/api/shops/${shops[0].id}/forecast?lang=fr`)).json();
console.log(f.text.title, f.text.main);
```
