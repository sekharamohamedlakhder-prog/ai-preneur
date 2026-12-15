"""Web app tests. Run: python manage.py test shops"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Membership, Shop, Transaction

PAGES = ["owner", "details", "bills", "late", "chase", "spend", "today", "enter", "scan", "long", "reliable", "lab",
         "import", "settings"]


class WebApp(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("load_demo", verbosity=0)

    def setUp(self):
        self.green = Shop.objects.get(name="Green Store (example)")
        self.bakery = Shop.objects.get(name="Atlas Bakery (example)")

    def login(self, user):
        self.assertTrue(self.client.login(username=user, password="demo1234"))

    def test_every_page_every_language(self):
        self.login("demo")
        for shop in (self.green, self.bakery):
            for lang in ("en", "fr", "ar"):
                for p in PAGES:
                    r = self.client.get(reverse(p, args=[shop.id]) + f"?lang={lang}")
                    self.assertEqual(r.status_code, 200, f"{shop} {p} {lang}")
        for url in ("shops", "bank", "reliable_global"):
            self.assertEqual(self.client.get(reverse(url)).status_code, 200)

    def test_green_store_numbers_on_screen(self):
        self.login("demo")
        r = self.client.get(reverse("owner", args=[self.green.id]) + "?lang=en")
        self.assertContains(r, "Danger")
        self.assertContains(r, "31,000 DA")
        self.assertContains(r, "Shop rent")
        self.assertContains(r, "50,000 DA")             # cushion shown
        self.assertContains(r, "Example data, not a real shop")

    def test_late_payment_json(self):
        self.login("demo")
        t = Transaction.objects.get(shop=self.green, what="School canteen order", status="planned")
        r = self.client.get(reverse("late", args=[self.green.id]), {"row": t.id, "days": 0, "format": "json"}).json()
        self.assertEqual(r["compare"]["lowest_after"], 56000)
        r = self.client.get(reverse("late", args=[self.green.id]), {"row": t.id, "never": 1, "format": "json"}).json()
        self.assertEqual((r["compare"]["lowest_after"], r["compare"]["days_under_after"]), (26000, 11))

    def test_helper_sees_only_today_and_enter(self):
        self.login("helper")
        self.assertEqual(self.client.get(reverse("today", args=[self.green.id])).status_code, 200)
        self.assertEqual(self.client.get(reverse("enter", args=[self.green.id])).status_code, 200)
        for p in ("owner", "details", "bills", "settings", "import", "lab"):
            r = self.client.get(reverse(p, args=[self.green.id]))
            self.assertRedirects(r, reverse("today", args=[self.green.id]), fetch_redirect_response=False)

    def test_adviser_read_only(self):
        self.login("bank")
        self.assertEqual(self.client.get(reverse("bank")).status_code, 200)
        self.assertEqual(self.client.get(reverse("owner", args=[self.green.id])).status_code, 200)
        r = self.client.post(reverse("bills", args=[self.green.id]), {"action": "delete", "id": 1})
        self.assertEqual(r.status_code, 403)

    def test_manager_cannot_manage_people_or_wipe(self):
        self.login("anis")
        for a in ("wipe", "member"):
            r = self.client.post(reverse("settings", args=[self.green.id]), {"action": a, "username": "x", "role": "owner"})
            self.assertIn(r.status_code, (302, 403))
        self.assertFalse(Membership.objects.filter(user__username="x").exists())
        self.assertTrue(Transaction.objects.filter(shop=self.green).exists())

    def test_enter_today_updates_forecast(self):
        self.login("helper")
        n = Transaction.objects.filter(shop=self.green).count()
        self.client.post(reverse("enter", args=[self.green.id]), {"day": "2026-12-14", "sales": "12000", "spending": "7000"})
        self.assertEqual(Transaction.objects.filter(shop=self.green).count(), n + 2)
        self.login("demo")
        r = self.client.get(reverse("owner", args=[self.green.id]) + "?lang=en")
        self.assertContains(r, "80,000 DA")             # 75,000 + 12,000 - 7,000

    def test_lab_reveal(self):
        self.login("demo")
        shop = Shop.objects.get(name="Test shop easy 01 (example)")
        r = self.client.get(reverse("lab", args=[shop.id]), {"go": 1, "t": "2026-10-11", "all": 1})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Really happened")

    def test_import_french_bank_file(self):
        self.login("demo")
        shop = Shop.objects.create(name="Jury shop")
        shop.members.create(user=self._user("demo"), role="owner")
        lines = ["Date;Libellé;Débit;Crédit"] + ["01/09/2026;Solde initial;;80 000,00"]
        for d in range(2, 31):
            lines.append(f"{d:02d}/09/2026;Ventes;;12 000,00")
            lines.append(f"{d:02d}/09/2026;Achats divers;6 500,00;")
        lines.append("15/09/2026;Loyer;40 000,00;")
        lines.append("32/09/2026;Ligne cassée;100;")
        f = SimpleUploadedFile("releve.csv", "\n".join(lines).encode("utf-8"))
        r = self.client.post(reverse("import", args=[shop.id]), {"file": f})
        self.assertRedirects(r, reverse("import_map", args=[shop.id]), fetch_redirect_response=False)
        r = self.client.get(reverse("import_map", args=[shop.id]))
        self.assertEqual(r.status_code, 200)
        r = self.client.post(reverse("import_map", args=[shop.id]),
                             {"amount_mode": "two", "m_date": "0", "m_what": "1", "m_money_out": "2", "m_money_in": "3",
                              "date_order": "day", "opening_cash": "0"})
        r = self.client.get(reverse("import_check", args=[shop.id]))
        self.assertContains(r, "32/09/2026")             # the bad line is reported with its line number
        r = self.client.post(reverse("import_check", args=[shop.id]), {"save": "1", "mode": "replace", "drop_dup": "1"})
        self.assertRedirects(r, reverse("owner", args=[shop.id]), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("owner", args=[shop.id])).status_code, 200)

    def test_import_missing_column_no_crash(self):
        self.login("demo")
        f = SimpleUploadedFile("bad.csv", b"foo,bar\n1,2\n")
        r = self.client.post(reverse("import", args=[self.green.id]), {"file": f})
        r = self.client.post(reverse("import_map", args=[self.green.id]), {"amount_mode": "one", "m_date": "-1"}, follow=True)
        self.assertEqual(r.status_code, 200)

    def _user(self, name):
        from django.contrib.auth.models import User
        return User.objects.get(username=name)
