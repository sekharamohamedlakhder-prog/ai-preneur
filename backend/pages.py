"""The HTML pages (templates in frontend/templates/pages/). Thin: all logic is in actions.py,
extras_actions.py and proof.py, which the JSON API (api.py) uses too.

Main pages  forecast · bills · sales · import · settings
Proof       jury page · test lab · model results
Extras      late payment · who to chase · safe to spend · long term
"""
from datetime import date, timedelta
from functools import wraps
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction as db_tx
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from model.sentences import DAYS_FULL

from . import actions, choices, extras_actions, file_import, jury as jury_calc, proof
from .actions import UserError
from .forecast_cache import export_csv, has_data, load_csv_file, load_table_into_shop
from .models import ImportBatch, Shop, Transaction
from .words import word

DEMO_FILE = settings.BASE_DIR / "demo_data" / "green_store.csv"


# ------------------------------------------------------------------ helpers
def shop_page(page, needs_data=True):
    """Login required, the shop must belong to the user. Pages that need numbers wait for a first balance."""
    def deco(fn):
        @login_required
        @wraps(fn)
        def inner(request, sid, *a, **kw):
            shop = Shop.objects.filter(pk=sid, owner=request.user).first()
            if not shop:
                raise Http404
            request.lang = request.chosen_lang or shop.language
            request.page = page
            if needs_data and not has_data(shop):
                messages.info(request, word("Set your first balance to start.", request.lang))
                return redirect("settings", sid)
            return fn(request, shop, *a, **kw)
        return inner
    return deco


def show(request, template, shop=None, **kw):
    ctx = {"shop": shop, "page": getattr(request, "page", "")}
    if shop and request.user.is_authenticated:
        ctx["all_shops"] = Shop.objects.filter(owner=request.user).order_by("name").only("id", "name")
    return render(request, "pages/" + template, {**ctx, **kw})


def _err(request, e):
    messages.error(request, word(str(e), request.lang))


def chart_data(fc, alt=None, mark=None):
    """mark: index of a day to show as a divider on the chart (day 7 = index 6)."""
    return {"dates": fc["dates"], "expected": fc["expected"], "bad": fc["bad"], "good": fc["good"],
            "cushion": fc["cushion"], "cash": fc["cash_tonight"], "events": fc["events"], "low": fc["lowest"]["index"],
            "level": fc["level"], "alt": alt[:len(fc["dates"])] if alt else None, "mark": mark}


def lab_chart(r):
    return {"dates": r["dates"], "expected": r["expected"], "bad": r["bad"], "good": r["good"], "real": r["real"],
            "cushion": r.get("cushion"), "events": [], "low": None, "level": None,
            "cash": r.get("cash")}


# ------------------------------------------------------------------ account and shops
def home(request):
    if not request.user.is_authenticated:
        return redirect("login")
    shops = list(Shop.objects.filter(owner=request.user))
    if len(shops) == 1:
        return redirect("forecast", shops[0].id)
    return redirect("shops")


def signup(request):
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("shop_new")
    return render(request, "account/signup.html", {"form": form})


@login_required
def shops(request):
    rows = []
    for shop in Shop.objects.filter(owner=request.user).order_by("name"):
        fc = actions.forecast(shop)
        rows.append({"shop": shop, "fc": fc["forecast"] if fc else None})
    return render(request, "pages/shops.html", {"rows": rows, "page": "shops"})


@login_required
def shop_new(request):
    lang = request.lang
    if request.method == "POST":
        try:
            shop = actions.create_shop(request.user, request.POST.get("name"), request.POST.get("balance"),
                                       request.POST.get("cushion"), request.POST.get("language", lang))
        except UserError as e:
            _err(request, e)
        else:
            messages.success(request, word("Shop created. Now add your bills: rent, suppliers, salaries.", lang))
            return redirect("bills", shop.id)
    return render(request, "pages/shop_new.html", {"page": "shops"})


@login_required
@require_POST
def try_demo(request):
    shop = Shop.objects.create(owner=request.user, name="Green Store (example)", cushion=50000, is_example=True,
                               language=request.chosen_lang or "en")
    load_csv_file(shop, DEMO_FILE)
    return redirect("forecast", shop.id)


# ------------------------------------------------------------------ main: forecast
@shop_page("forecast")
def forecast(request, shop):
    f = actions.forecast(shop, request.lang)
    fc = f["forecast"]
    days = [{"date": d, "expected": fc["expected"][j], "bad": fc["bad"][j], "good": fc["good"][j],
             "chance": fc["chance_below"][j], "level": fc["level"][j],
             "items": [p for p in fc["planned"] if p["expected_date"] == d]}
            for j, d in enumerate(fc["dates"])]
    alert_day = next((d["date"] for d in days if d["level"] in ("danger", "watch")), None)
    return show(request, "forecast.html", shop, fc=fc, s=f["text"], cards=f["cards"], week=f["coming_up"],
                week7=f["week"], few_sales=f["few_sales"], steps=actions.setup_steps(shop),
                chart=chart_data(fc, mark=6 if fc["horizon"] > 7 else None),
                days=days, alert_day=alert_day,
                normal=[{"name": DAYS_FULL[request.lang][w],
                         "v": fc["normal_day"].get(w, fc["normal_day"].get(str(w), 0))} for w in range(7)])


# ------------------------------------------------------------------ main: bills and money expected
@shop_page("bills")
def bills(request, shop):
    if request.method == "POST":
        a = request.POST.get("action")
        try:
            if a == "add":
                kind = "income" if request.POST.get("kind") == "income" else "bill"
                what = request.POST.get("what_" + kind) or request.POST.get("what")
                if what == choices.OTHER:
                    what = request.POST.get("what_other")
                line = actions.add_planned(shop, kind, what,
                                           request.POST.get("amount"), request.POST.get("due"))
                if request.FILES.get("photo"):
                    actions.set_photo(shop, line.id, request.FILES["photo"])
                messages.success(request, word("Added. Forecast updated.", request.lang))
            elif a == "paid":
                actions.mark_paid(shop, request.POST.get("id"), request.POST.get("paid_on"))
                messages.success(request, word("Marked as paid. Forecast updated.", request.lang))
            elif a == "delete":
                actions.delete_line(shop, request.POST.get("id"))
                messages.success(request, word("Deleted. Forecast updated.", request.lang))
            elif a == "edit":
                actions.edit_line(shop, request.POST.get("id"), what=request.POST.get("what"),
                                  amount=request.POST.get("amount"), due=request.POST.get("due"),
                                  paid_on=request.POST.get("paid_on") or None)
                if request.FILES.get("photo"):
                    actions.set_photo(shop, request.POST.get("id"), request.FILES["photo"])
                messages.success(request, word("Changed. Forecast updated.", request.lang))
            elif a == "photo":
                actions.set_photo(shop, request.POST.get("id"), request.FILES.get("photo"))
                messages.success(request, word("Photo of the bill saved.", request.lang))
            elif a == "photo_delete":
                actions.clear_photo(shop, request.POST.get("id"))
                messages.success(request, word("Photo removed.", request.lang))
        except UserError as e:
            _err(request, e)
        return redirect("bills", shop.id)
    fc = actions.forecast(shop, request.lang)["forecast"]
    return show(request, "bills.html", shop, fc=fc, scancfg=_scan_config(request, shop),
                planned=actions.planned_lines(fc, shop), past=actions.past_payments(shop),
                steps=actions.setup_steps(shop), today=date.today(), other=choices.OTHER,
                name_lists=[{"kind": kind, "used": choices.shop_names(shop, type_),
                             "usual": [n for _, n in choices.options(names, request.lang)]}
                            for kind, type_, names in (("bill", "bill", choices.BILLS),
                                                       ("income", "customer", choices.INCOME))])


def _scan_config(request, shop):
    """Everything scan.js needs: where the reader's files are, the names this shop
    already uses (so a known supplier is recognised), and the words to show."""
    lang = request.lang
    static = settings.STATIC_URL
    return {
        "workerPath": static + "vendor/tesseract/worker.min.js",
        "corePath": static + "vendor/tesseract/tesseract-core-simd-lstm.wasm.js",
        "langPath": static + "vendor/tesseract/lang",
        # Read with the Latin reader first, then with the Arabic one if that was poor
        # (see scan.js): loading both into one reader makes each of them worse.
        # An Arabic shop is most likely holding an Arabic bill, so it starts there.
        "langs": ["ara", "fra+eng"] if lang == "ar" else ["fra+eng", "ara"],
        "names": choices.shop_names(shop, "bill") + choices.shop_names(shop, "customer"),
        "words": {
            "loading": word("Getting the reader ready", lang),
            "reading": word("Reading the bill", lang),
            "read": word("read", lang),
            "guess": word("best guess", lang),
            "notfound": word("not found", lang),
            "unreadable": word("No amount and no date could be found on this photo. Type the line by hand in Add, above.", lang),
            "pdf": word("Scanning reads photos only. For a PDF, add the line by hand and attach the file with Edit.", lang),
            "notimage": word("That file is not a photo.", lang),
            "broken": word("The reader could not start. Type the line by hand in Add, above.", lang),
        },
    }


# ------------------------------------------------------------------ photo of a paper bill
# Bill photos are NOT static files. They are served only here, so that the login
# and the shop-owner check of @shop_page run on every single read.
_PHOTO_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
                ".gif": "image/gif", ".heic": "image/heic", ".heif": "image/heif", ".pdf": "application/pdf"}


@shop_page("bills", needs_data=False)
def bill_photo(request, shop, line_id):
    try:
        t = actions.photo_line(shop, line_id)
    except UserError:
        raise Http404
    ext = Path(t.photo.name).suffix.lower()
    r = FileResponse(t.photo.open("rb"), content_type=_PHOTO_TYPES.get(ext, "application/octet-stream"))
    # never let a browser guess a different type, and never run anything the file carries.
    # The browser's own picture viewer styles itself inline, so that much is allowed;
    # scripts, frames and plugins are not.
    r["X-Content-Type-Options"] = "nosniff"
    r["Content-Security-Policy"] = ("default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; "
                                    "script-src 'none'; object-src 'none'; frame-ancestors 'self'")
    r["Referrer-Policy"] = "no-referrer"
    r["Content-Disposition"] = 'inline; filename="%s"' % (Path(t.photo_name or "bill").name.replace('"', ""))
    return r


# ------------------------------------------------------------------ main: sales of the day
@shop_page("sales")
def sales(request, shop):
    if request.method == "POST":
        try:
            actions.save_sales(shop, request.POST.get("day"), request.POST.get("amount"))
            messages.success(request, word("Saved. Forecast updated.", request.lang))
        except UserError as e:
            _err(request, e)
        return redirect("sales", shop.id)
    return show(request, "sales.html", shop, next_day=actions.next_sales_day(shop), recent=actions.recent_sales(shop),
                today=date.today())


# ------------------------------------------------------------------ main: import a file
SESSION_KEY = "import"


@shop_page("import", needs_data=False)
def import_upload(request, shop):
    if request.method == "POST" and request.FILES.get("file"):
        f = request.FILES["file"]
        try:
            header, rows = file_import.read_raw(f.name, f.read())
        except Exception as e:  # noqa: BLE001  any unreadable file
            messages.error(request, word("This file cannot be read:", request.lang) + f" {e}")
            return redirect("import", shop.id)
        if len(rows) > 50000:
            messages.error(request, word("The file is too big (more than 50,000 lines).", request.lang))
            return redirect("import", shop.id)
        request.session[SESSION_KEY] = {"shop": shop.id, "name": f.name, "header": header, "rows": rows,
                                        "mapping": file_import.guess_mapping(header), "options": {"date_order": "day"}}
        return redirect("import_check" if file_import.is_native(header) else "import_map", shop.id)
    return show(request, "import_upload.html", shop, batches=ImportBatch.objects.filter(shop=shop).order_by("-created"))


def _imp(request, shop):
    imp = request.session.get(SESSION_KEY)
    return imp if imp and imp.get("shop") == shop.id else None


@shop_page("import", needs_data=False)
def import_map(request, shop):
    imp = _imp(request, shop)
    if not imp:
        return redirect("import", shop.id)
    if request.method == "POST":
        mapping = {r: request.POST.get("m_" + r) for r in file_import.ROLES
                   if request.POST.get("m_" + r) not in (None, "", "-1")}
        for k in (("amount", "direction") if request.POST.get("amount_mode") == "two" else ("money_in", "money_out")):
            mapping.pop(k, None)
        imp["mapping"] = {k: int(v) for k, v in mapping.items()}
        try:
            opening = float(request.POST.get("opening_cash") or 0)
        except ValueError:
            opening = 0
        imp["options"] = {"date_order": request.POST.get("date_order", "day"), "opening_cash": opening}
        request.session[SESSION_KEY] = imp
        return redirect("import_check", shop.id)
    m = imp["mapping"]
    labels = {"date": "Date", "what": "Name (what)", "amount": "Amount (+ in / - out)", "money_in": "Money in",
              "money_out": "Money out", "direction": "Direction (in / out)",
              "type": "Type (start / daily / bill / customer)", "status": "Status (done / planned)",
              "due_date": "Due date", "paid_date": "Paid date", "category": "Category"}
    return show(request, "import_map.html", shop, imp=imp, preview=[r[1:] for r in imp["rows"][:10]],
                header=list(enumerate(imp["header"])),
                roles=[{"role": r, "label": labels[r], "sel": m.get(r)} for r in file_import.ROLES],
                mode="two" if ("money_in" in m or "money_out" in m) and "amount" not in m else "one")


@shop_page("import", needs_data=False)
def import_check(request, shop):
    imp = _imp(request, shop)
    if not imp:
        return redirect("import", shop.id)
    post = request.method == "POST"
    opts = dict(imp.get("options", {}))
    opts["planned_values"] = request.POST.getlist("pv") if post else request.GET.getlist("pv")
    opts["drop_duplicates"] = (request.POST.get("drop_dup") == "1") if post else True
    try:
        df, refused, report = file_import.build_table(imp["header"], imp["rows"], imp["mapping"], opts)
    except ValueError as e:
        messages.error(request, str(e))
        return redirect("import_map", shop.id)
    if post and request.POST.get("save"):
        if df.empty or not (df["status"] == "done").any():
            messages.error(request, word("Nothing to save: no valid line with status done.", request.lang))
        else:
            with db_tx.atomic():
                batch = ImportBatch.objects.create(shop=shop, file_name=imp["name"][:200], mapping=imp["mapping"],
                                                   rows_read=report["kept"], rows_refused=report["refused"])
                load_table_into_shop(shop, df.drop(columns=["line"]), batch=batch,
                                     replace=request.POST.get("mode", "replace") == "replace")
            del request.session[SESSION_KEY]
            messages.success(request, word("File loaded. Here is your forecast.", request.lang))
            return redirect("forecast", shop.id)
    values = file_import.distinct_values(imp["header"], imp["rows"], imp["mapping"]) if "type" not in imp["mapping"] else []
    return show(request, "import_check.html", shop, imp=imp, report=report, refused=refused[:60], n_refused=len(refused),
                show=df.head(15).to_dict("records") if not df.empty else [], values=values,
                planned_vals=set(opts["planned_values"]), native=file_import.is_native(imp["header"]))


@shop_page("import", needs_data=False)
@require_POST
def import_undo(request, shop, bid):
    b = get_object_or_404(ImportBatch, pk=bid, shop=shop)
    n = Transaction.objects.filter(import_batch=b).count()
    b.delete()
    shop.bump()
    messages.success(request, word("Import removed:", request.lang) + f" {n}")
    return redirect("import", shop.id)


@shop_page("settings", needs_data=False)
def export(request, shop):
    resp = HttpResponse(export_csv(shop), content_type="text/csv; charset=utf-8")
    name = "".join(c if c.isalnum() else "_" for c in shop.name).strip("_") or "shop"
    resp["Content-Disposition"] = f'attachment; filename="{name}.csv"'
    return resp


# ------------------------------------------------------------------ main: settings
@shop_page("settings", needs_data=False)
def shop_settings(request, shop):
    if request.method == "POST":
        a = request.POST.get("action")
        try:
            if a == "save":
                actions.update_shop(shop, request.POST.get("name"), request.POST.get("cushion"),
                                    request.POST.get("language"), request.POST.get("currency"))
                messages.success(request, word("Saved. Forecast updated.", request.lang))
            elif a == "balance":
                actions.set_first_balance(shop, actions._amount(request.POST.get("balance"), allow_zero=True),
                                          request.POST.get("on"))
                messages.success(request, word("Saved. Forecast updated.", request.lang))
                return redirect("forecast", shop.id)
            elif a == "wipe":
                actions.wipe(shop)
                messages.success(request, word("All money lines deleted.", request.lang))
        except UserError as e:
            _err(request, e)
        return redirect("settings", shop.id)
    fb = actions.first_balance(shop)
    return show(request, "settings.html", shop, fb=fb, yesterday=date.fromordinal(date.today().toordinal() - 1),
                currencies=["DA", "MAD", "TND", "EGP", "XOF", "NGN", "KES"])


# ------------------------------------------------------------------ proof
@shop_page("lab")
def lab(request, shop):
    days = proof.lab_days(shop)
    cushion = request.GET.get("cushion") or shop.cushion
    try:
        cushion = float(cushion)
    except ValueError:
        cushion = shop.cushion
    if not days:
        return show(request, "lab.html", shop, days=[], res=None, cushion=cushion)
    pick = request.GET.get("t") if request.GET.get("t") in days else proof.default_day(days)
    res = proof.test_lab(shop, pick, cushion) if request.GET.get("go") else None
    week = proof.every_week(shop, cushion) if request.GET.get("all") else None
    return show(request, "lab.html", shop, days=days, pick=pick, idx=days.index(pick), res=res, cushion=cushion,
                week=week, chart=lab_chart(res) if res else None,
                rows=list(zip(res["dates"], res["expected"], res["bad"], res["good"], res["real"],
                              res["chance"], res["verdict"])) if res else [])


def results(request):
    o = proof.official_results()
    request.page = "results"
    return render(request, "pages/results.html", {
        "o": o, "page": "results",
        "lv": [(k, o["res"]["exam"]["by_level_main"][k]) for k in ("easy", "medium", "hard")]})


def jury(request):
    """Open to everyone, saves nothing in the database: the typed numbers stay in the browser session."""
    if request.method == "POST":
        request.session["jury"] = jury_calc.clean(request.POST)
        return redirect(reverse("jury") + ("?go=1#answer" if request.POST.get("go") else ""))
    if request.GET.get("fill") in ("example", "empty"):
        request.session["jury"] = jury_calc.empty() if request.GET["fill"] == "empty" else jury_calc.example()
        return redirect("jury")
    f = request.session.get("jury") or jury_calc.example()
    res = jury_calc.run(f, request.lang) if request.GET.get("go") else None
    errors = res["errors"] if res else []
    ok, bad = bool(res) and not errors, {e["field"] for e in errors}
    try:
        t = date.fromisoformat(f["today"])
        t - timedelta(days=jury_calc.DAYS)
    except (ValueError, OverflowError):
        t = date.today() - timedelta(days=1)
    rows = {"b": [], "c": []}
    for p, i, names in jury_calc.ROWS:
        key = f"{p}{i}"
        rows[p].append({"key": key, "name": f[key + "_name"], "bad": key + "_name" in bad,
                        "options": choices.options(names, request.lang),
                        "cells": [{"k": f"{key}_{x}", "v": f[f"{key}_{x}"], "bad": f"{key}_{x}" in bad,
                                   "type": "date" if x == "due" else "number"} for x in jury_calc.PARTS[1:]]})
    return render(request, "pages/jury.html", {
        "f": f, "bad": bad, "errors": sorted({e["message"] for e in errors}), "res": res if ok else None,
        "bills": rows["b"], "income": rows["c"], "variables": jury_calc.settings_table(),
        "past": [{"k": f"s{k}", "v": f[f"s{k}"], "date": (t - timedelta(days=k - 1)).isoformat(), "bad": f"s{k}" in bad}
                 for k in range(jury_calc.DAYS, 0, -1)],
        "chart": chart_data(res["forecast"]) if ok else None,
        "mini": SimpleNamespace(cushion=res["forecast"]["cushion"], currency="DA") if ok else None})


# ------------------------------------------------------------------ extras
@shop_page("late")
def extra_late(request, shop):
    fc = actions.forecast(shop, request.lang)["forecast"]
    row, days, never = request.GET.get("row"), request.GET.get("days") or 0, request.GET.get("never") == "1"
    res = None
    if row:
        try:
            res = extras_actions.late_payment(shop, row, int(float(days)), never, request.lang)
        except (UserError, ValueError):
            res = None
    return show(request, "extra_late.html", shop, fc=fc, choices=extras_actions.late_choices(fc), row=row,
                days=int(float(days)), never=never, res=res, chart=chart_data(fc, res["alt"] if res else None))


@shop_page("chase")
def extra_chase(request, shop):
    return show(request, "extra_chase.html", shop, **extras_actions.who_to_chase(shop, request.lang))


@shop_page("spend")
def extra_spend(request, shop):
    if request.method == "POST":
        try:
            actions.add_planned(shop, "bill", request.POST.get("what") or "Big purchase", request.POST.get("amount"),
                                request.POST.get("when"))
            messages.success(request, word("Added. Forecast updated.", request.lang))
        except UserError as e:
            _err(request, e)
        return redirect("spend", shop.id)
    fc = actions.forecast(shop, request.lang)["forecast"]
    try:
        out = extras_actions.safe_to_spend(shop, request.GET.get("amount"), request.GET.get("when"), request.lang)
    except UserError as e:
        _err(request, e)
        out = extras_actions.safe_to_spend(shop, lang=request.lang)
    t = out["test"]
    return show(request, "extra_spend.html", shop, fc=fc, out=out, t=t, chart=chart_data(fc, t["alt"] if t else None))


@shop_page("long")
def extra_long(request, shop):
    return show(request, "extra_long.html", shop, rv=extras_actions.long_term(shop, request.lang))


# ------------------------------------------------------------------ assistant (ask your data, RAG interface preview)
@shop_page("assistant", needs_data=False)
def assistant(request, shop):
    key = f"assistant_{shop.id}"
    chat = request.session.get(key, [])
    if request.method == "POST":
        if request.POST.get("action") == "clear":
            request.session.pop(key, None)
            return redirect("assistant", shop.id)
        q = (request.POST.get("question") or "").strip()
        if q:
            chat = chat + [{"role": "user", "text": q},
                           {"role": "bot", "text": word(
                               "Not connected to your data yet. This is only a preview of the assistant.",
                               request.lang)}]
            request.session[key] = chat
        return redirect("assistant", shop.id)
    return show(request, "assistant.html", shop, chat=chat)
