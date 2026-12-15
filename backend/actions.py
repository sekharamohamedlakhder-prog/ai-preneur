"""Everything a shop owner can do, in one place.

Used by both front ends:
  backend/pages.py  (the HTML pages in frontend/)
  backend/api.py    (the JSON API for a Next.js front end)
so both always behave the same. Errors are raised as UserError with a short English message
(the pages translate it, the API returns it as {"error": ...}).
"""
from datetime import date, timedelta

from django.db import transaction as db_tx

from model import sentences
from model.forecast import run_forecast
from model.settings import H

from .forecast_cache import get_forecast, has_data, shop_table
from .models import ImportBatch, Shop, Transaction

FIRST_BALANCE = "First balance (drawer + bank)"
SALES = "Sales of the day"


class UserError(ValueError):
    pass


def _amount(x, allow_zero=False):
    try:
        v = float(str(x).replace(",", "").replace(" ", ""))
    except (TypeError, ValueError):
        raise UserError("Please enter an amount.")
    if v < 0 or (v == 0 and not allow_zero):
        raise UserError("The amount must be above 0.")
    return v


def _day(x, what="date"):
    if isinstance(x, date):
        return x
    try:
        return date.fromisoformat(str(x)[:10])
    except (TypeError, ValueError):
        raise UserError("Please choose a date.")


# ------------------------------------------------------------------ shop
def create_shop(owner, name, first_balance, cushion, language="en", currency="DA", balance_date=None):
    """A new shop starts with its first balance: the cash the owner has (drawer + bank).
    It is dated yesterday evening, so the sales of today can be added on top."""
    balance = _amount(first_balance, allow_zero=True)
    cushion = _amount(cushion, allow_zero=True)
    with db_tx.atomic():
        shop = Shop.objects.create(owner=owner, name=(name or "My shop").strip()[:120], cushion=cushion,
                                   language=language if language in ("en", "fr", "ar") else "en",
                                   currency=(currency or "DA")[:8])
        set_first_balance(shop, balance, balance_date or date.today() - timedelta(days=1))
    return shop


def first_balance(shop):
    return Transaction.objects.filter(shop=shop, type="start").order_by("date").first()


def set_first_balance(shop, amount, on):
    amount = float(amount)
    on = _day(on)
    with db_tx.atomic():
        Transaction.objects.filter(shop=shop, type="start").delete()
        Transaction.objects.create(shop=shop, date=on, what=FIRST_BALANCE, type="start", status="done",
                                   money_in=max(amount, 0), money_out=max(-amount, 0))


def update_shop(shop, name=None, cushion=None, language=None, currency=None):
    if name:
        shop.name = name.strip()[:120]
    if cushion not in (None, ""):
        shop.cushion = _amount(cushion, allow_zero=True)
    if language in ("en", "fr", "ar"):
        shop.language = language
    if currency:
        shop.currency = currency[:8]
    shop.save()


def wipe(shop):
    Transaction.objects.filter(shop=shop).delete()
    ImportBatch.objects.filter(shop=shop).delete()
    shop.bump()


# ------------------------------------------------------------------ bills and money expected
def add_planned(shop, kind, what, amount, due):
    """kind = "bill" (money out: rent, supplier...) or "income" (money a customer owes the shop)."""
    what = (what or "").strip()
    if not what:
        raise UserError("Please enter a name.")
    amount = _amount(amount)
    due = _day(due)
    income = kind in ("income", "customer")
    return Transaction.objects.create(shop=shop, date=due, due_date=due, what=what[:200], status="planned",
                                      type="customer" if income else "bill",
                                      money_in=amount if income else 0, money_out=0 if income else amount)


def mark_paid(shop, line_id, paid_on=None):
    t = Transaction.objects.filter(shop=shop, pk=line_id, status="planned").first()
    if not t:
        raise UserError("This line does not exist.")
    t.status = "done"
    t.date = _day(paid_on) if paid_on else date.today()
    t.save()
    return t


def delete_line(shop, line_id):
    n, _ = Transaction.objects.filter(shop=shop, pk=line_id).exclude(type="start").delete()
    if not n:
        raise UserError("This line does not exist.")


def planned_lines(fc):
    """The forecast's planned list, sorted by the day the money is expected."""
    return sorted(fc["planned"], key=lambda p: (p["expected_date"] or "9999", p["due"]))


def past_payments(shop, n=15):
    rows = Transaction.objects.filter(shop=shop, status="done", type__in=["bill", "customer"]).order_by("-date")[:n]
    return [{"id": t.id, "what": t.what, "amount": t.amount, "due": t.due_date.isoformat() if t.due_date else None,
             "paid_on": t.date.isoformat(), "days_late": (t.date - t.due_date).days if t.due_date else None}
            for t in rows]


# ------------------------------------------------------------------ sales of the day
def save_sales(shop, day, amount):
    """One line per day. Entering the same day again replaces it."""
    day = _day(day)
    amount = _amount(amount, allow_zero=True)
    with db_tx.atomic():
        Transaction.objects.filter(shop=shop, date=day, type="daily", status="done").delete()
        Transaction.objects.create(shop=shop, date=day, what=SALES, money_in=amount, type="daily", status="done",
                                   category="sales")


def recent_sales(shop, n=10):
    by = {}
    for r in Transaction.objects.filter(shop=shop, type="daily", status="done").order_by("-date")[:n * 3]:
        by[r.date] = by.get(r.date, 0) + r.money_in - r.money_out
    return [{"date": d.isoformat(), "amount": v} for d, v in sorted(by.items(), reverse=True)[:n]]


def next_sales_day(shop):
    last = Transaction.objects.filter(shop=shop, type="daily", status="done").order_by("-date").first()
    d = last.date + timedelta(days=1) if last else date.today()
    return min(d, date.today())


# ------------------------------------------------------------------ the forecast, ready to show
def forecast(shop, lang="en"):
    """Model result + the short sentences + what is coming in the next 7 days."""
    if not has_data(shop):
        return None
    fc = get_forecast(shop)
    text = sentences.owner_sentences(fc, lang, shop.currency)
    return {"forecast": fc, "text": text, "cards": sentences.answer_cards(fc, lang, shop.currency),
            "coming_up": sentences.week_items(fc, 7),
            "few_sales": fc["history_days"] < 28}


def setup_steps(shop):
    """The 3 steps a new owner follows. Shown until all are done."""
    has_bills = Transaction.objects.filter(shop=shop, type__in=["bill", "customer"]).exists()
    has_sales = Transaction.objects.filter(shop=shop, type="daily").exists()
    return {"balance": first_balance(shop) is not None, "bills": has_bills, "sales": has_sales,
            "done": has_bills and has_sales}


def forecast_for(shop, horizon=H):
    return get_forecast(shop) if horizon == H else run_forecast(shop_table(shop), shop.cushion, horizon=horizon)
