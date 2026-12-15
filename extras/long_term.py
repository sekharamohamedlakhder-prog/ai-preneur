"""Long term: F1 spending check, F4 monthly review rules, F5 repeating bills + month plan, F6 rent.
Reads the shop file only (and, for R3, the same 1,000 futures). Never changes the 30-day forecast."""
import calendar
import re
from datetime import timedelta

import numpy as np
import pandas as pd

from .categories import FIXED_COSTS, add_categories, normalize
from model.forecast import prepare, run_forecast, today_of

# all thresholds are written on screen
R1_POINTS = 5.0; R2_GROWTH = 0.10; R4_MIN_N = 3; R4_DELAY = 10; R5_SHARE = 0.30; R6_FIXED = 0.40


def _month_key(d):
    return f"{d.year:04d}-{d.month:02d}"


def months_table(df, t):
    done = df[(df["status"] == "done") & (df["type"] != "start")]
    first = df[df["status"] == "done"]["date"].min()
    out = []
    if done.empty:
        return out
    for key, g in done.groupby(done["date"].dt.to_period("M")):
        start = key.start_time
        end = key.end_time.normalize()
        covered = (min(end, t) - max(start, first)).days + 1
        mi, mo = float(g["money_in"].sum()), float(g["money_out"].sum())
        by_cat = g.groupby("cat")["money_out"].sum()
        fixed = float(by_cat[[c for c in by_cat.index if c in FIXED_COSTS]].sum())
        current = key == t.to_period("M") and t < end
        out.append({"month": str(key), "money_in": mi, "money_out": mo, "kept": mi - mo,
                    "kept_pct": (mi - mo) / mi * 100 if mi else None,
                    "fixed": fixed, "fixed_pct": fixed / mi * 100 if mi else None,
                    "out_by_cat": {k: float(v) for k, v in by_cat.items() if v > 0},
                    "days": covered, "partial": covered < 20 and not current, "not_finished": bool(current)})
    return out


def _full(months):
    return [m for m in months if not m["partial"] and not m["not_finished"]]


def _key(s):
    return re.sub(r"[0-9]+", "", normalize(s)).strip()


def repeating_bills(df, t):
    """F5 part 1: done bills grouped by name, 2+ payments -> repeating."""
    bills = df[(df["status"] == "done") & df["type"].isin(["bill", "customer"])].copy()
    planned = df[(df["status"] == "planned") & df["type"].isin(["bill", "customer"])].copy()
    key = _key
    bills["key"] = bills["what"].map(key)
    planned["key"] = planned["what"].map(key)
    out = []
    for (k, kind), g in bills.groupby(["key", "type"]):
        if len(g) < 2:
            continue
        g = g.sort_values("date")
        gaps = g["date"].diff().dt.days.dropna()
        interval = int(np.median(gaps))
        if interval < 5:
            continue
        label = next((lab for lab, c in (("month", 30), ("3months", 91), ("6months", 182), ("year", 365), ("week", 7), ("2weeks", 14))
                      if abs(interval - c) <= max(3, c * 0.12)), "days")
        last = g.iloc[-1]
        amount = float(abs(last["money_in"] - last["money_out"]))
        nxt, dates = last["date"], []
        horizon = t + pd.Timedelta(days=366)
        while True:
            nxt = nxt + pd.Timedelta(days=interval)
            if nxt > horizon:
                break
            if nxt > t:
                dates.append(nxt)
        pdates = list(planned[(planned["key"] == k) & (planned["type"] == kind)]["due_date"])
        free = [d for d in dates if not any(abs((d - p).days) <= max(3, interval // 2) for p in pdates)]
        out.append({"key": k, "kind": kind, "what": last["what"], "cat": last["cat"], "interval": interval, "label": label,
                    "amount": amount, "n": int(len(g)), "last": last["date"].date().isoformat(),
                    "next": [d.date().isoformat() for d in free]})
    return sorted(out, key=lambda r: -r["amount"])


def month_plan(df, t, cash, months, repeating, n_months=12, rent_monthly=None):
    """F5 part 2: end-of-month cash for the next months. Much less precise than the 30-day forecast."""
    daily = df[(df["status"] == "done") & (df["type"] == "daily")]
    net = (daily["money_in"] - daily["money_out"]).groupby(daily["date"]).sum()
    last28 = net.reindex(pd.date_range(t - pd.Timedelta(days=27), t), fill_value=0)
    per_day = float(last28.mean()) if len(net) else 0.0
    full = _full(months)
    by_month = {m["month"]: m for m in months}
    long_hist = len(full) >= 12
    planned = df[(df["status"] == "planned") & df["type"].isin(["bill", "customer"])]
    if rent_monthly:   # the rent is replaced by monthly payments: drop its planned lines too
        planned = planned[planned["what"].map(_key) != rent_monthly["key"]]
    events = [(p["due_date"], float(p["money_in"] - p["money_out"])) for _, p in planned.iterrows()]
    for r in repeating:
        if rent_monthly and r["key"] == rent_monthly["key"]:
            continue
        sign = 1 if r["kind"] == "customer" else -1
        events += [(pd.Timestamp(d), sign * r["amount"]) for d in r["next"]]
    if rent_monthly:
        d = pd.Timestamp(rent_monthly["first"])
        while d <= t + pd.Timedelta(days=400):
            events.append((d, -rent_monthly["amount"]))
            d = d + pd.DateOffset(months=1)
    # daily net per calendar month (for seasons)
    dnet = net.groupby(net.index.to_period("M")).mean() if len(net) else pd.Series(dtype=float)
    kept = [m["kept"] for m in full]
    spread = (np.percentile(kept, 90) - np.percentile(kept, 10)) / 2 if len(kept) >= 6 else None
    rows, bal = [], cash
    cur = t.to_period("M")
    for i in range(n_months + 1):
        per = cur + i
        start, end = per.start_time, per.end_time.normalize()
        days = (end - max(start, t)).days if i == 0 else calendar.monthrange(per.year, per.month)[1]
        if days <= 0 and i == 0:
            continue
        rate, season = per_day, False
        if long_hist:
            ly = per - 12
            last3 = [cur - k for k in range(1, 4)]
            ly3 = [p - 12 for p in last3]
            if ly in dnet.index and all(p in dnet.index for p in last3 + ly3):
                base = float(np.mean([dnet[p] for p in ly3]))
                ratio = float(np.mean([dnet[p] for p in last3])) / base if base else 1.0
                rate, season = float(dnet[ly]) * ratio, True
        everyday = rate * days
        lo = max(start, t + pd.Timedelta(days=1))
        known = sum(a for d, a in events if lo <= d <= end)
        bills = sum(-a for d, a in events if lo <= d <= end and a < 0)
        money_in = sum(a for d, a in events if lo <= d <= end and a > 0)
        bal = bal + everyday + known
        rows.append({"month": str(per), "everyday": round(everyday, 0), "bills": round(bills, 0),
                     "money_expected": round(money_in, 0), "end_cash": round(bal, 0), "season": season,
                     "low": round(bal - spread, 0) if spread is not None else None,
                     "high": round(bal + spread, 0) if spread is not None else None})
    return {"rows": rows[:n_months], "per_day": round(per_day, 0), "range": spread is not None,
            "seasons": long_hist}


def long_term_review(table, cushion=None, n_months=12):
    df = add_categories(prepare(table))
    t = today_of(df)
    done = df[df["status"] == "done"]
    cash = float(done["money_in"].sum() - done["money_out"].sum())
    months = months_table(df, t)
    full = _full(months)
    opening = float(done[done["type"] == "start"]["money_in"].sum() - done[done["type"] == "start"]["money_out"].sum())
    check = {"opening": opening, "sum_kept": float(sum(m["kept"] for m in months)), "cash": cash}
    last, prev = (full[-1] if full else None), (full[-2] if len(full) >= 2 else None)
    by_key = {m["month"]: m for m in months}
    last_year = None
    if last and len(full) >= 12:
        y, mth = map(int, last["month"].split("-"))
        last_year = by_key.get(f"{y - 1:04d}-{mth:02d}")
    growth = []
    if last and prev:
        cats = set(last["out_by_cat"]) | set(prev["out_by_cat"])
        for c in cats:
            x, y = prev["out_by_cat"].get(c, 0.0), last["out_by_cat"].get(c, 0.0)
            if y > x:
                growth.append({"cat": c, "before": x, "after": y, "change_pct": (y - x) / x * 100 if x else None})
        growth = sorted(growth, key=lambda g: -(g["after"] - g["before"]))[:2]

    repeating = repeating_bills(df, t)
    plan = month_plan(df, t, cash, months, repeating, n_months)
    rent = None
    rr = next((r for r in repeating if r["kind"] == "bill" and r["cat"] == "rent" and 150 <= r["interval"] <= 210), None)
    if rr:
        planned_rent = df[(df["status"] == "planned") & (df["type"] == "bill") & (df["what"].map(_key) == rr["key"])]
        firsts = [d for d in list(planned_rent["due_date"]) + [pd.Timestamp(x) for x in rr["next"]] if d > t]
        rr = rr if firsts else None
    if rr:
        alt = month_plan(df, t, cash, months, repeating, n_months,
                         rent_monthly={"key": rr["key"], "amount": rr["amount"] / 6, "first": min(firsts)})
        low_a = min(r["end_cash"] for r in plan["rows"]); low_b = min(r["end_cash"] for r in alt["rows"])
        rent = {"what": rr["what"], "amount": rr["amount"], "monthly": round(rr["amount"] / 6, 0),
                "diff": round(low_b - low_a, 0), "low_now": low_a, "low_monthly": low_b,
                "pct": round(rr["amount"] / 6 / last["money_in"] * 100, 1) if last and last["money_in"] else None,
                "plan_monthly": alt["rows"]}

    # F4 rules
    advice = []
    if last and prev and last["kept_pct"] is not None and prev["kept_pct"] is not None \
            and last["kept_pct"] <= prev["kept_pct"] - R1_POINTS:
        g = growth[0] if growth else None
        advice.append({"rule": "R1", "month": last["month"], "pct": last["kept_pct"], "prev_month": prev["month"],
                       "pct_prev": prev["kept_pct"], "cat": g["cat"] if g else None,
                       "x": (g["after"] - g["before"]) if g else 0})
    if last and prev:
        s0, s1 = prev["out_by_cat"].get("suppliers", 0), last["out_by_cat"].get("suppliers", 0)
        v0 = sum(df[(df["status"] == "done") & (df["cat"] == "sales") & (df["date"].dt.to_period("M").astype(str) == prev["month"])]["money_in"])
        v1 = sum(df[(df["status"] == "done") & (df["cat"] == "sales") & (df["date"].dt.to_period("M").astype(str) == last["month"])]["money_in"])
        if s0 and v0:
            sg, vg = (s1 - s0) / s0, (v1 - v0) / v0
            if sg >= R2_GROWTH and vg < sg:
                advice.append({"rule": "R2", "s": sg * 100, "v": vg * 100})
    late = df[(df["status"] == "planned") & (df["type"] == "customer") & (df["due_date"] < t)]
    if len(late) and cushion is not None:
        base = run_forecast(df, cushion, with_help=False)
        tomorrow = t + pd.Timedelta(days=1)
        new = run_forecast(df, cushion, remove=set(late["id"]),
                           extras=[(tomorrow, float(r["money_in"] - r["money_out"])) for _, r in late.iterrows()],
                           with_help=False)
        advice.append({"rule": "R3", "total": float((late["money_in"] - late["money_out"]).sum()), "n": int(len(late)),
                       "worst_day": base["lowest"]["date"], "days_back": base["days_under"] - new["days_under"]})
    paid_c = df[(df["status"] == "done") & (df["type"] == "customer") & df["due_date"].notna()]
    for name, g in paid_c.groupby("what"):
        delays = (g["date"] - g["due_date"]).dt.days
        if len(g) >= R4_MIN_N and delays.mean() >= R4_DELAY:
            advice.append({"rule": "R4", "name": name, "d": round(float(delays.mean()), 0), "n": int(len(g))})
    if last and last["money_in"]:
        big = []
        for _, p in df[(df["status"] == "planned") & (df["type"] == "bill")].iterrows():
            big.append((p["due_date"], p["what"], float(p["money_out"])))
        for r in repeating:
            if r["kind"] == "bill":
                big += [(pd.Timestamp(d), r["what"], r["amount"]) for d in r["next"]]
        big = [b for b in big if t < b[0] <= t + pd.Timedelta(days=60) and b[2] >= R5_SHARE * last["money_in"]]
        seen = set()
        for d, name, amount in sorted(big):
            if name in seen:
                continue
            seen.add(name)
            weeks = max(1, (d - t).days // 7)
            advice.append({"rule": "R5", "name": name, "amount": amount, "date": d.date().isoformat(),
                           "per_week": round(amount / weeks, 0), "weeks": weeks})
    if last and last["fixed_pct"] is not None and last["fixed_pct"] >= R6_FIXED * 100:
        advice.append({"rule": "R6", "pct": last["fixed_pct"]})

    return {"today": t.date().isoformat(), "cash": cash, "months": months, "last_full": last, "prev_full": prev,
            "last_year": last_year, "growth": growth, "check": check, "advice": advice[:5],
            "repeating": repeating, "plan": plan, "rent": rent, "history_months": len(full),
            "thresholds": {"R1": R1_POINTS, "R2": R2_GROWTH * 100, "R4_n": R4_MIN_N, "R4_d": R4_DELAY,
                           "R5": R5_SHARE * 100, "R6": R6_FIXED * 100}}
