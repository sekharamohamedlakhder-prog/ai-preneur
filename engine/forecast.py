"""run_forecast: the exam-tested method (model_v3.forecast_v3) plus what the app needs to show it.

`simulate` follows forecast_v3 step by step and draws the random numbers in the same order,
so with the same seed it gives exactly the same bad case / expected / good case / chance
(checked by engine_tests/test_equivalence.py). It only adds:
  - it returns the 1,000 futures themselves (needed for the what-if tests),
  - `remove` / `extras`: take one payment out, or put a payment on a fixed date (late-payment
    test, who to chase, big purchase test). The random draws are still made, so every other
    payment and every normal day stays exactly the same in all 1,000 futures,
  - guards for a file with less than 28 days of history (method = "short").
"""
from datetime import timedelta

import numpy as np
import pandas as pd

from .model_v3 import known_at, is_payday
from .settings import H, N, K_NEAR, K_FAR, WATCH, DANGER, MIN_OWN, NEVER, SEED

COLUMNS = ["date", "what", "money_in", "money_out", "type", "due_date", "status"]


# ---------------------------------------------------------------- input table
def prepare(table):
    """Clean a 7-column table (extra columns such as id / category are kept)."""
    df = table.copy()
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError("missing columns: " + ", ".join(missing))
    df["date"] = pd.to_datetime(df["date"])
    df["due_date"] = pd.to_datetime(df["due_date"])
    for c in ("money_in", "money_out"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0).astype(float)
    df["what"] = df["what"].fillna("(no name)").astype(str)
    df["type"] = df["type"].fillna("daily").astype(str).str.strip().str.lower()
    df["status"] = df["status"].fillna("done").astype(str).str.strip().str.lower()
    if "id" not in df.columns:
        df["id"] = range(len(df))
    # a planned bill / customer line without a due date is due on its date
    nodue = df["type"].isin(["bill", "customer"]) & df["due_date"].isna()
    df.loc[nodue, "due_date"] = df.loc[nodue, "date"]
    return df.reset_index(drop=True)


def today_of(df):
    done = df[df["status"] == "done"]
    if done.empty:
        raise ValueError("no line with status done: the assistant needs the past to learn from")
    return done["date"].max()


def lower_median(values):
    s = sorted(values)
    return s[(len(s) - 1) // 2]


# ---------------------------------------------------------------- 1,000 futures
def simulate(df, t, cushion, seed=SEED, remove=(), extras=(),
             k_near=K_NEAR, k_far=K_FAR, min_own=MIN_OWN):
    rng = np.random.default_rng(seed)
    cash, daily, paid, plan, lost = known_at(df, t)

    # 1) a normal day (same as forecast_v3; with 28 days of history the guards change nothing)
    last28 = pd.date_range(t - pd.Timedelta(days=27), t)
    if len(daily):
        net = daily.reindex(pd.date_range(min(daily.index.min(), t), t), fill_value=0)
    else:
        net = pd.Series(dtype=float)
    known = [d for d in last28 if d in net.index]
    wd = {}
    for w in range(7):
        days = [d for d in known if d.weekday() == w and not is_payday(d)] or [d for d in known if d.weekday() == w]
        v = net.reindex(days).mean() if days else 0.0
        wd[w] = 0.0 if pd.isna(v) else float(v)
    pays = [net[d] - wd[d.weekday()] for d in net.index[-56:] if is_payday(d)]
    extra = float(np.mean(pays)) if len(pays) >= 4 else 0.0
    fit = lambda d: wd[d.weekday()] + (extra if is_payday(d) else 0.0)  # noqa: E731
    err = np.array([net[d] - fit(d) for d in known], dtype=float)
    if len(err) < 7:
        err = np.resize(err, 7) if len(err) else np.zeros(7)
    future = pd.date_range(t + pd.Timedelta(days=1), periods=H)
    every = np.array([fit(d) for d in future])

    # 2) usual delays by name and by type (999 = never paid)
    hist, hist_type = {}, {}
    for _, p in paid.iterrows():
        dl = (p["date"] - p["due_date"]).days
        hist.setdefault(p["what"], []).append(dl)
        hist_type.setdefault(p["type"], []).append(dl)
    for _, p in lost.iterrows():
        hist.setdefault(p["what"], []).append(NEVER)
        hist_type.setdefault(p["type"], []).append(NEVER)

    # 3) 1,000 futures
    remove = set(remove)
    ev = np.zeros((N, H))
    rows = np.arange(N)
    for _, p in plan.iterrows():
        amount = p["money_in"] - p["money_out"]
        own = hist.get(p["what"], [])
        pool = own if len(own) >= min_own else own + hist_type.get(p["type"], [])
        delays = rng.choice(np.array(pool or [0]), N)          # drawn even if removed: same random stream
        if p["id"] in remove:
            continue
        ok = delays < NEVER
        j = np.maximum((p["due_date"] - t).days + delays, 1) - 1  # already late -> tomorrow
        ok &= j < H
        np.add.at(ev, (rows[ok], j[ok]), amount)
    for when, amount in extras:
        if when is None:
            continue
        j = max((pd.Timestamp(when) - t).days, 1) - 1
        if j < H:
            ev[:, j] += amount
    starts = rng.integers(0, len(err) - 6, (N, (H + 6) // 7))
    blocks = np.stack([np.concatenate([err[s:s + 7] for s in row])[:H] for row in starts])
    width = np.where(np.arange(H) < 14, k_near, k_far)
    paths = cash + np.cumsum(every + width * blocks + ev, axis=1)

    info = dict(cash=float(cash), wd=wd, extra=extra, every=every, hist=hist, hist_type=hist_type,
                plan=plan, lost=lost, full_history=len(known) == 28)
    return paths, info


def read_paths(paths, cushion):
    p10, p50, p90 = np.percentile(paths, [10, 50, 90], axis=0)
    return p10, p50, p90, (paths < cushion).mean(axis=0)


# ---------------------------------------------------------------- planned payments, for display
def describe_plan(df, t, info):
    """Every planned bill / customer line with its usual delay and expected date."""
    hist, hist_type = info["hist"], info["hist_type"]
    lost_ids = set(info["lost"]["id"]) if len(info["lost"]) else set()
    sim_ids = set(info["plan"]["id"]) if len(info["plan"]) else set()
    later = df[df["type"].isin(["bill", "customer"]) & (df["status"] == "planned")]
    out = []
    for _, p in later.sort_values(["due_date", "what"]).iterrows():
        own = hist.get(p["what"], [])
        pool = own if len(own) >= MIN_OWN else own + hist_type.get(p["type"], [])
        if len(own) >= MIN_OWN:
            source = "own"
        elif hist_type.get(p["type"]):
            source = "type"
        elif own:
            source = "own"
        else:
            source = "none"
        usual = lower_median(pool) if pool else 0
        never_share = (sum(1 for x in pool if x >= NEVER) / len(pool)) if pool else 0.0
        if p["id"] in lost_ids:
            expected, usual_late = None, None
        elif usual >= NEVER:
            expected, usual_late = None, None
        else:
            e = p["due_date"] + pd.Timedelta(days=int(usual))
            if e <= t:
                e = t + pd.Timedelta(days=1)
            expected, usual_late = e, int(usual)
        out.append({
            "id": int(p["id"]) if str(p["id"]).lstrip("-").isdigit() else p["id"],
            "what": p["what"],
            "type": p["type"],
            "amount": float(p["money_in"] - p["money_out"]),
            "due": p["due_date"].date().isoformat(),
            "usually_late": usual_late,
            "expected_date": expected.date().isoformat() if expected is not None else None,
            "source": source,
            "past_delays": [int(x) for x in (own if own else pool)][:12],
            "n_own": len(own),
            "never_share": round(never_share, 3),
            "lost": p["id"] in lost_ids,
            "in_forecast": p["id"] in sim_ids,
            "late_now": bool(p["due_date"] <= t),
            "category": p.get("category") or "",
        })
    return out


# ---------------------------------------------------------------- the dictionary the web app reads
def summarize(df, t, cushion, paths, info, horizon=H):
    h = int(min(horizon, H))
    p10, p50, p90, risk = read_paths(paths, cushion)
    p10, p50, p90, risk = p10[:h], p50[:h], p90[:h], risk[:h]
    dates = [(t + pd.Timedelta(days=j + 1)) for j in range(h)]
    level = ["danger" if (p50[j] < cushion or risk[j] >= DANGER) else "watch" if risk[j] >= WATCH else "ok"
             for j in range(h)]
    li = int(np.argmin(p50))
    lb = int(np.argmin(p10))
    if p50.min() < cushion or (risk >= DANGER).any():
        status = "danger"
    elif p10.min() < cushion or (risk >= WATCH).any():
        status = "careful"
    else:
        status = "safe"
    planned = describe_plan(df, t, info)
    low_day = dates[li]
    reason = None
    cands = [p for p in planned if p["amount"] < 0 and p["expected_date"]
             and 0 <= (low_day - pd.Timestamp(p["expected_date"])).days <= 3]
    if cands:
        c = min(cands, key=lambda p: p["amount"])
        reason = {"what": c["what"], "amount": -c["amount"], "expected_date": c["expected_date"]}
    first_done = df[df["status"] == "done"]["date"].min()
    risky = [j for j in range(h) if level[j] != "ok"]
    events = []
    for p in planned:
        if p["expected_date"]:
            j = (pd.Timestamp(p["expected_date"]) - t).days - 1
            if 0 <= j < h:
                events.append({"day": j, "what": p["what"], "amount": p["amount"], "id": p["id"]})
    return {
        "today": t.date().isoformat(),
        "cushion": float(cushion),
        "horizon": h,
        "cash_tonight": round(info["cash"], 2),
        "dates": [d.date().isoformat() for d in dates],
        "expected": [round(float(x), 2) for x in p50],
        "bad": [round(float(x), 2) for x in p10],
        "good": [round(float(x), 2) for x in p90],
        "chance_below": [round(float(x), 4) for x in risk],
        "level": level,
        "status": status,
        "lowest": {"date": low_day.date().isoformat(), "index": li, "expected": round(float(p50[li]), 2),
                   "bad": round(float(p10.min()), 2), "bad_date": dates[lb].date().isoformat()},
        "missing": {"likely": round(max(0.0, cushion - float(p50.min())), 2),
                    "bad": round(max(0.0, cushion - float(p10.min())), 2)},
        "days_at_risk": len(risky),
        "days_under": int((p50 < cushion).sum()),
        "first_risk_day": dates[risky[0]].date().isoformat() if risky else None,
        "worst_chance": round(float(risk.max()), 4),
        "safe_to_spend": round(max(0.0, float(p10.min()) - cushion), 2),
        "reason": reason,
        "planned": planned,
        "events": events,
        "normal_day": {w: round(v, 2) for w, v in info["wd"].items()},
        "payday_extra": round(info["extra"], 2),
        "history_days": int((t - first_done).days + 1),
        "method": "full" if info["full_history"] else "short",
        "settings": {"N": N, "H": H, "K_NEAR": K_NEAR, "K_FAR": K_FAR, "WATCH": WATCH, "DANGER": DANGER,
                     "MIN_OWN": MIN_OWN},
    }


def run_forecast(table, cushion, horizon=H, seed=SEED, remove=(), extras=(), with_help=True):
    """The main call. table = DataFrame with the 7 columns (+ optional id, category)."""
    df = prepare(table)
    t = today_of(df)
    paths, info = simulate(df, t, cushion, seed=seed, remove=remove, extras=extras)
    res = summarize(df, t, cushion, paths, info, horizon)
    res["help"] = None
    if with_help and res["status"] != "safe" and not remove and not extras:
        res["help"] = _help_line(df, t, cushion, res, seed)
    return res


def _help_line(df, t, cushion, res, seed):
    """Biggest customer payment expected after the lowest day: what if it is paid the day before?"""
    low = pd.Timestamp(res["lowest"]["date"])
    cands = [p for p in res["planned"] if p["amount"] > 0 and p["in_forecast"]
             and (p["expected_date"] is None or pd.Timestamp(p["expected_date"]) > low)]
    if not cands:
        return None
    c = max(cands, key=lambda p: p["amount"])
    pay_on = max(low - pd.Timedelta(days=1), t + pd.Timedelta(days=1))
    paths, _ = simulate(df, t, cushion, seed=seed, remove={c["id"]}, extras=[(pay_on, c["amount"])])
    p50 = np.percentile(paths, 50, axis=0)[:res["horizon"]]
    return {"what": c["what"], "amount": c["amount"], "due": c["due"], "usually_late": c["usually_late"],
            "pay_before": low.date().isoformat(), "new_lowest": round(float(p50.min()), 2)}
