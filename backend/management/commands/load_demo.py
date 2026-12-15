"""python manage.py load_demo [--reset]

Made-up data only: user "demo" (password demo1234) with one shop, Green Store (example),
loaded from demo_data/green_store.csv. Small round numbers so the jury can check the forecast by hand.
Safe to run many times.
"""
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from backend.forecast_cache import get_forecast, load_csv_file
from backend.models import Shop

DEMO_FILE = settings.BASE_DIR / "demo_data" / "green_store.csv"
USER, PASSWORD, SHOP = "demo", "demo1234", "Green Store (example)"


class Command(BaseCommand):
    help = "Create the demo user and the Green Store example shop."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the demo user and load it again.")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            User.objects.filter(username=USER).delete()
        user, made = User.objects.get_or_create(username=USER)
        if made:
            user.set_password(PASSWORD)
            user.save()
        shop, made = Shop.objects.get_or_create(owner=user, name=SHOP,
                                                defaults={"cushion": 50000, "is_example": True, "language": "en"})
        if made or not shop.transactions.exists():
            load_csv_file(shop, DEMO_FILE)
        fc = get_forecast(shop)
        self.stdout.write(self.style.SUCCESS(
            f"Demo ready: user {USER}, shop {SHOP}: {fc['status']}, lowest {fc['lowest']['expected']:,.0f} DA on {fc['lowest']['date']}"))
