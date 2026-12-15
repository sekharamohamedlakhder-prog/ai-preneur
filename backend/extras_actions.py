"""Extra features, added on top of the main model (the code is in extras/).
Kept apart from actions.py on purpose: the main product is the 30-day forecast.
Used by pages.py and api.py."""
from datetime import date, timedelta

from extras.long_term import long_term_review
from extras.what_if import big_purchase, chase_and_ask, compare, move_payment
from model import sentences as S
from model.settings import H

from .actions import UserError, _amount, _day
from .forecast_cache import get_forecast, shop_table


def late_payment(shop, line_id, days=0, never=False, lang="en"):
    """What if this payment comes `days` late after its due date, or never?"""
    fc = get_forecast(shop)
    p = next((x for x in fc["planned"] if str(x["id"]) == str(line_id)), None)
    if not p:
        raise UserError("This line does not exist.")
    new_date = None if never else date.fromisoformat(p["due"]) + timedelta(days=int(days))
    after = move_payment(shop_table(shop), shop.cushion, p["id"], new_date)
    c = compare(fc, after)
    M = lambda x: S.money(x, shop.currency)  # noqa: E731
    kw = dict(low=M(c["lowest_after"]), lowday=S.day(c["lowest_after_date"], lang), before=M(c["lowest_before"]),
              after_n=c["days_under_after"], before_n=c["days_under_before"])
    sentence = S.tr("whatif_never", lang, **kw) if never else S.tr("whatif_on", lang, day=S.day(new_date, lang), **kw)
    past = S.tr("whatif_past", lang, d=", ".join(str(x) for x in p["past_delays"])) if p["past_delays"] else ""
    return {"line": p, "sentence": sentence, "past": past, "compare": c, "alt": after["expected"],
            "status_key": after["status"], "status": S.tr("status_" + after["status"], lang),
            "lowest_before": M(c["lowest_before"]), "lowest_after": M(c["lowest_after"])}


def late_choices(fc):
    out = [p for p in fc["planned"] if not p["lost"]]
    return sorted(out, key=lambda p: (p["amount"] < 0, p["due"]))


def who_to_chase(shop, lang="en"):
    fc = get_forecast(shop)
    ca = chase_and_ask(shop_table(shop), shop.cushion, base=fc)
    M = lambda x: S.money(x, shop.currency)  # noqa: E731
    chase = [dict(c, text=S.tr("chase", lang, what=c["what"], amount=M(c["amount"]), day=S.day(c["by"], lang),
                               l0=M(c["lowest_before"]), l1=M(c["lowest_after"])),
                  late=S.tr("chase_late", lang, n=c["usually_late"]) if c["usually_late"] else "")
             for c in ca["chase"]]
    ask = [dict(a, text=S.tr("ask", lang, what=a["what"], new=S.day(a["new_date"], lang), old=S.day(a["old_date"], lang),
                             l0=M(a["lowest_before"]), l1=M(a["lowest_after"])))
           for a in ca["ask"]]
    return {"chase": chase, "ask": ask}


def safe_to_spend(shop, amount=None, when=None, lang="en"):
    fc = get_forecast(shop)
    M = lambda x: S.money(x, shop.currency)  # noqa: E731
    if fc["safe_to_spend"] > 0:
        text = S.tr("safe_yes", lang, safe=M(fc["safe_to_spend"]), cushion=M(shop.cushion))
    else:
        text = S.tr("safe_no", lang, day=S.day(fc["lowest"]["date"], lang), low=M(fc["lowest"]["expected"]))
    out = {"safe_to_spend": fc["safe_to_spend"], "text": text, "test": None}
    if amount not in (None, "") and when not in (None, ""):
        amount, when = _amount(amount), _day(when)
        after = big_purchase(shop_table(shop), shop.cushion, amount, when)
        out["test"] = {"amount": amount, "date": when.isoformat(), "after": after, "alt": after["expected"],
                       "text": S.tr("purchase", lang, amount=M(amount), day=S.day(when, lang),
                                    l1=M(after["lowest"]["expected"]), l0=M(fc["lowest"]["expected"]),
                                    d1=after["days_under"], d0=fc["days_under"],
                                    status=S.tr("status_" + after["status"], lang))}
    t0 = date.fromisoformat(fc["today"])
    out["first_day"], out["last_day"] = (t0 + timedelta(days=1)).isoformat(), (t0 + timedelta(days=H)).isoformat()
    return out


def long_term(shop, lang="en"):
    rv = long_term_review(shop_table(shop), shop.cushion)
    M = lambda x: S.money(x, shop.currency)  # noqa: E731
    last = rv["last_full"]
    out = {"months": list(reversed(rv["months"])), "last_year": rv["last_year"], "history_months": rv["history_months"],
           "check": rv["check"], "repeating": rv["repeating"], "last_full": rv["last_full"],
           "prev_full": rv["prev_full"], "thresholds": rv["thresholds"]}
    out["kept_line"] = S.tr("kept_line", lang, month=S.month(last["month"], lang), kept=M(last["kept"]),
                            money_in=M(last["money_in"]), pct=round(last["kept_pct"] or 0)) if last else ""
    out["advice"] = [{"rule": a["rule"], "text": S.advice_sentence(a, lang, shop.currency)} for a in rv["advice"]]
    out["cats"] = []
    if last:
        prev = rv["prev_full"]["out_by_cat"] if rv["prev_full"] else {}
        keys = sorted(set(last["out_by_cat"]) | set(prev), key=lambda k: -last["out_by_cat"].get(k, 0))
        mx = max([last["out_by_cat"].get(k, 0) for k in keys] + [prev.get(k, 0) for k in keys] + [1])
        out["cats"] = [{"cat": k, "now": last["out_by_cat"].get(k, 0), "before": prev.get(k, 0),
                        "w_now": last["out_by_cat"].get(k, 0) / mx * 100, "w_before": prev.get(k, 0) / mx * 100}
                       for k in keys]
    out["rent"] = None
    if rv["rent"]:
        r = rv["rent"]
        out["rent"] = S.tr("rent_box", lang, monthly=M(r["monthly"]), amount=M(r["amount"]), diff=M(r["diff"]),
                           pct=r["pct"] if r["pct"] is not None else "-")
    out["plan"] = {"months": [S.month(r["month"], lang) for r in rv["plan"]["rows"]],
                   "rows": rv["plan"]["rows"], "range": rv["plan"].get("range"),
                   "end": [r["end_cash"] for r in rv["plan"]["rows"]],
                   "low": [r["low"] for r in rv["plan"]["rows"]], "high": [r["high"] for r in rv["plan"]["rows"]],
                   "alt": [r["end_cash"] for r in rv["rent"]["plan_monthly"]] if rv["rent"] else None,
                   "cushion": shop.cushion}
    return out
