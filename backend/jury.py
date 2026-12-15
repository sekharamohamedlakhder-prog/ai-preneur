"""The jury page: a juror types every number the model needs, and sees the answer with its calculation.
Nothing is saved in the database. Used by pages.jury and api.jury.

Fields (all plain text / numbers)
  today         last past day, "YYYY-MM-DD"
  balance       cash before the 28 past days
  paid          bills already paid during those days (total)
  cushion       minimum cash to keep
  s28 ... s1    sales of each past day, s1 = `today`, s28 = the oldest. Empty = 0
  b0_* ... b5_* bills to pay       _name (key of choices.BILLS)  _amount  _due  _l1 _l2 _l3 (days late, last 3 times)
  c0_* ... c3_* money expected     same, names from choices.INCOME
"""
import math
from datetime import date, timedelta

import pandas as pd

from model import sentences as S
from model.forecast import run_forecast
from model.frozen_model import is_payday
from model.settings import DANGER, H, K_FAR, K_NEAR, LOST_AFTER, MAIN, MIN_OWN, N, PAYDAY, SEED, WATCH

from .choices import BILLS, INCOME, label

DAYS, N_BILLS, N_INCOME = 28, 6, 4
ROWS = [("b", i, BILLS) for i in range(N_BILLS)] + [("c", i, INCOME) for i in range(N_INCOME)]
PARTS = ("name", "amount", "due", "l1", "l2", "l3")


def field_names():
    return (["today", "balance", "paid", "cushion"] + [f"s{k}" for k in range(DAYS, 0, -1)]
            + [f"{p}{i}_{x}" for p, i, _ in ROWS for x in PARTS])


def example(today=None):
    """Small round numbers, so the result can be checked by hand."""
    t = today or date.today() - timedelta(days=1)
    f = dict.fromkeys(field_names(), "")
    f.update(today=t.isoformat(), balance="20000", paid="87000", cushion="50000")
    for k in range(1, DAYS + 1):
        f[f"s{k}"] = "3000" if (t - timedelta(days=k - 1)).weekday() == 4 else "5000"
    for row, name, amount, due, late in [
            ("b0", "rent", 60000, 19, (0, 0, 0)), ("b1", "supplier", 25000, 7, (2, 2, 2)),
            ("b2", "salaries", 15000, 18, (0, 0, 0)), ("b3", "electricity", 8000, 10, (2, 2, 2)),
            ("c0", "canteen", 30000, 15, (5, 6, 6))]:
        f.update({f"{row}_name": name, f"{row}_amount": str(amount),
                  f"{row}_due": (t + timedelta(days=due)).isoformat()})
        f.update({f"{row}_l{i + 1}": str(x) for i, x in enumerate(late)})
    return f


def empty():
    f = dict.fromkeys(field_names(), "")
    f["today"] = (date.today() - timedelta(days=1)).isoformat()
    return f


def clean(data):
    """Keep only known fields, as short text."""
    return {k: str("" if data.get(k) is None else data.get(k)).strip()[:40] for k in field_names()}


def _num(x, lo=0.0, hi=1e11):
    v = float(x.replace(",", "").replace(" ", ""))
    if not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError("out of range")
    return v


def read(f, lang="en"):
    """fields -> (7-column table, cushion, errors). errors = [(field, message)]"""
    errors = []

    def num(k, lo=0.0, needed=False):
        if f[k] == "" and not needed:
            return 0.0
        try:
            return _num(f[k], lo)
        except ValueError:
            errors.append((k, "Please enter an amount."))
            return 0.0

    def day(k):
        try:
            d = date.fromisoformat(f[k])
            if 2000 <= d.year <= 2100:
                return d
        except ValueError:
            pass
        errors.append((k, "Please choose a date."))
        return None

    def line(d, what, money_in, money_out, type_, due=None, status="done"):
        rows.append({"date": d, "what": what, "money_in": money_in, "money_out": money_out, "type": type_,
                     "due_date": due, "status": status})

    rows = []
    t = day("today") or date.today()
    balance, paid, cushion = num("balance", -1e11, True), num("paid"), num("cushion", needed=True)
    before = t - timedelta(days=DAYS)
    line(before, "First balance", balance, 0, "start")
    line(before, "Already paid", 0, paid, "start")
    if any(f[f"s{k}"] for k in range(1, DAYS + 1)):
        for k in range(DAYS, 0, -1):
            line(t - timedelta(days=k - 1), "Sales of the day", num(f"s{k}"), 0, "daily")
    else:                                          # new shop: only the balance and the planned payments
        line(t, "Today", 0, 0, "start")

    seen = {}
    for p, i, names in ROWS:
        r = f"{p}{i}_"
        if not any(f[r + x] for x in PARTS):
            continue
        if f[r + "name"] not in names:
            errors.append((r + "name", "Please enter a name."))
            continue
        amount, due = num(r + "amount", 0.01, True), day(r + "due")
        what = label(names, f[r + "name"], lang)
        seen[what] = seen.get(what, 0) + 1
        if seen[what] > 1:                         # two suppliers: each keeps its own delays
            what += f" {seen[what]}"
        type_ = "customer" if p == "c" else "bill"
        for j in (1, 2, 3):                        # past payments only teach the delay: amount 0
            if f[f"{r}l{j}"] == "":
                continue
            try:
                late = int(_num(f[f"{r}l{j}"], -30, 44))
            except ValueError:
                errors.append((f"{r}l{j}", "Days late: a number from -30 to 44."))
                continue
            paid_on = before - timedelta(days=30 * j)
            line(paid_on, what, 0, 0, type_, paid_on - timedelta(days=late))
        if due:
            line(due, what, amount if p == "c" else 0, 0 if p == "c" else amount, type_, due, "planned")
    return pd.DataFrame(rows), cushion, errors


def run(f, lang="en"):
    """The answer and every step of the calculation."""
    table, cushion, errors = read(f, lang)
    if errors:
        return {"errors": [{"field": k, "message": m} for k, m in errors]}
    fc = run_forecast(table, cushion)
    start = table[table["type"] == "start"]
    cash, days = fc["cash_tonight"], []
    for j, d in enumerate(fc["dates"]):
        dt = date.fromisoformat(d)
        normal = fc["normal_day"][dt.weekday()] + (fc["payday_extra"] if is_payday(dt) else 0)
        items = [p for p in fc["planned"] if p["expected_date"] == d and p["in_forecast"]]
        morning, cash = cash, cash + normal + sum(p["amount"] for p in items)
        days.append({"date": d, "start": morning, "sales": normal, "items": items, "end": cash,
                     "expected": fc["expected"][j], "bad": fc["bad"][j], "good": fc["good"][j],
                     "chance": fc["chance_below"][j], "level": fc["level"][j]})
    return {"errors": [], "forecast": fc, "text": S.owner_sentences(fc, lang), "cards": S.answer_cards(fc, lang),
            "steps": {"cash": {"balance": float(start["money_in"].sum()), "paid": float(start["money_out"].sum()),
                               "sales": float(table.loc[table["type"] == "daily", "money_in"].sum()),
                               "today": fc["cash_tonight"]},
                      "normal_day": [{"day": S.DAYS_FULL[lang][w], "amount": fc["normal_day"][w]} for w in range(7)],
                      "payday_extra": fc["payday_extra"], "payments": fc["planned"], "days": days}}


def settings_table():
    """Every fixed variable of the model: (name in the code, value, meaning)."""
    return [
        ("H", H, "Number of days the model looks ahead from tomorrow."),
        ("N", f"{N:,}", "Number of possible 30-day futures simulated to estimate risk and the likely range."),
        ("last28", DAYS, "Past days used to compute each weekday's normal sales and daily surprises."),
        ("last56", 56, "Past days checked to measure how much extra sales happen on payday days."),
        ("PAYDAY", PAYDAY.replace(" to ", " → "), "Days of the month (26th to 3rd) treated as payday days, which get the payday sales boost."),
        ("MIN_OWN", MIN_OWN, "Minimum past payments before a bill or customer uses only its own delays instead of the type average."),
        ("LOST_AFTER", LOST_AFTER, "Days after a due date when an unpaid item is treated as lost and may never be paid."),
        ("block", 7, "Size of the 7-day blocks used when replaying past daily surprises so good or bad weeks stay grouped."),
        ("K_NEAR", f"× {K_NEAR}", "Multiplier on daily sales surprises for days 1–14, setting how wide the uncertainty range is in the first two weeks."),
        ("K_FAR", f"× {K_FAR}", "Multiplier on daily sales surprises for days 15–30, widening the uncertainty range further into the month."),
        ("P10 / P50 / P90", "10% / 50% / 90%", "Percentiles of the 1,000 futures shown as bad case (10%), expected cash (50%), and good case (90%) — an 80% prediction interval."),
        ("WATCH", f"{WATCH:.0%}", "Risk level (share of futures below the cushion) at which a day turns orange to warn you to watch out."),
        ("DANGER", f"{DANGER:.0%}", "Risk level (share of futures below the cushion) at which a day turns red to signal danger."),
        ("MAIN", f"{MAIN:.0%}", "Risk threshold used to flag danger days when computing the model's official exam accuracy scores."),
        ("SEED", SEED, "Fixed random seed so entering the same numbers always produces the exact same forecast."),
    ]
