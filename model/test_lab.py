"""Step 5 - how reliable, on the shop's OWN file.

Pretend "today" was a past day, run the exam-tested forecast_v3 with only what was known that day,
and compare with what really happened. Same rules as the official exam (frozen_model.known_at / real_cash).
The simple guess = repeat last week's daily money, put each bill on its paper date.
"""
import numpy as np
import pandas as pd

from .frozen_model import forecast_v3, known_at, real_cash
from .forecast import prepare
from .settings import H, MAIN, SEED


def simple_guess(df, t):
    cash, daily, paid, plan, lost = known_at(df, t)
    net = daily.reindex(pd.date_range(t - pd.Timedelta(days=6), t), fill_value=0).values
    ev = np.zeros(H)
    for _, p in plan.iterrows():
        j = max((p["due_date"] - t).days, 1) - 1
        if j < H:
            ev[j] += p["money_in"] - p["money_out"]
    return cash + np.cumsum(np.resize(net, H) + ev)


def _scores(warn, real_bad):
    caught = int((warn & real_bad).sum()); missed = int((~warn & real_bad).sum())
    false = int((warn & ~real_bad).sum()); calm = int((~warn & ~real_bad).sum())
    prec = caught / (caught + false) if caught + false else None
    rec = caught / (caught + missed) if caught + missed else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    acc = (caught + calm) / max(1, caught + missed + false + calm)
    return {"caught": caught, "missed": missed, "false": false, "calm_right": calm,
            "precision": prec, "recall": rec, "f1": f1, "accuracy": acc}


def shop_backtest(table, cushion, max_origins=8, seed=SEED):
    df = prepare(table)
    done = df[df["status"] == "done"]
    last = done["date"].max()
    first_daily = done[done["type"] == "daily"]["date"].min()
    if pd.isna(first_daily):
        return None
    origins = []
    t = last - pd.Timedelta(days=H)
    while t - first_daily >= pd.Timedelta(days=27) and len(origins) < max_origins:
        origins.append(t)
        t -= pd.Timedelta(days=7)
    if not origins:
        return None
    rows, ours7, ours30, sim7, sim30, inside = [], [], [], [], [], []
    warn_all, sw_all, bad_all = [], [], []
    for t in sorted(origins):
        p10, p50, p90, risk = forecast_v3(df, t, cushion, np.random.default_rng(seed))
        real = real_cash(df, t)
        sg = simple_guess(df, t)
        ours7.append(abs(p50[6] - real[6])); ours30.append(abs(p50[-1] - real[-1]))
        sim7.append(abs(sg[6] - real[6])); sim30.append(abs(sg[-1] - real[-1]))
        inside.append(((real >= p10) & (real <= p90)).mean())
        warn_all.append(risk >= MAIN); sw_all.append(sg < cushion); bad_all.append(real < cushion)
        rows.append({"today": t.date().isoformat(),
                     "dates": [(t + pd.Timedelta(days=j + 1)).date().isoformat() for j in range(H)],
                     "real": [round(float(x), 0) for x in real], "expected": [round(float(x), 0) for x in p50],
                     "bad": [round(float(x), 0) for x in p10], "good": [round(float(x), 0) for x in p90],
                     "simple": [round(float(x), 0) for x in sg]})
    warn, sw, bad = np.concatenate(warn_all), np.concatenate(sw_all), np.concatenate(bad_all)
    m = lambda a: round(float(np.mean(a)), 0)  # noqa: E731
    return {"origins": len(origins), "days_checked": int(len(bad)),
            "gap7": m(ours7), "gap30": m(ours30), "simple_gap7": m(sim7), "simple_gap30": m(sim30),
            "inside": round(float(np.mean(inside)), 3), "danger_days": int(bad.sum()),
            "ours": _scores(warn, bad), "simple": _scores(sw, bad), "runs": rows}


def lab_dates(table):
    """Dates the jury can pick as "today": at least 28 days of history before, at least 7 days known after."""
    df = prepare(table)
    done = df[df["status"] == "done"]
    first_daily = done[done["type"] == "daily"]["date"].min()
    last = done["date"].max()
    if pd.isna(first_daily):
        return []
    start, end = first_daily + pd.Timedelta(days=27), last - pd.Timedelta(days=7)
    if end < start:
        return []
    return [d.date().isoformat() for d in pd.date_range(start, end)]


def test_at(table, t, cushion, seed=SEED):
    """Test lab: hide everything after t, forecast with forecast_v3, then reveal what really happened."""
    df = prepare(table)
    t = pd.Timestamp(t)
    last = df[df["status"] == "done"]["date"].max()
    known_days = int(min(H, (last - t).days))
    p10, p50, p90, risk = forecast_v3(df, t, cushion, np.random.default_rng(seed))
    real = real_cash(df, t)[:known_days]
    sg = simple_guess(df, t)
    k = known_days
    warn = risk[:k] >= MAIN
    real_bad = real < cushion
    verdict = ["caught" if w and b else "missed" if b else "false" if w else "calm" for w, b in zip(warn, real_bad)]
    cash = known_at(df, t)[0]
    gap = lambda a, j: round(float(abs(a[j] - real[j])), 0) if j < k else None  # noqa: E731
    return {"today": t.date().isoformat(), "cash": float(cash), "cushion": float(cushion), "known_days": k,
            "dates": [(t + pd.Timedelta(days=j + 1)).date().isoformat() for j in range(H)],
            "expected": [round(float(x), 0) for x in p50], "bad": [round(float(x), 0) for x in p10],
            "good": [round(float(x), 0) for x in p90], "chance": [round(float(x), 3) for x in risk],
            "simple": [round(float(x), 0) for x in sg], "real": [round(float(x), 0) for x in real],
            "verdict": verdict, "inside": round(float(((real >= p10[:k]) & (real <= p90[:k])).mean()), 3) if k else None,
            "gap7": gap(p50, 6), "gap30": gap(p50, H - 1), "simple_gap7": gap(sg, 6), "simple_gap30": gap(sg, H - 1),
            "mean_gap": round(float(np.mean(np.abs(p50[:k] - real))), 0) if k else None,
            "simple_mean_gap": round(float(np.mean(np.abs(sg[:k] - real))), 0) if k else None,
            "ours": _scores(warn, real_bad), "simple_scores": _scores(sg[:k] < cushion, real_bad)}


def truth_check(table_until, table_full, cushion, seed=SEED):
    """For example shops that come with what really happened after 'today'."""
    df_u = prepare(table_until)
    t = df_u[df_u["status"] == "done"]["date"].max()
    full = prepare(table_full)
    p10, p50, p90, risk = forecast_v3(df_u, t, cushion, np.random.default_rng(seed))
    real = real_cash(full, t)
    ok = ~np.isnan(real)
    real_bad = real < cushion
    return {"today": t.date().isoformat(),
            "dates": [(t + pd.Timedelta(days=j + 1)).date().isoformat() for j in range(H)],
            "real": [None if np.isnan(x) else round(float(x), 0) for x in real],
            "expected": [round(float(x), 0) for x in p50], "bad": [round(float(x), 0) for x in p10],
            "good": [round(float(x), 0) for x in p90],
            "inside": round(float(((real >= p10) & (real <= p90))[ok].mean()), 3) if ok.any() else None,
            "gap7": round(float(abs(p50[6] - real[6])), 0) if ok[6] else None,
            "gap30": round(float(abs(p50[-1] - real[-1])), 0) if ok[-1] else None,
            "scores": _scores((risk >= MAIN)[ok], real_bad[ok])}
