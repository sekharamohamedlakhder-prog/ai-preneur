"""Proof that the model works, for the jury.

test_lab(shop, day)    pick a past day: forecast with only what was known, then compare with reality
every_week(shop)       the same test on every past week of the shop's file
official_results()     the final exam numbers, recomputed live from evidence/replay_exam.csv
"""
import json

import pandas as pd
from django.conf import settings

from model.test_lab import lab_dates, shop_backtest, test_at

from .forecast_cache import shop_table

EVIDENCE = settings.BASE_DIR / "evidence"


def lab_days(shop):
    table = shop_table(shop)
    return lab_dates(table) if table is not None else []


def default_day(days):
    """A past day with the full 30 days known after it."""
    return days[-24] if len(days) >= 24 else days[0]


def test_lab(shop, day=None, cushion=None):
    days = lab_days(shop)
    if not days:
        return None
    day = day if day in days else default_day(days)
    return test_at(shop_table(shop), day, shop.cushion if cushion is None else float(cushion))


def every_week(shop, cushion=None):
    return shop_backtest(shop_table(shop), shop.cushion if cushion is None else float(cushion), max_origins=26)


_OFFICIAL = {}


def official_results():
    if _OFFICIAL:
        return _OFFICIAL
    res = json.loads((EVIDENCE / "results.json").read_text())
    rp = pd.read_csv(EVIDENCE / "replay_exam.csv")
    warn, bad = rp["chance_below"] >= 0.30, rp["real"] < rp["cushion"]
    caught, false = int((warn & bad).sum()), int((warn & ~bad).sum())
    missed, calm = int((~warn & bad).sum()), int((~warn & ~bad).sum())
    p, r = caught / (caught + false), caught / (caught + missed)
    live = {"caught": caught, "false": false, "missed": missed, "calm": calm, "precision": p, "recall": r,
            "f1": 2 * p * r / (p + r), "accuracy": (caught + calm) / len(rp), "days": len(rp),
            "shops": int(rp["shop"].nunique()), "forecasts": int(rp.groupby(["shop", "today"]).ngroups)}
    gaps = rp.assign(g=(rp["expected"] - rp["real"]).abs()).groupby("days_ahead")["g"].mean()
    inside = (rp["real"] >= rp["bad_case"]) & (rp["real"] <= rp["good_case"])
    calib = []
    bins = [0, 0.05, 0.25, 0.40, 0.60, 0.80, 0.95, 1.01]
    for lo, hi in zip(bins[:-1], bins[1:]):
        s = rp[(rp["chance_below"] >= lo) & (rp["chance_below"] < hi)]
        if len(s):
            calib.append({"lo": lo, "hi": min(hi, 1.0), "n": int(len(s)), "said": float(s["chance_below"].mean()),
                          "real": float((s["real"] < s["cushion"]).mean())})
    _OFFICIAL.update({"res": res, "live": live, "gaps": [round(float(x), 0) for x in gaps.values],
                      "inside": float(inside.mean()), "calib": calib,
                      "inside_by_day": [round(float(x), 3) for x in inside.groupby(rp["days_ahead"]).mean().values]})
    return _OFFICIAL
