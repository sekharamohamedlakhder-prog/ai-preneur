"""python manage.py load_demo [--reset]

Made-up data only:
  - users demo (owner), anis (manager), helper (helper), bank (bank adviser); password demo1234
  - Green Store (example): the handoff example shop
  - Atlas Bakery (example): 14 months, seasons, a late customer, rent every 6 months (long-term pages)
  - 30 test shops (example) up to 13 Nov, with what really happened next (bank view, "How reliable")
"""
import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from shops.models import Membership, Shop
from shops.services import get_forecast, load_csv_file, load_table_into_shop

DEMO = settings.BASE_DIR / "demo_data"
PASSWORD = "demo1234"


def bakery_table(seed=7):
    """A made-up bakery, 1 Oct 2025 -> 13 Dec 2026."""
    rng = np.random.default_rng(seed)
    rows = []
    start, today = date(2025, 10, 1), date(2026, 12, 13)
    add = lambda d, what, i, o, t, due=None, st="done": rows.append(  # noqa: E731
        {"date": d, "what": what, "money_in": round(i, -2), "money_out": round(o, -2), "type": t, "due_date": due, "status": st})
    add(start - timedelta(days=1), "Cash at the start (drawer + bank)", 420000, 0, "start")
    ramadan = (date(2026, 2, 18), date(2026, 3, 19))
    d = start
    while d <= today:
        wd = d.weekday()
        base = 26000 if wd != 4 else 14000
        if ramadan[0] <= d <= ramadan[1]:
            base *= 1.45
        if d.month in (7, 8):
            base *= 0.8
        if d.day >= 26 or d.day <= 3:
            base *= 1.1
        growth = 1 + 0.004 * ((d - start).days / 30)
        sales = base * growth * rng.normal(1, 0.08)
        spend = sales * 0.42 * rng.normal(1, 0.06)
        add(d, "Sales of the day", sales, 0, "daily")
        add(d, "Small daily spending", 0, spend, "daily")
        d += timedelta(days=1)
    # flour wholesaler every Sunday, paid 0-3 days late; recent months more expensive
    d = start + timedelta(days=(6 - start.weekday()) % 7)
    while d <= today + timedelta(days=40):
        amount = 82000 * (1.12 if d >= date(2026, 10, 1) else 1.0) * rng.normal(1, 0.05)
        late = int(rng.choice([0, 1, 2, 2, 3]))
        paid = d + timedelta(days=late)
        if paid <= today:
            add(paid, "Flour wholesaler (Grossiste)", 0, amount, "bill", d)
        else:
            add(d, "Flour wholesaler (Grossiste)", 0, amount, "bill", d, "planned")
        d += timedelta(days=7)
    # monthly bills
    m = date(2025, 10, 1)
    while m <= date(2027, 1, 1):
        last = (m.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        for what, amount, due, cat_late in (("Salaries (2 bakers)", 90000, last, [0]),
                                            ("CNAS (social)", 22000, m.replace(day=15), [0, 1]),
                                            ("Electricity (Sonelgaz)", 38000 if m.month in (7, 8, 12, 1) else 26000, m.replace(day=20), [2, 4, 5])):
            late = int(rng.choice(cat_late))
            paid = due + timedelta(days=late)
            if paid <= today:
                add(paid, what, 0, amount, "bill", due)
            elif due <= today + timedelta(days=45):
                add(due, what, 0, amount, "bill", due, "planned")
        m = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
    # rent every 6 months (1 Jan / 1 Jul)
    for due in (date(2026, 1, 1), date(2026, 7, 1)):
        add(due, "Shop rent (6 months)", 0, 360000, "bill", due)
    add(date(2027, 1, 1), "Shop rent (6 months)", 0, 360000, "bill", date(2027, 1, 1), "planned")
    # IFU tax, quarterly
    for due in (date(2026, 1, 20), date(2026, 4, 20), date(2026, 7, 20), date(2026, 10, 20)):
        add(due, "IFU tax", 0, 45000, "bill", due)
    # hotel customer: monthly order, pays 15-25 days late
    m = date(2025, 10, 10)
    while m <= date(2026, 12, 10):
        due = m
        paid = due + timedelta(days=int(rng.integers(15, 26)))
        amount = 120000 * rng.normal(1, 0.05)
        if paid <= today:
            add(paid, "Hotel El Bahia (orders)", amount, 0, "customer", due)
        else:
            add(due, "Hotel El Bahia (orders)", amount, 0, "customer", due, "planned")
        m = (m.replace(day=28) + timedelta(days=4)).replace(day=10)
    add(date(2026, 12, 28), "Cafe Nour (catering)", 65000, 0, "customer", date(2026, 12, 28), "planned")
    df = pd.DataFrame(rows)
    df["category"] = ""
    return df.sort_values(["date", "what"]).reset_index(drop=True)


class Command(BaseCommand):
    help = "Load the made-up demo shops and users."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="delete every shop and the demo users first")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            Shop.objects.all().delete()
            User.objects.filter(username__in=["demo", "anis", "helper", "bank"]).delete()
        elif Shop.objects.filter(is_example=True).exists():
            self.stdout.write("Demo data already there (use --reset to load it again).")
            return
        users = {}
        for name in ("demo", "anis", "helper", "bank"):
            u, created = User.objects.get_or_create(username=name)
            if created or opts["reset"]:
                u.set_password(PASSWORD)
                u.save()
            users[name] = u
        demo, anis, helper, bank = users["demo"], users["anis"], users["helper"], users["bank"]

        green = Shop.objects.create(name="Green Store (example)", city="Algiers", cushion=50000, is_example=True, language="en")
        load_csv_file(green, DEMO / "green_store_simple.csv", user=demo)
        for u, r in ((demo, "owner"), (anis, "manager"), (helper, "helper"), (bank, "adviser")):
            Membership.objects.create(user=u, shop=green, role=r)

        bakery = Shop.objects.create(name="Atlas Bakery (example)", city="Oran", cushion=250000, is_example=True, language="en")
        load_table_into_shop(bakery, bakery_table(), user=demo)
        for u, r in ((demo, "owner"), (anis, "manager"), (bank, "adviser")):
            Membership.objects.create(user=u, shop=bakery, role=r)

        info = {s["name"]: s for s in json.loads((DEMO / "test_shops" / "shops_info.json").read_text())}
        for name in sorted(info):
            s = info[name]
            level, num = name.split("_")
            shop = Shop.objects.create(name=f"Test shop {level} {num} (example)", city=level.title(), cushion=s["cushion"],
                                       is_example=True, truth_file=f"test_shops/{name}_full.csv", language="en")
            load_csv_file(shop, DEMO / "test_shops" / f"{name}_until_13nov.csv", user=demo)
            for u, r in ((bank, "adviser"), (demo, "adviser")):
                Membership.objects.create(user=u, shop=shop, role=r)
        n = 0
        for shop in Shop.objects.all():
            get_forecast(shop)
            n += 1
        self.stdout.write(self.style.SUCCESS(f"Loaded {n} example shops. Log in with demo / {PASSWORD}."))
