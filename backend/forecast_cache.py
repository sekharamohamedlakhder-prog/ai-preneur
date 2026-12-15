"""The only bridge between the database and the model. The web app never computes money itself.

shop_table(shop)    database lines -> the 7-column table the model reads
get_forecast(shop)  run the model (cached until a line changes)
"""
import csv
import io

import pandas as pd

from extras.categories import guess_category
from model.forecast import COLUMNS, run_forecast
from model.settings import DANGER, H, K_FAR, K_NEAR, MIN_OWN, N, WATCH

from .models import ForecastRun, Transaction

ENGINE_SETTINGS = {"N": N, "H": H, "K_NEAR": K_NEAR, "K_FAR": K_FAR, "WATCH": WATCH, "DANGER": DANGER,
                   "MIN_OWN": MIN_OWN, "model": "forecast_v3 (exam 15 Dec 2026)"}


def shop_table(shop):
    rows = list(Transaction.objects.filter(shop=shop).values(
        "id", "date", "what", "money_in", "money_out", "type", "due_date", "status", "category"))
    if not rows:
        return None
    return pd.DataFrame(rows)


def has_data(shop):
    return Transaction.objects.filter(shop=shop, status="done").exists()


def get_forecast(shop, horizon=H):
    """Cached on (data version, cushion). Each new forecast is saved in ForecastRun.
    The version is read from the database, so a shop object kept in memory never gets an old forecast."""
    shop.data_version = type(shop).objects.filter(pk=shop.pk).values_list("data_version", flat=True).first() or 0
    if horizon == H:
        run = ForecastRun.objects.filter(shop=shop, data_version=shop.data_version, cushion=shop.cushion).first()
        if run:
            return run.result
    table = shop_table(shop)
    if table is None:
        return None
    result = run_forecast(table, shop.cushion, horizon=horizon)
    if horizon == H:
        ForecastRun.objects.create(shop=shop, today=result["today"], cushion=shop.cushion,
                                   data_version=shop.data_version, settings=ENGINE_SETTINGS,
                                   result=result, status=result["status"])
    return result


def export_csv(shop):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(COLUMNS + ["category"])
    for t in Transaction.objects.filter(shop=shop).order_by("date", "id"):
        w.writerow([t.date.isoformat(), t.what, _n(t.money_in), _n(t.money_out), t.type,
                    t.due_date.isoformat() if t.due_date else "", t.status,
                    t.category or guess_category(t.what, t.type, t.money_in, t.money_out)])
    return out.getvalue()


def _n(x):
    return int(x) if float(x).is_integer() else x


def load_table_into_shop(shop, df, batch=None, replace=False):
    """df = 7 columns (+ optional category). Returns number of rows saved."""
    if replace:
        Transaction.objects.filter(shop=shop).delete()
    objs = []
    for r in df.itertuples(index=False):
        due = getattr(r, "due_date")
        cat = getattr(r, "category", "") if hasattr(r, "category") else ""
        objs.append(Transaction(
            shop=shop, date=pd.Timestamp(r.date).date(), what=str(r.what)[:200],
            money_in=float(r.money_in or 0), money_out=float(r.money_out or 0), type=r.type,
            due_date=None if pd.isna(due) else pd.Timestamp(due).date(), status=r.status,
            category=cat if isinstance(cat, str) else "", import_batch=batch))
    Transaction.objects.bulk_create(objs, batch_size=500)
    shop.bump()
    return len(objs)


def load_csv_file(shop, path, replace=True):
    df = pd.read_csv(path, parse_dates=["date", "due_date"])
    if "category" not in df.columns:
        df["category"] = ""
    df["category"] = df["category"].fillna("")
    return load_table_into_shop(shop, df, replace=replace)
