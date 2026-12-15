import json
from datetime import date, timedelta
from functools import wraps
from pathlib import Path

import pandas as pd
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction as db_tx
from django.http import Http404, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from engine import texts
from engine.backtest import lab_dates, shop_backtest, test_at, truth_check
from engine.categories import CATEGORIES, guess_category
from engine.review import long_term_review
from engine.settings import H
from engine.forecast import run_forecast
from engine.whatif import big_purchase, chase_and_ask, compare, move_payment

from . import importer
from .models import ImportBatch, Membership, Shop, Transaction
from .services import export_csv, get_forecast, has_data, load_csv_file, load_table_into_shop, shop_table
from .words import word

BASE = settings.BASE_DIR
DEMO = BASE / "demo_data"

ALL_PAGES = {"owner", "details", "bills", "late", "chase", "today", "enter", "scan", "long", "spend", "reliable",
             "lab", "import", "settings", "export"}
ROLE_PAGES = {
    "owner": ALL_PAGES,
    "manager": ALL_PAGES - {"settings"},
    "helper": {"today", "enter"},
    "adviser": {"owner", "details", "bills", "late", "chase", "today", "long", "spend", "reliable", "lab", "export"},
}
CAN_WRITE = {"owner", "manager"}
NO_DATA_OK = {"import", "settings"}


def shop_page(page):
    def deco(fn):
        @login_required
        @wraps(fn)
        def inner(request, sid, *a, **kw):
            mem = Membership.objects.filter(user=request.user, shop_id=sid).select_related("shop").first()
            if not mem:
                raise Http404
            shop = mem.shop
            request.lang = request.chosen_lang or shop.language
            request.role = mem.role
            if page not in ROLE_PAGES[mem.role]:
                return redirect("today" if mem.role == "helper" else "owner", sid)
            if request.method == "POST" and mem.role not in CAN_WRITE and not (page == "enter" and mem.role == "helper"):
                return HttpResponseForbidden("Read only")
            if page not in NO_DATA_OK and not has_data(shop):
                if mem.role in CAN_WRITE:
                    messages.info(request, word("This shop has no data yet. Load a file to start.", request.lang))
                    return redirect("import", sid)
                return render(request, "shops/empty.html", {"shop": shop, "role": mem.role})
            return fn(request, shop, *a, **kw)
        return inner
    return deco


def ctx(request, shop, **kw):
    role = getattr(request, "role", None)
    c = {"shop": shop, "role": role, "can_write": role in CAN_WRITE, "page": kw.pop("page", ""),
         "allowed": ROLE_PAGES.get(role, set())}
    c.update(kw)
    return c


def _lang(request):
    return getattr(request, "lang", "en")


def _f(x, default=None):
    try:
        return float(str(x).replace(",", "").replace(" ", ""))
    except (TypeError, ValueError):
        return default


def _date(s, default=None):
    try:
        return date.fromisoformat(str(s))
    except (TypeError, ValueError):
        return default


# ================================================================ accounts and shops
def home(request):
    if not request.user.is_authenticated:
        return redirect("login")
    mems = list(Membership.objects.filter(user=request.user).select_related("shop"))
    roles = {m.role for m in mems}
    if mems and roles == {"helper"}:
        return redirect("today", mems[0].shop_id)
    if mems and roles == {"adviser"}:
        return redirect("bank")
    return redirect("shops")


def signup(request):
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("shops")
    return render(request, "registration/signup.html", {"form": form})


@login_required
def shops(request):
    rows = []
    for m in Membership.objects.filter(user=request.user).select_related("shop").order_by("shop__name"):
        fc = None
        if has_data(m.shop):
            try:
                fc = get_forecast(m.shop)
            except Exception:
                fc = None
        rows.append({"m": m, "shop": m.shop, "fc": fc})
    has_bank = any(r["m"].role == "adviser" for r in rows)
    return render(request, "shops/shops.html", {"rows": rows, "has_bank": has_bank, "page": "shops"})


@login_required
def shop_new(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip() or "My shop"
        shop = Shop.objects.create(name=name[:120], city=request.POST.get("city", "")[:80],
                                   cushion=_f(request.POST.get("cushion"), 50000) or 0,
                                   language=request.POST.get("language", "en") if request.POST.get("language") in ("en", "fr", "ar") else "en")
        Membership.objects.create(user=request.user, shop=shop, role="owner")
        return redirect("import", shop.id)
    return render(request, "shops/shop_new.html", {"page": "shops"})


@login_required
@require_POST
def try_demo(request):
    shop = Shop.objects.create(name="Green Store (example)", city="Algiers", cushion=50000, is_example=True,
                               language=request.chosen_lang or "en")
    Membership.objects.create(user=request.user, shop=shop, role="owner")
    load_csv_file(shop, DEMO / "green_store_simple.csv", user=request.user)
    return redirect("owner", shop.id)


# ================================================================ owner
@shop_page("owner")
def owner(request, shop):
    lang = _lang(request)
    h = 7 if request.GET.get("h") == "7" else H
    fc = get_forecast(shop) if h == H else run_forecast(shop_table(shop), shop.cushion, horizon=h)
    s = texts.owner_sentences(fc, lang, shop.currency, shop.number_format, shop.name)
    advice = []
    try:
        rv = long_term_review(shop_table(shop), shop.cushion)
        advice = [{"rule": a["rule"], "text": texts.advice_sentence(a, lang, shop.currency, shop.number_format)}
                  for a in rv["advice"]][:3]
    except Exception:
        rv = None
    week = texts.week_items(fc)
    return render(request, "shops/owner.html", ctx(request, shop, page="owner", fc=fc, s=s, h=h, advice=advice,
                                                   week=week, review_month=rv["last_full"]["month"] if rv and rv["last_full"] else None))


@shop_page("details")
def details(request, shop):
    h = 7 if request.GET.get("h") == "7" else H
    fc = get_forecast(shop) if h == H else run_forecast(shop_table(shop), shop.cushion, horizon=h)
    by_day = {}
    for p in fc["planned"]:
        if p["expected_date"]:
            by_day.setdefault(p["expected_date"], []).append(p)
    days = [{"date": d, "expected": fc["expected"][j], "bad": fc["bad"][j], "good": fc["good"][j],
             "chance": fc["chance_below"][j], "level": fc["level"][j], "items": by_day.get(d, [])}
            for j, d in enumerate(fc["dates"])]
    wd = [{"name": texts.DAYS_FULL[_lang(request)][w], "v": fc["normal_day"][w] if w in fc["normal_day"] else fc["normal_day"][str(w)]}
          for w in range(7)]
    mx = max([abs(x["v"]) for x in wd] + [1])
    for x in wd:
        x["w"] = max(2, abs(x["v"]) / mx * 100)
    return render(request, "shops/details.html", ctx(request, shop, page="details", fc=fc, h=h, days=days, wd=wd,
                                                     chart=_chart(fc)))


def _chart(fc, alt=None, extra=None):
    d = {"dates": fc["dates"], "expected": fc["expected"], "bad": fc["bad"], "good": fc["good"],
         "cushion": fc["cushion"], "cash": fc["cash_tonight"], "events": fc["events"], "low": fc["lowest"]["index"],
         "level": fc["level"]}
    if alt:
        d["alt"] = alt["expected"][:len(fc["dates"])]
    if extra:
        d.update(extra)
    return d


# ================================================================ bills
@shop_page("bills")
def bills(request, shop):
    lang = _lang(request)
    if request.method == "POST":
        a = request.POST.get("action")
        if a == "add":
            amount = abs(_f(request.POST.get("amount"), 0) or 0)
            due = _date(request.POST.get("due"))
            what = request.POST.get("what", "").strip()
            if not (amount and due and what):
                messages.error(request, word("Please give a name, an amount and a due date.", lang))
            else:
                kind = request.POST.get("kind", "bill")
                Transaction.objects.create(shop=shop, date=due, what=what[:200], due_date=due, status="planned",
                                           type="customer" if kind == "customer" else "bill",
                                           money_in=amount if kind == "customer" else 0,
                                           money_out=0 if kind == "customer" else amount,
                                           category=request.POST.get("category", "") if request.POST.get("category") in CATEGORIES else "",
                                           created_by=request.user)
                messages.success(request, word("Added. The forecast is updated.", lang))
        elif a == "paid":
            t = get_object_or_404(Transaction, pk=request.POST.get("id"), shop=shop)
            t.status = "done"
            t.date = _date(request.POST.get("paid_on")) or t.due_date or t.date
            t.save()
            messages.success(request, word("Marked as paid. The forecast is updated.", lang))
        elif a == "delete":
            get_object_or_404(Transaction, pk=request.POST.get("id"), shop=shop).delete()
            messages.success(request, word("Deleted. The forecast is updated.", lang))
        elif a == "category":
            t = get_object_or_404(Transaction, pk=request.POST.get("id"), shop=shop)
            c = request.POST.get("category", "")
            t.category = c if c in CATEGORIES else ""
            t.save()
        elif a == "confirm":
            d = _date(request.POST.get("date"))
            amount = _f(request.POST.get("amount"), 0)
            if d and amount:
                Transaction.objects.create(shop=shop, date=d, due_date=d, what=request.POST.get("what", "")[:200],
                                           money_out=amount, type="bill", status="planned",
                                           category=request.POST.get("cat", ""), created_by=request.user)
                messages.success(request, word("Added. The forecast is updated.", lang))
        elif a == "ignore":
            shop.ignored_repeating = list(set(shop.ignored_repeating + [request.POST.get("key", "")]))
            shop.save(update_fields=["ignored_repeating"])
        return redirect("bills", shop.id)
    fc = get_forecast(shop)
    cats = {t.id: (t.category or guess_category(t.what, t.type, t.money_in, t.money_out))
            for t in Transaction.objects.filter(shop=shop, status="planned")}
    planned = []
    for p in fc["planned"]:
        p = dict(p)
        p["cat"] = cats.get(p["id"], "other")
        planned.append(p)
    planned.sort(key=lambda p: (p["expected_date"] or "9999", p["due"]))
    repeating = []
    try:
        rv = long_term_review(shop_table(shop))
        t0 = date.fromisoformat(fc["today"])
        for r in rv["repeating"]:
            if r["key"] in shop.ignored_repeating or r["kind"] != "bill":
                continue
            nxt = [d for d in r["next"] if (date.fromisoformat(d) - t0).days <= 60][:2]
            if nxt:
                repeating.append(dict(r, soon=nxt))
    except Exception:
        pass
    past = Transaction.objects.filter(shop=shop, status="done", type__in=["bill", "customer"]).order_by("-date")[:15]
    past_rows = [{"t": t, "late": (t.date - t.due_date).days if t.due_date else None} for t in past]
    return render(request, "shops/bills.html", ctx(request, shop, page="bills", fc=fc, planned=planned, repeating=repeating,
                                                   past=past_rows, categories=CATEGORIES))


@shop_page("bills")
def bill_edit(request, shop, tid):
    t = get_object_or_404(Transaction, pk=tid, shop=shop)
    if request.method == "POST":
        amount = abs(_f(request.POST.get("amount"), t.amount) or 0)
        t.what = request.POST.get("what", t.what)[:200]
        t.due_date = _date(request.POST.get("due"), t.due_date)
        if t.status == "planned":
            t.date = t.due_date or t.date
        if t.type == "customer":
            t.money_in, t.money_out = amount, 0
        else:
            t.money_in, t.money_out = 0, amount
        c = request.POST.get("category", "")
        t.category = c if c in CATEGORIES else ""
        t.save()
        messages.success(request, word("Saved. The forecast is updated.", _lang(request)))
        return redirect("bills", shop.id)
    cat = t.category or guess_category(t.what, t.type, t.money_in, t.money_out)
    return render(request, "shops/bill_edit.html", ctx(request, shop, page="bills", t=t, cat=cat, categories=CATEGORIES,
                                                       amount=abs(t.amount)))


# ================================================================ what if
def _late_result(shop, fc, row_id, days, never, lang):
    p = next((x for x in fc["planned"] if x["id"] == row_id), None)
    if not p:
        return None
    new_date = None if never else (date.fromisoformat(p["due"]) + timedelta(days=days))
    after = move_payment(shop_table(shop), shop.cushion, row_id, new_date)
    c = compare(fc, after)
    M = lambda x: texts.money(x, shop.currency, shop.number_format)  # noqa: E731
    kw = dict(what=p["what"], low=M(c["lowest_after"]), lowday=texts.day(c["lowest_after_date"], lang),
              before=M(c["lowest_before"]), after_n=c["days_under_after"], before_n=c["days_under_before"])
    sentence = texts.tr("whatif_never", lang, **kw) if never else texts.tr("whatif_on", lang, day=texts.day(new_date, lang), **kw)
    past = texts.tr("whatif_past", lang, d=", ".join(str(x) for x in p["past_delays"])) if p["past_delays"] else ""
    return {"sentence": sentence, "past": past, "compare": c, "after": after, "p": p,
            "status_after": texts.tr("status_" + after["status"], lang)}


@shop_page("late")
def late(request, shop):
    lang = _lang(request)
    fc = get_forecast(shop)
    choices = [p for p in fc["planned"] if not p["lost"]]
    choices.sort(key=lambda p: (p["amount"] < 0, p["due"]))
    row = request.GET.get("row")
    days = int(_f(request.GET.get("days"), 0) or 0)
    never = request.GET.get("never") == "1"
    res = None
    if row:
        try:
            res = _late_result(shop, fc, int(row), days, never, lang)
        except (ValueError, TypeError):
            res = None
    if request.GET.get("format") == "json":
        if not res:
            return JsonResponse({"ok": False})
        return JsonResponse({"ok": True, "sentence": res["sentence"], "past": res["past"], "compare": res["compare"],
                             "alt": res["after"]["expected"], "status": res["status_after"],
                             "status_key": res["after"]["status"],
                             "lowest_after": texts.money(res["compare"]["lowest_after"], shop.currency, shop.number_format),
                             "lowest_before": texts.money(res["compare"]["lowest_before"], shop.currency, shop.number_format)})
    return render(request, "shops/late.html", ctx(request, shop, page="late", fc=fc, choices=choices, row=row, days=days,
                                                  never=never, res=res,
                                                  chart=_chart(fc, alt=res["after"] if res else None)))


@shop_page("chase")
def chase(request, shop):
    lang = _lang(request)
    fc = get_forecast(shop)
    ca = chase_and_ask(shop_table(shop), shop.cushion, base=fc)
    M = lambda x: texts.money(x, shop.currency, shop.number_format)  # noqa: E731
    chase_rows = [dict(c, text=texts.tr("chase", lang, what=c["what"], amount=M(c["amount"]), day=texts.day(c["by"], lang),
                                         l0=M(c["lowest_before"]), l1=M(c["lowest_after"]), back=c["days_back"]),
                       late=texts.tr("chase_late", lang, what=c["what"], n=c["usually_late"]) if c["usually_late"] else "")
                  for c in ca["chase"]]
    ask_rows = [dict(a, text=texts.tr("ask", lang, what=a["what"], new=texts.day(a["new_date"], lang),
                                       old=texts.day(a["old_date"], lang), l0=M(a["lowest_before"]), l1=M(a["lowest_after"])))
                for a in ca["ask"]]
    return render(request, "shops/chase.html", ctx(request, shop, page="chase", fc=fc, chase=chase_rows, ask=ask_rows))


@shop_page("spend")
def spend(request, shop):
    lang = _lang(request)
    fc = get_forecast(shop)
    M = lambda x: texts.money(x, shop.currency, shop.number_format)  # noqa: E731
    if fc["safe_to_spend"] > 0:
        safe_txt = texts.tr("safe_yes", lang, safe=M(fc["safe_to_spend"]), cushion=M(shop.cushion))
    else:
        safe_txt = texts.tr("safe_no", lang, day=texts.day(fc["lowest"]["date"], lang), low=M(fc["lowest"]["expected"]))
    res, after = None, None
    amount = _f(request.GET.get("amount") or request.POST.get("amount"))
    when = _date(request.GET.get("when") or request.POST.get("when"))
    if request.method == "POST" and request.POST.get("action") == "add" and amount and when:
        Transaction.objects.create(shop=shop, date=when, due_date=when, what=request.POST.get("what", "Big purchase")[:200] or "Big purchase",
                                   money_out=abs(amount), type="bill", status="planned", created_by=request.user)
        messages.success(request, word("Added. The forecast is updated.", lang))
        return redirect("spend", shop.id)
    if amount and when:
        after = big_purchase(shop_table(shop), shop.cushion, amount, when)
        res = texts.tr("purchase", lang, amount=M(abs(amount)), day=texts.day(when, lang), l1=M(after["lowest"]["expected"]),
                       l0=M(fc["lowest"]["expected"]), d1=after["days_under"], d0=fc["days_under"],
                       status=texts.tr("status_" + after["status"], lang))
    t0 = date.fromisoformat(fc["today"])
    return render(request, "shops/spend.html", ctx(request, shop, page="spend", fc=fc, safe_txt=safe_txt, res=res, after=after,
                                                   amount=amount, when=when or (t0 + timedelta(days=7)),
                                                   min_day=t0 + timedelta(days=1), max_day=t0 + timedelta(days=H),
                                                   chart=_chart(fc, alt=after)))


# ================================================================ helper pages
@shop_page("today")
def today(request, shop):
    fc = get_forecast(shop)
    t0 = date.fromisoformat(fc["today"])
    week = texts.week_items(fc)
    later = [p for p in fc["planned"] if p["expected_date"] and 8 <= (date.fromisoformat(p["expected_date"]) - t0).days <= 30]
    late_now = [p for p in fc["planned"] if p["late_now"] and p["amount"] > 0]
    return render(request, "shops/today.html", ctx(request, shop, page="today", fc=fc, week=week, later=later,
                                                   late_now=late_now, first=t0 + timedelta(days=1), last=t0 + timedelta(days=7)))


@shop_page("enter")
def enter(request, shop):
    lang = _lang(request)
    fc = get_forecast(shop)
    t0 = date.fromisoformat(fc["today"])
    if request.method == "POST":
        d = _date(request.POST.get("day"))
        sales = _f(request.POST.get("sales"), 0) or 0
        spend_ = _f(request.POST.get("spending"), 0) or 0
        if not d:
            messages.error(request, word("Please choose the day.", lang))
        elif sales < 0 or spend_ < 0:
            messages.error(request, word("Amounts cannot be negative.", lang))
        else:
            with db_tx.atomic():
                Transaction.objects.filter(shop=shop, date=d, type="daily", status="done").delete()
                Transaction.objects.create(shop=shop, date=d, what="Sales of the day", money_in=sales, type="daily",
                                           status="done", category="sales", created_by=request.user)
                Transaction.objects.create(shop=shop, date=d, what="Small daily spending", money_out=spend_, type="daily",
                                           status="done", category="small_spending", created_by=request.user)
            messages.success(request, word("Saved. The forecast is updated.", lang))
            return redirect("enter", shop.id)
    recent = []
    rows = Transaction.objects.filter(shop=shop, type="daily", status="done").order_by("-date")[:28]
    by = {}
    for r in rows:
        x = by.setdefault(r.date, {"date": r.date, "sales": 0, "spending": 0})
        x["sales"] += r.money_in
        x["spending"] += r.money_out
    for x in by.values():
        x["kept"] = x["sales"] - x["spending"]
    recent = sorted(by.values(), key=lambda x: x["date"], reverse=True)[:10]
    return render(request, "shops/enter.html", ctx(request, shop, page="enter", fc=fc, next_day=t0 + timedelta(days=1),
                                                   recent=recent))


@shop_page("scan")
def scan(request, shop):
    lang = _lang(request)
    if request.method == "POST":
        amount = abs(_f(request.POST.get("amount"), 0) or 0)
        due = _date(request.POST.get("due"))
        what = request.POST.get("what", "").strip()
        if amount and due and what:
            Transaction.objects.create(shop=shop, date=due, due_date=due, what=what[:200], money_out=amount, type="bill",
                                       status="planned", category=request.POST.get("category", ""), created_by=request.user)
            messages.success(request, word("Added. The forecast is updated.", lang))
            return redirect("bills", shop.id)
        messages.error(request, word("Please give a name, an amount and a due date.", lang))
    return render(request, "shops/scan.html", ctx(request, shop, page="scan", categories=CATEGORIES))


# ================================================================ long term
@shop_page("long")
def long_term(request, shop):
    lang = _lang(request)
    rv = long_term_review(shop_table(shop), shop.cushion)
    M = lambda x: texts.money(x, shop.currency, shop.number_format)  # noqa: E731
    last = rv["last_full"]
    kept_line = texts.tr("kept_line", lang, month=texts.month(last["month"], lang), kept=M(last["kept"]),
                         money_in=M(last["money_in"]), pct=round(last["kept_pct"] or 0)) if last else ""
    growth = [texts.tr("growth_line", lang, cat=texts.cat(g["cat"], lang), x=M(g["before"]), y=M(g["after"]),
                       change=("+" + str(round(g["change_pct"]))) if g["change_pct"] is not None else "+")
              for g in rv["growth"]]
    advice = [{"rule": a["rule"], "text": texts.advice_sentence(a, lang, shop.currency, shop.number_format)} for a in rv["advice"]]
    cats = []
    if last:
        prev = rv["prev_full"]["out_by_cat"] if rv["prev_full"] else {}
        keys = sorted(set(last["out_by_cat"]) | set(prev), key=lambda k: -last["out_by_cat"].get(k, 0))
        mx = max([last["out_by_cat"].get(k, 0) for k in keys] + [prev.get(k, 0) for k in keys] + [1])
        cats = [{"cat": k, "now": last["out_by_cat"].get(k, 0), "before": prev.get(k, 0),
                 "w_now": last["out_by_cat"].get(k, 0) / mx * 100, "w_before": prev.get(k, 0) / mx * 100} for k in keys]
    rent = None
    if rv["rent"]:
        r = rv["rent"]
        rent = texts.tr("rent_box", lang, monthly=M(r["monthly"]), amount=M(r["amount"]), diff=M(r["diff"]),
                        pct=r["pct"] if r["pct"] is not None else "-")
    plan_chart = {"months": [texts.month(r["month"], lang) for r in rv["plan"]["rows"]],
                  "end": [r["end_cash"] for r in rv["plan"]["rows"]],
                  "low": [r["low"] for r in rv["plan"]["rows"]], "high": [r["high"] for r in rv["plan"]["rows"]],
                  "alt": [r["end_cash"] for r in rv["rent"]["plan_monthly"]] if rv["rent"] else None,
                  "cushion": shop.cushion}
    return render(request, "shops/long.html", ctx(request, shop, page="long", rv=rv, kept_line=kept_line, growth=growth,
                                                  advice=advice, cats=cats, rent=rent, plan_chart=plan_chart,
                                                  months=list(reversed(rv["months"]))))


# ================================================================ reliability
_OFFICIAL = {}


def official():
    if _OFFICIAL:
        return _OFFICIAL
    ev = BASE / "evidence"
    res = json.loads((ev / "results.json").read_text())
    rp = pd.read_csv(ev / "replay_exam.csv")
    warn, bad = rp["chance_below"] >= 0.30, rp["real"] < rp["cushion"]
    caught = int((warn & bad).sum()); false = int((warn & ~bad).sum()); missed = int((~warn & bad).sum())
    calm = int((~warn & ~bad).sum())
    p, r = caught / (caught + false), caught / (caught + missed)
    live = {"caught": caught, "false": false, "missed": missed, "calm": calm, "precision": p, "recall": r,
            "f1": 2 * p * r / (p + r), "accuracy": (caught + calm) / len(rp), "days": len(rp),
            "shops": rp["shop"].nunique(), "forecasts": rp.groupby(["shop", "today"]).ngroups}
    gaps = rp.assign(g=(rp["expected"] - rp["real"]).abs()).groupby("days_ahead")["g"].mean()
    inside = ((rp["real"] >= rp["bad_case"]) & (rp["real"] <= rp["good_case"]))
    calib = []
    bins = [0, 0.05, 0.25, 0.40, 0.60, 0.80, 0.95, 1.01]
    for lo, hi in zip(bins[:-1], bins[1:]):
        s = rp[(rp["chance_below"] >= lo) & (rp["chance_below"] < hi)]
        if len(s):
            calib.append({"lo": lo, "hi": min(hi, 1.0), "n": int(len(s)), "said": float(s["chance_below"].mean()),
                          "real": float((s["real"] < s["cushion"]).mean())})
    _OFFICIAL.update({"res": res, "live": live, "gaps": [round(float(x), 0) for x in gaps.values],
                      "inside": float(inside.mean()), "inside_by_day": [round(float(x), 3) for x in inside.groupby(rp["days_ahead"]).mean().values],
                      "calib": calib})
    return _OFFICIAL


def reliable_global(request):
    o = official()
    return render(request, "shops/reliable_global.html", {"o": o, "page": "reliable",
                                                          "lv": [(k, o["res"]["exam"]["by_level_main"][k]) for k in ("easy", "medium", "hard")],
                                                          "gapchart": {"gaps": o["gaps"], "inside": o["inside_by_day"]}})


@shop_page("reliable")
def reliable(request, shop):
    table = shop_table(shop)
    bt = shop_backtest(table, shop.cushion)
    truth = None
    if shop.truth_file and (DEMO / shop.truth_file).exists():
        truth = truth_check(table, pd.read_csv(DEMO / shop.truth_file), shop.cushion)
    return render(request, "shops/reliable.html", ctx(request, shop, page="reliable", bt=bt, truth=truth, o=official(),
                                                      truth_chart=_lab_chart(truth) if truth else None,
                                                      bt_chart=_lab_chart(bt["runs"][-1] | {"cushion": shop.cushion}) if bt else None))


def _lab_chart(r):
    return {"dates": r["dates"], "expected": r["expected"], "bad": r["bad"], "good": r["good"], "real": r["real"],
            "simple": r.get("simple"), "cushion": r.get("cushion"), "events": [], "low": None, "level": None,
            "cash": r.get("cash")}


@shop_page("lab")
def lab(request, shop):
    lang = _lang(request)
    table = shop_table(shop)
    dates = lab_dates(table)
    res = None
    cushion = _f(request.GET.get("cushion"), shop.cushion)
    if not dates:
        return render(request, "shops/lab.html", ctx(request, shop, page="lab", dates=[], res=None, cushion=cushion))
    default = dates[-24] if len(dates) >= 24 else dates[0]   # a day with the full 30 days known after it
    pick = request.GET.get("t") or default
    if pick not in dates:
        pick = default
    if request.GET.get("go") or request.GET.get("format") == "json":
        res = test_at(table, pick, cushion)
    if request.GET.get("format") == "json":
        return JsonResponse({"ok": True, "res": res})
    week = None
    if request.GET.get("all"):
        week = shop_backtest(table, cushion, max_origins=26)
    return render(request, "shops/lab.html", ctx(request, shop, page="lab", dates=dates, pick=pick, idx=dates.index(pick),
                                                 res=res, cushion=cushion, week=week,
                                                 chart=_lab_chart(res) if res else None,
                                                 rows=list(zip(res["dates"], res["expected"], res["bad"], res["good"], res["real"],
                                                               res["simple"], res["chance"], res["verdict"])) if res else []))


# ================================================================ import
SESSION_KEY = "import"


@shop_page("import")
def import_upload(request, shop):
    lang = _lang(request)
    if request.method == "POST" and request.FILES.get("file"):
        f = request.FILES["file"]
        try:
            header, rows = importer.read_raw(f.name, f.read())
        except Exception as e:  # noqa: BLE001
            messages.error(request, word("This file cannot be read:", lang) + f" {e}")
            return redirect("import", shop.id)
        if len(rows) > 50000:
            messages.error(request, word("The file is too big (more than 50,000 lines).", lang))
            return redirect("import", shop.id)
        mapping = importer.guess_mapping(header)
        request.session[SESSION_KEY] = {"shop": shop.id, "name": f.name, "header": header, "rows": rows,
                                        "mapping": mapping, "options": {"date_order": "day"}}
        if importer.is_native(header):
            return redirect("import_check", shop.id)
        return redirect("import_map", shop.id)
    batches = ImportBatch.objects.filter(shop=shop).order_by("-created")
    return render(request, "shops/import_upload.html", ctx(request, shop, page="import", batches=batches,
                                                           has_rows=Transaction.objects.filter(shop=shop).exists()))


def _imp(request, shop):
    imp = request.session.get(SESSION_KEY)
    if not imp or imp.get("shop") != shop.id:
        return None
    return imp


@shop_page("import")
def import_map(request, shop):
    imp = _imp(request, shop)
    if not imp:
        return redirect("import", shop.id)
    if request.method == "POST":
        mapping = {r: request.POST.get("m_" + r) for r in importer.ROLES if request.POST.get("m_" + r) not in (None, "", "-1")}
        if request.POST.get("amount_mode") == "two":
            mapping.pop("amount", None)
            mapping.pop("direction", None)
        else:
            mapping.pop("money_in", None)
            mapping.pop("money_out", None)
        imp["mapping"] = {k: int(v) for k, v in mapping.items()}
        imp["options"] = {"date_order": request.POST.get("date_order", "day"),
                          "opening_cash": _f(request.POST.get("opening_cash"), 0)}
        request.session[SESSION_KEY] = imp
        return redirect("import_check", shop.id)
    m = imp["mapping"]
    mode = "two" if ("money_in" in m or "money_out" in m) and "amount" not in m else "one"
    preview = [r[1:] for r in imp["rows"][:10]]
    labels = {"date": "Date", "what": "Name (what)", "amount": "Amount (+ in / - out)", "money_in": "Money in",
              "money_out": "Money out", "direction": "Direction (in / out)", "type": "Type (start / daily / bill / customer)",
              "status": "Status (done / planned)", "due_date": "Due date", "paid_date": "Paid date", "category": "Category"}
    roles = [{"role": r, "label": labels[r], "sel": m.get(r)} for r in importer.ROLES]
    return render(request, "shops/import_map.html", ctx(request, shop, page="import", imp=imp, preview=preview,
                                                        header=list(enumerate(imp["header"])), roles=roles, mode=mode))


@shop_page("import")
def import_check(request, shop):
    lang = _lang(request)
    imp = _imp(request, shop)
    if not imp:
        return redirect("import", shop.id)
    opts = dict(imp.get("options", {}))
    planned_vals = request.POST.getlist("pv") if request.method == "POST" else request.GET.getlist("pv")
    opts["planned_values"] = planned_vals
    opts["drop_duplicates"] = (request.POST.get("drop_dup") == "1") if request.method == "POST" else True
    try:
        df, refused, report = importer.build_table(imp["header"], imp["rows"], imp["mapping"], opts)
    except ValueError as e:
        messages.error(request, str(e))
        return redirect("import_map", shop.id)
    if request.method == "POST" and request.POST.get("save"):
        if df.empty or not (df["status"] == "done").any():
            messages.error(request, word("Nothing to save: no valid line with status done.", lang))
        else:
            with db_tx.atomic():
                replace = request.POST.get("mode", "replace") == "replace"
                batch = ImportBatch.objects.create(shop=shop, file_name=imp["name"][:200], mapping=imp["mapping"],
                                                   rows_read=report["kept"], rows_refused=report["refused"])
                load_table_into_shop(shop, df.drop(columns=["line"]), user=request.user, batch=batch, replace=replace)
                if replace:
                    shop.truth_file = ""
                    shop.save(update_fields=["truth_file"])
            del request.session[SESSION_KEY]
            messages.success(request, word("File loaded. Here is your forecast.", lang))
            return redirect("owner", shop.id)
    values = []
    if "type" not in imp["mapping"]:
        values = importer.distinct_values(imp["header"], imp["rows"], imp["mapping"])
    show = df.head(15).to_dict("records") if not df.empty else []
    return render(request, "shops/import_check.html", ctx(request, shop, page="import", imp=imp, report=report,
                                                          refused=refused[:60], n_refused=len(refused), show=show,
                                                          values=values, planned_vals=set(planned_vals),
                                                          native=importer.is_native(imp["header"])))


@shop_page("import")
@require_POST
def import_undo(request, shop, bid):
    b = get_object_or_404(ImportBatch, pk=bid, shop=shop)
    n = Transaction.objects.filter(import_batch=b).count()
    b.delete()
    shop.bump()
    messages.success(request, word("Import removed:", _lang(request)) + f" {n}")
    return redirect("import", shop.id)


@shop_page("export")
def export(request, shop):
    resp = HttpResponse(export_csv(shop), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{_slug(shop.name)}.csv"'
    return resp


def _slug(s):
    return "".join(c if c.isalnum() else "_" for c in s).strip("_") or "shop"


# ================================================================ settings and members
@shop_page("settings")
def shop_settings(request, shop):
    lang = _lang(request)
    if request.method == "POST":
        a = request.POST.get("action")
        if a in ("member", "remove", "wipe") and request.role != "owner":
            return HttpResponseForbidden()
        if a == "save":
            shop.name = request.POST.get("name", shop.name)[:120] or shop.name
            shop.city = request.POST.get("city", "")[:80]
            c = _f(request.POST.get("cushion"))
            if c is not None and c >= 0:
                shop.cushion = c
            if request.POST.get("language") in ("en", "fr", "ar"):
                shop.language = request.POST["language"]
            shop.currency = (request.POST.get("currency") or "DA")[:8]
            if request.POST.get("number_format") in ("comma", "space", "dot"):
                shop.number_format = request.POST["number_format"]
            shop.save()
            messages.success(request, word("Saved. The forecast is updated.", lang))
        elif a == "member":
            username = request.POST.get("username", "").strip()
            role = request.POST.get("role")
            if username and role in ("manager", "helper", "adviser", "owner"):
                user = User.objects.filter(username=username).first()
                pw = request.POST.get("password", "")
                if not user:
                    if len(pw) < 6:
                        messages.error(request, word("New account: the password needs at least 6 characters.", lang))
                        return redirect("settings", shop.id)
                    user = User.objects.create_user(username=username, password=pw)
                Membership.objects.update_or_create(user=user, shop=shop, defaults={"role": role})
                messages.success(request, word("Saved.", lang))
        elif a == "remove":
            m = get_object_or_404(Membership, pk=request.POST.get("mid"), shop=shop)
            if m.user != request.user:
                m.delete()
        elif a == "wipe":
            Transaction.objects.filter(shop=shop).delete()
            ImportBatch.objects.filter(shop=shop).delete()
            shop.bump()
            messages.success(request, word("All money lines deleted.", lang))
            return redirect("import", shop.id)
        return redirect("settings", shop.id)
    members = Membership.objects.filter(shop=shop).select_related("user").order_by("role")
    return render(request, "shops/settings.html", ctx(request, shop, page="settings", members=members,
                                                      currencies=["DA", "MAD", "TND", "EGP", "XOF", "NGN", "KES"]))


# ================================================================ bank view
@login_required
def bank(request):
    rows = []
    for m in Membership.objects.filter(user=request.user, role="adviser").select_related("shop"):
        if not has_data(m.shop):
            continue
        fc = get_forecast(m.shop)
        rows.append({"shop": m.shop, "fc": fc})
    order = {"danger": 0, "careful": 1, "safe": 2}
    rows.sort(key=lambda r: (order[r["fc"]["status"]], r["fc"]["lowest"]["expected"] - r["fc"]["cushion"]))
    n = {k: sum(1 for r in rows if r["fc"]["status"] == k) for k in order}
    return render(request, "shops/bank.html", {"rows": rows, "n": n, "page": "bank"})
