"""JSON API, for a Next.js (or any) front end. Full list with examples: docs/API.md

Same logic as the HTML pages (actions.py, extras_actions.py, proof.py).
Auth: Django session cookie. Call GET /api/csrf first, then send the X-CSRFToken header on POST/PATCH/DELETE.
Every error is {"error": "message"} with status 400, 401 or 404.
Sentences come in the language given by ?lang=en|fr|ar (default: the shop's language).
"""
import json
from functools import wraps

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from . import actions, choices, extras_actions, file_import, jury as jury_calc, proof
from .actions import UserError
from .forecast_cache import load_table_into_shop
from .models import ImportBatch, Shop, Transaction
from .words import LANGS, word


def _body(request):
    if request.content_type == "application/json" and request.body:
        try:
            return json.loads(request.body)
        except ValueError:
            raise UserError("The body is not valid JSON.")
    return request.POST


def endpoint(*methods, shop=True):
    """Checks method, login and shop owner; turns UserError into a 400 JSON answer."""
    def deco(fn):
        @require_http_methods(list(methods))
        @wraps(fn)
        def inner(request, sid=None, *a, **kw):
            if not request.user.is_authenticated:
                return JsonResponse({"error": "Please log in."}, status=401)
            try:
                if shop:
                    s = Shop.objects.filter(pk=sid, owner=request.user).first()
                    if not s:
                        return JsonResponse({"error": "Shop not found."}, status=404)
                    request.lang = request.GET.get("lang") or request.chosen_lang or s.language
                    return JsonResponse(fn(request, s, *a, **kw), safe=False)
                request.lang = request.GET.get("lang") or request.chosen_lang or "en"
                return JsonResponse(fn(request, *a, **kw), safe=False)
            except UserError as e:
                return JsonResponse({"error": str(e)}, status=400)
        return inner
    return deco


def _shop(s):
    fb = actions.first_balance(s)
    return {"id": s.id, "name": s.name, "cushion": s.cushion, "currency": s.currency, "language": s.language,
            "is_example": s.is_example, "first_balance": fb.amount if fb else None,
            "first_balance_date": fb.date.isoformat() if fb else None}


def _line(t):
    return {"id": t.id, "date": t.date.isoformat(), "what": t.what, "money_in": t.money_in, "money_out": t.money_out,
            "type": t.type, "due_date": t.due_date.isoformat() if t.due_date else None, "status": t.status}


# ------------------------------------------------------------------ account
@ensure_csrf_cookie
def csrf(request):
    return JsonResponse({"csrfToken": get_token(request)})


@require_http_methods(["POST"])
def api_login(request):
    try:
        b = _body(request)
    except UserError as e:
        return JsonResponse({"error": str(e)}, status=400)
    user = authenticate(request, username=b.get("username"), password=b.get("password"))
    if not user:
        return JsonResponse({"error": "Wrong username or password."}, status=400)
    login(request, user)
    return JsonResponse({"username": user.username})


@require_http_methods(["POST"])
def api_logout(request):
    logout(request)
    return JsonResponse({"ok": True})


@endpoint("GET", shop=False)
def me(request):
    return {"username": request.user.username}


# ------------------------------------------------------------------ shops
@endpoint("GET", "POST", shop=False)
def shops(request):
    if request.method == "POST":
        b = _body(request)
        s = actions.create_shop(request.user, b.get("name"), b.get("first_balance"), b.get("cushion", 50000),
                                b.get("language", "en"), b.get("currency", "DA"), b.get("first_balance_date"))
        return _shop(s)
    return [_shop(s) | {"status": (f := actions.forecast(s)) and f["forecast"]["status"]}
            for s in Shop.objects.filter(owner=request.user).order_by("name")]


@endpoint("GET", "PATCH", "DELETE")
def shop(request, s):
    if request.method == "DELETE":
        s.delete()
        return {"ok": True}
    if request.method == "PATCH":
        b = _body(request)
        actions.update_shop(s, b.get("name"), b.get("cushion"), b.get("language"), b.get("currency"))
        if b.get("first_balance") is not None:
            fb = actions.first_balance(s)
            actions.set_first_balance(s, float(b["first_balance"]),
                                      b.get("first_balance_date") or (fb.date if fb else None))
    return _shop(s)


# ------------------------------------------------------------------ main: the forecast
@endpoint("GET")
def forecast(request, s):
    f = actions.forecast(s, request.lang)
    if not f:
        raise UserError("Set your first balance to start.")
    return {"shop": _shop(s), "setup": actions.setup_steps(s), **f}


# ------------------------------------------------------------------ main: bills, money expected, sales
@endpoint("GET", "POST")
def lines(request, s):
    if request.method == "POST":
        b = _body(request)
        return _line(actions.add_planned(s, b.get("kind", "bill"), b.get("what"), b.get("amount"), b.get("due")))
    qs = Transaction.objects.filter(shop=s)
    for k in ("status", "type"):
        if request.GET.get(k):
            qs = qs.filter(**{k: request.GET[k]})
    return [_line(t) for t in qs.order_by("date", "id")[:5000]]


@endpoint("POST")
def line_paid(request, s, lid):
    return _line(actions.mark_paid(s, lid, _body(request).get("paid_on")))


@endpoint("DELETE")
def line_delete(request, s, lid):
    actions.delete_line(s, lid)
    return {"ok": True}


@endpoint("GET", "POST")
def sales(request, s):
    if request.method == "POST":
        b = _body(request)
        actions.save_sales(s, b.get("day"), b.get("amount"))
    return {"next_day": actions.next_sales_day(s).isoformat(), "recent": actions.recent_sales(s)}


@endpoint("POST")
def import_file(request, s):
    """multipart: file=<csv or xlsx>, save=1 to save (else only checks), mode=replace|add.
    Column names are guessed; the 7-column format always works. Optional mapping={"date":0,...} (JSON)."""
    f = request.FILES.get("file")
    if not f:
        raise UserError("Please send a file.")
    try:
        header, rows = file_import.read_raw(f.name, f.read())
    except Exception as e:  # noqa: BLE001
        raise UserError(f"This file cannot be read: {e}")
    mapping = json.loads(request.POST["mapping"]) if request.POST.get("mapping") else file_import.guess_mapping(header)
    df, refused, report = file_import.build_table(header, rows, mapping, {"date_order": request.POST.get("date_order", "day")})
    saved = False
    if request.POST.get("save") == "1":
        if df.empty or not (df["status"] == "done").any():
            raise UserError("Nothing to save: no valid line with status done.")
        batch = ImportBatch.objects.create(shop=s, file_name=f.name[:200], mapping=mapping, rows_read=report["kept"],
                                           rows_refused=report["refused"])
        load_table_into_shop(s, df.drop(columns=["line"]), batch=batch, replace=request.POST.get("mode", "replace") == "replace")
        saved = True
    return {"saved": saved, "report": report, "refused": refused[:200], "mapping": mapping, "header": header}


# ------------------------------------------------------------------ proof
@endpoint("GET")
def test_lab(request, s):
    days = proof.lab_days(s)
    if not days:
        raise UserError("Not enough history: at least 28 days before and 7 days after a past date are needed.")
    out = {"days": days, "default_day": proof.default_day(days)}
    if request.GET.get("all"):
        out["every_week"] = proof.every_week(s, request.GET.get("cushion"))
    else:
        out["result"] = proof.test_lab(s, request.GET.get("day"), request.GET.get("cushion"))
    return out


def model_results(request):
    o = proof.official_results()
    return JsonResponse({"official": o["res"], "recomputed": o["live"], "gap_by_day": o["gaps"], "inside": o["inside"],
                         "calibration": o["calib"]})


@require_http_methods(["GET", "POST"])
def jury(request):
    """No login, nothing saved. GET: example fields, dropdown names, model variables. POST: fields -> answer + steps."""
    lang = request.GET.get("lang") if request.GET.get("lang") in LANGS else request.lang
    if request.method == "GET":
        pairs = lambda names: [{"key": k, "name": n} for k, n in choices.options(names, lang)]  # noqa: E731
        return JsonResponse({"fields": jury_calc.example(), "bills": pairs(choices.BILLS), "income": pairs(choices.INCOME),
                             "variables": [{"name": n, "value": v, "meaning": word(m, lang)}
                                           for n, v, m in jury_calc.settings_table()]})
    try:
        body = _body(request)
    except UserError as e:
        return JsonResponse({"error": str(e)}, status=400)
    if not hasattr(body, "get"):
        return JsonResponse({"error": "The body is not valid JSON."}, status=400)
    res = jury_calc.run(jury_calc.clean(body), lang)
    if res["errors"]:
        return JsonResponse({"error": res["errors"][0]["message"], "errors": res["errors"]}, status=400)
    return JsonResponse(res)


# ------------------------------------------------------------------ extras
@endpoint("GET")
def late_payment(request, s):
    return {"ok": True, **extras_actions.late_payment(s, request.GET.get("line") or request.GET.get("row"),
                                                       int(float(request.GET.get("days") or 0)),
                                                       request.GET.get("never") == "1", request.lang)}


@endpoint("GET")
def who_to_chase(request, s):
    return extras_actions.who_to_chase(s, request.lang)


@endpoint("GET")
def safe_to_spend(request, s):
    return extras_actions.safe_to_spend(s, request.GET.get("amount"), request.GET.get("date"), request.lang)


@endpoint("GET")
def long_term(request, s):
    return extras_actions.long_term(s, request.lang)
