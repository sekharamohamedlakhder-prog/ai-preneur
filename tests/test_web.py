"""Web app tests: pages, the onboarding flow, the JSON API, owner isolation.
Run: python manage.py test tests
"""
import json
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from backend import actions
from backend.models import Shop

YESTERDAY = date.today() - timedelta(days=1)


class Pages(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("load_demo", stdout=open("nul" if __import__("os").name == "nt" else "/dev/null", "w"))
        cls.green = Shop.objects.get(name="Green Store (example)")

    def setUp(self):
        self.client.login(username="demo", password="demo1234")

    def test_every_page_every_language(self):
        s = self.green.id
        line = self.green.transactions.filter(status="planned").first().id
        names = ["forecast", "bills", "sales", "import", "settings", "lab", "late", "chase", "spend", "long"]
        for lang in ("en", "fr", "ar"):
            for n in names:
                r = self.client.get(reverse(n, args=[s]), {"lang": lang})
                self.assertEqual(r.status_code, 200, f"{n} {lang}")
                self.assertContains(r, 'class="q"')           # every page has a "?" help button
            for u in ("shops", "results", "shop_new"):
                self.assertEqual(self.client.get(reverse(u), {"lang": lang}).status_code, 200)
            r = self.client.get(reverse("lab", args=[s]), {"go": 1, "all": 1, "lang": lang})
            self.assertEqual(r.status_code, 200)
            r = self.client.get(reverse("late", args=[s]), {"row": line, "days": 10, "lang": lang})
            self.assertEqual(r.status_code, 200)

    def test_green_store_answer_on_screen(self):
        r = self.client.get(reverse("forecast", args=[self.green.id]))
        self.assertContains(r, "Danger")
        self.assertContains(r, "31,000 DA")
        self.assertContains(r, "50,000 DA")                  # the cushion is shown next to the warning
        self.assertNotContains(r, "WhatsApp")

    def test_one_shop_goes_straight_to_forecast(self):
        r = self.client.get("/")
        self.assertRedirects(r, reverse("forecast", args=[self.green.id]), fetch_redirect_response=False)

    def test_sales_entry_updates_forecast(self):
        before = actions.forecast(self.green)["forecast"]["cash_tonight"]
        day = actions.next_sales_day(self.green)
        r = self.client.post(reverse("sales", args=[self.green.id]), {"day": day.isoformat(), "amount": "4000"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(actions.forecast(self.green)["forecast"]["cash_tonight"], before + 4000)
        # entering the same day again replaces it
        self.client.post(reverse("sales", args=[self.green.id]), {"day": day.isoformat(), "amount": "1000"})
        self.assertEqual(actions.forecast(self.green)["forecast"]["cash_tonight"], before + 1000)

    def test_bill_add_paid_delete(self):
        s = self.green.id
        due = (date.fromisoformat(actions.forecast(self.green)["forecast"]["today"]) + timedelta(days=5)).isoformat()
        self.client.post(reverse("bills", args=[s]), {"action": "add", "kind": "bill", "what": "Test bill", "amount": "7000", "due": due})
        line = self.green.transactions.get(what="Test bill")
        self.assertEqual((line.money_out, line.status, line.type), (7000, "planned", "bill"))
        self.client.post(reverse("bills", args=[s]), {"action": "paid", "id": line.id})
        line.refresh_from_db()
        self.assertEqual(line.status, "done")
        self.client.post(reverse("bills", args=[s]), {"action": "delete", "id": line.id})
        self.assertFalse(self.green.transactions.filter(what="Test bill").exists())

    def test_bad_amount_is_refused(self):
        r = self.client.post(reverse("bills", args=[self.green.id]),
                             {"action": "add", "kind": "bill", "what": "X", "amount": "-5", "due": "2027-01-01"}, follow=True)
        self.assertContains(r, "The amount must be above 0.")

    def test_import_french_bank_file(self):
        shop = Shop.objects.create(owner=User.objects.get(username="demo"), name="Jury shop")
        lines = ["Date;Libellé;Débit;Crédit", "01/09/2026;Solde initial;;80 000,00"]
        for d in range(2, 31):
            lines.append(f"{d:02d}/09/2026;Ventes;;5 500,00")
        lines += ["15/09/2026;Loyer;40 000,00;", "32/09/2026;Ligne cassée;100;"]
        f = SimpleUploadedFile("releve.csv", "\n".join(lines).encode("utf-8"))
        r = self.client.post(reverse("import", args=[shop.id]), {"file": f})
        self.assertRedirects(r, reverse("import_map", args=[shop.id]), fetch_redirect_response=False)
        self.client.post(reverse("import_map", args=[shop.id]), {"amount_mode": "two", "m_date": "0", "m_what": "1",
                                                                 "m_money_out": "2", "m_money_in": "3", "date_order": "day"})
        self.assertContains(self.client.get(reverse("import_check", args=[shop.id])), "32/09/2026")
        r = self.client.post(reverse("import_check", args=[shop.id]), {"save": "1", "mode": "replace", "drop_dup": "1"})
        self.assertRedirects(r, reverse("forecast", args=[shop.id]), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("forecast", args=[shop.id])).status_code, 200)

    def test_import_bad_file_no_crash(self):
        f = SimpleUploadedFile("bad.csv", b"foo,bar\n1,2\n")
        self.client.post(reverse("import", args=[self.green.id]), {"file": f})
        r = self.client.post(reverse("import_map", args=[self.green.id]), {"amount_mode": "one", "m_date": "-1"}, follow=True)
        self.assertEqual(r.status_code, 200)


class NewShop(TestCase):
    """A new shop: first balance, then bills. No sales yet: forecast = balance + planned in/out."""

    def setUp(self):
        self.user = User.objects.create_user("sa3id", password="pass12345")
        self.client.login(username="sa3id", password="pass12345")

    def test_first_balance_then_bills(self):
        r = self.client.post(reverse("shop_new"), {"name": "Sa3id shop", "balance": "100000", "cushion": "30000", "language": "fr"})
        shop = Shop.objects.get(name="Sa3id shop")
        self.assertRedirects(r, reverse("bills", args=[shop.id]), fetch_redirect_response=False)
        fc = actions.forecast(shop)["forecast"]
        self.assertEqual(fc["cash_tonight"], 100000)
        self.assertEqual(fc["today"], YESTERDAY.isoformat())
        due = (YESTERDAY + timedelta(days=10)).isoformat()
        self.client.post(reverse("bills", args=[shop.id]), {"action": "add", "kind": "bill", "what": "Loyer", "amount": "80000", "due": due})
        self.client.post(reverse("bills", args=[shop.id]), {"action": "add", "kind": "income", "what": "Client Ali", "amount": "5000", "due": due})
        fc = actions.forecast(shop)["forecast"]
        self.assertEqual(fc["expected"][-1], 100000 - 80000 + 5000)   # simple sum the jury can check
        self.assertEqual(fc["status"], "danger")                       # 25,000 < 30,000 cushion
        r = self.client.get(reverse("forecast", args=[shop.id]))
        self.assertContains(r, "Pour commencer")                      # setup checklist, in the shop language

    def test_no_balance_goes_to_settings(self):
        shop = Shop.objects.create(owner=self.user, name="Empty")
        r = self.client.get(reverse("forecast", args=[shop.id]))
        self.assertRedirects(r, reverse("settings", args=[shop.id]), fetch_redirect_response=False)

    def test_other_owner_shop_is_hidden(self):
        call_command("load_demo", stdout=open("nul" if __import__("os").name == "nt" else "/dev/null", "w"))
        green = Shop.objects.get(name="Green Store (example)")
        self.assertEqual(self.client.get(reverse("forecast", args=[green.id])).status_code, 404)
        self.assertEqual(self.client.get(f"/api/shops/{green.id}/forecast").status_code, 404)


class Api(TestCase):
    def setUp(self):
        call_command("load_demo", stdout=open("nul" if __import__("os").name == "nt" else "/dev/null", "w"))
        self.green = Shop.objects.get(name="Green Store (example)")
        self.c = Client(enforce_csrf_checks=True)

    def _csrf(self):
        return self.c.get("/api/csrf").json()["csrfToken"]

    def _post(self, url, body):
        return self.c.post(url, json.dumps(body), content_type="application/json", HTTP_X_CSRFTOKEN=self._csrf())

    def test_login_required(self):
        self.assertEqual(self.c.get("/api/shops").status_code, 401)

    def test_csrf_required(self):
        r = self.c.post("/api/login", json.dumps({"username": "demo", "password": "demo1234"}), content_type="application/json")
        self.assertEqual(r.status_code, 403)

    def test_full_flow(self):
        self.assertEqual(self._post("/api/login", {"username": "demo", "password": "demo1234"}).status_code, 200)
        shops = self.c.get("/api/shops").json()
        self.assertEqual(shops[0]["status"], "danger")
        f = self.c.get(f"/api/shops/{self.green.id}/forecast?lang=ar").json()
        self.assertEqual(f["forecast"]["lowest"]["expected"], 31000)
        self.assertIn("31,000", f["text"]["main"])
        # a new shop from the API, then a bill
        s = self._post("/api/shops", {"name": "API shop", "first_balance": 60000, "cushion": 10000}).json()
        due = (YESTERDAY + timedelta(days=3)).isoformat()
        line = self._post(f"/api/shops/{s['id']}/lines", {"kind": "bill", "what": "Rent", "amount": 20000, "due": due}).json()
        self.assertEqual(self.c.get(f"/api/shops/{s['id']}/forecast").json()["forecast"]["expected"][-1], 40000)
        self.assertEqual(self._post(f"/api/shops/{s['id']}/lines/{line['id']}/paid", {}).json()["status"], "done")
        r = self._post(f"/api/shops/{s['id']}/sales", {"day": date.today().isoformat(), "amount": 3000})
        self.assertEqual(r.json()["recent"][0]["amount"], 3000)
        r = self._post(f"/api/shops/{s['id']}/lines", {"kind": "bill", "what": "", "amount": 5, "due": due})
        self.assertEqual((r.status_code, r.json()["error"]), (400, "Please enter a name."))
        # extras and proof
        for u in ("extras/who-to-chase", "extras/long-term", "extras/safe-to-spend", "test-lab"):
            self.assertEqual(self.c.get(f"/api/shops/{self.green.id}/{u}").status_code, 200, u)
        line = self.green.transactions.filter(status="planned", type="customer").first()
        j = self.c.get(f"/api/shops/{self.green.id}/extras/late-payment?line={line.id}&never=1").json()
        self.assertTrue(j["ok"])
        self.assertEqual(self.c.get("/api/model-results").json()["recomputed"]["days"], 13500)
