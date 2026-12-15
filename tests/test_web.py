"""Web app tests: pages, the onboarding flow, the JSON API, owner isolation.
Run: python manage.py test tests
"""
import json
import shutil
import tempfile
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from backend import actions, jury
from backend.models import ForecastRun, Shop

YESTERDAY = date.today() - timedelta(days=1)

# Bill photos written by the tests go to a throwaway folder, never to the real uploads/.
MEDIA = tempfile.mkdtemp(prefix="cash-assistant-tests-")


def tearDownModule():
    shutil.rmtree(MEDIA, ignore_errors=True)


@override_settings(MEDIA_ROOT=MEDIA)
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
        for question in ("When?", "Lowest cash", "Money missing", "Why?", "What to do", "Cash today"):
            self.assertContains(r, question)

    def test_no_simple_guess_on_any_page(self):
        r = self.client.get(reverse("lab", args=[self.green.id]), {"go": 1, "all": 1, "lang": "en"})
        self.assertContains(r, "Day by day")
        self.assertContains(r, "Average gap 7 days ahead")
        self.assertNotIn("simple guess", r.content.decode().lower())
        r = self.client.get(reverse("results"), {"lang": "en"})
        self.assertContains(r, "12,656 DA")
        self.assertNotIn("simple guess", r.content.decode().lower())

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

    def test_bill_can_be_edited_after_adding(self):
        s = self.green.id
        due = (date.fromisoformat(actions.forecast(self.green)["forecast"]["today"]) + timedelta(days=5)).isoformat()
        self.client.post(reverse("bills", args=[s]),
                         {"action": "add", "kind": "bill", "what": "Typo bill", "amount": "7000", "due": due})
        line = self.green.transactions.get(what="Typo bill")
        later = (date.fromisoformat(due) + timedelta(days=3)).isoformat()
        self.client.post(reverse("bills", args=[s]),
                         {"action": "edit", "id": line.id, "what": "Fixed bill", "amount": "9500", "due": later})
        line.refresh_from_db()
        self.assertEqual((line.what, line.money_out, line.money_in), ("Fixed bill", 9500, 0))
        self.assertEqual(line.due_date.isoformat(), later)
        # the forecast must use the new amount, not the old one
        hit = [p for p in actions.forecast(self.green)["forecast"]["planned"] if p["id"] == line.id]
        self.assertEqual(hit[0]["amount"], -9500)

    def test_edit_keeps_the_side_of_money_expected(self):
        s = self.green.id
        due = (date.fromisoformat(actions.forecast(self.green)["forecast"]["today"]) + timedelta(days=4)).isoformat()
        self.client.post(reverse("bills", args=[s]),
                         {"action": "add", "kind": "income", "what": "A customer", "amount": "1000", "due": due})
        line = self.green.transactions.get(what="A customer")
        self.client.post(reverse("bills", args=[s]),
                         {"action": "edit", "id": line.id, "what": "A customer", "amount": "2500", "due": due})
        line.refresh_from_db()
        self.assertEqual((line.money_in, line.money_out, line.type), (2500, 0, "customer"))

    def test_paid_bill_can_have_its_paid_day_corrected(self):
        s = self.green.id
        line = self.green.transactions.filter(status="done", type="bill").first()
        due = line.due_date.isoformat()
        paid = (line.due_date + timedelta(days=6)).isoformat()
        self.client.post(reverse("bills", args=[s]),
                         {"action": "edit", "id": line.id, "what": line.what,
                          "amount": str(int(line.money_out)), "due": due, "paid_on": paid})
        line.refresh_from_db()
        self.assertEqual((line.status, line.date.isoformat()), ("done", paid))

    def test_bill_photo_round_trip(self):
        s = self.green.id
        due = (date.fromisoformat(actions.forecast(self.green)["forecast"]["today"]) + timedelta(days=5)).isoformat()
        self.client.post(reverse("bills", args=[s]),
                         {"action": "add", "kind": "bill", "what": "Photo bill", "amount": "100", "due": due,
                          "photo": SimpleUploadedFile("facture.png", b"\x89PNG\r\n\x1a\n fake", content_type="image/png")})
        line = self.green.transactions.get(what="Photo bill")
        self.assertTrue(line.photo)
        self.assertEqual(line.photo_name, "facture.png")
        path = line.photo.path
        r = self.client.get(reverse("bill_photo", args=[s, line.id]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        # removing the photo also removes the file from the disk
        self.client.post(reverse("bills", args=[s]), {"action": "photo_delete", "id": line.id})
        line.refresh_from_db()
        self.assertFalse(line.photo)
        self.assertFalse(__import__("os").path.exists(path))

    def test_only_an_image_or_pdf_can_be_attached(self):
        s = self.green.id
        line = self.green.transactions.filter(status="planned").first()
        r = self.client.post(reverse("bills", args=[s]),
                             {"action": "photo", "id": line.id,
                              "photo": SimpleUploadedFile("evil.html", b"<script>", content_type="text/html")},
                             follow=True)
        self.assertContains(r, "must be an image")
        line.refresh_from_db()
        self.assertFalse(line.photo)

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


@override_settings(MEDIA_ROOT=MEDIA)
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

    def test_other_owner_cannot_read_a_bill_photo(self):
        call_command("load_demo", stdout=open("nul" if __import__("os").name == "nt" else "/dev/null", "w"))
        green = Shop.objects.get(name="Green Store (example)")
        line = green.transactions.filter(status="planned").first()
        actions.set_photo(green, line.id, SimpleUploadedFile("bill.png", b"fake", content_type="image/png"))
        url = reverse("bill_photo", args=[green.id, line.id])
        self.assertEqual(self.client.get(url).status_code, 404)        # signed in as someone else
        self.assertEqual(Client().get(url).status_code, 302)           # signed out -> login
        line.refresh_from_db()
        line.drop_photo()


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


class Jury(TestCase):
    """The jury page works without login, saves nothing, and its steps add up to the model's answer."""

    def _post(self, f, lang="en"):
        return self.client.post(f"/api/jury?lang={lang}", json.dumps(f), content_type="application/json")

    def test_page_and_answer_every_language(self):
        for lang in ("en", "fr", "ar"):
            self.assertEqual(self.client.get("/jury/?fill=example", {"lang": lang}).status_code, 200)
            self.client.get("/jury/", {"lang": lang})
            r = self.client.post("/jury/", dict(jury.example(), go="1"))
            self.assertEqual(r.status_code, 302)
            r = self.client.get("/jury/?go=1")
            self.assertContains(r, 'id="answer"')
            self.assertContains(r, "46,000")
        self.assertEqual((Shop.objects.count(), ForecastRun.objects.count()), (0, 0))

    def test_sum_by_hand_equals_model(self):
        j = self._post(jury.example()).json()
        for d in j["steps"]["days"]:
            self.assertAlmostEqual(d["end"], d["expected"], places=1)
        self.assertEqual(j["steps"]["cash"]["today"], 20000 + 132000 - 87000)
        self.assertEqual(j["forecast"]["lowest"]["expected"], 46000)
        self.assertEqual(j["forecast"]["status"], "danger")

    def test_typed_numbers_change_the_answer(self):
        f = dict(jury.example(), b0_amount="50000")
        self.assertEqual(self._post(f).json()["forecast"]["lowest"]["expected"], 56000)
        f = dict(jury.example(), b1_name="rent")          # same name twice: two separate bills
        names = [p["what"] for p in self._post(f).json()["forecast"]["planned"]]
        self.assertIn("Shop rent 2", names)

    def test_only_balance_and_one_bill(self):
        f = dict(jury.empty(), balance="10000", cushion="5000", b0_name="rent", b0_amount="8000",
                 b0_due=date.today().isoformat())
        self.assertEqual(self._post(f).json()["forecast"]["lowest"]["expected"], 2000)

    def test_bad_fields_give_a_message_not_a_crash(self):
        for k, v in [("balance", "abc"), ("balance", ""), ("cushion", "nan"), ("today", "x"), ("today", "0001-01-01"),
                     ("today", "9999-12-31"), ("s3", "-5"), ("b0_amount", "0"), ("b0_due", ""), ("b0_name", "zzz"),
                     ("b0_l1", "400"), ("paid", "inf")]:
            f = dict(jury.example(), **{k: v})
            r = self._post(f)
            self.assertEqual(r.status_code, 400, (k, v))
            self.assertIn(k, [e["field"] for e in r.json()["errors"]])
            self.client.post("/jury/", dict(f, go="1"))
            r = self.client.get("/jury/?go=1")
            self.assertEqual(r.status_code, 200)
            self.assertContains(r, 'class="error"')
        for body in ("[1]", "{bad"):
            self.assertEqual(self.client.post("/api/jury", body, content_type="application/json").status_code, 400)

    def test_every_model_variable_is_shown(self):
        names = {v["name"] for v in self.client.get("/api/jury").json()["variables"]}
        self.assertLessEqual({"H", "N", "K_NEAR", "K_FAR", "WATCH", "DANGER", "MAIN", "MIN_OWN", "LOST_AFTER", "SEED"}, names)


class BillNames(TestCase):
    def test_dropdown_used_names_and_other(self):
        u = User.objects.create_user("o", password="pw12345678")
        self.client.force_login(u)
        shop = actions.create_shop(u, "S", 1000, 0)
        actions.add_planned(shop, "bill", "Wholesaler Ahmed", 100, date.today().isoformat())
        url, base = reverse("bills", args=[shop.id]), {"action": "add", "amount": "10", "due": date.today().isoformat()}
        self.assertContains(self.client.get(url), "<option>Wholesaler Ahmed</option>")
        self.client.post(url, dict(base, kind="bill", what_bill="Shop rent", what_income="Customer order"))
        self.client.post(url, dict(base, kind="income", what_bill="Shop rent", what_income="Customer order"))
        self.client.post(url, dict(base, kind="bill", what_bill="__other__", what_other="Parking"))
        got = set(shop.transactions.values_list("what", "type"))
        self.assertLessEqual({("Shop rent", "bill"), ("Customer order", "customer"), ("Parking", "bill")}, got)
        n = shop.transactions.count()
        self.client.post(url, dict(base, kind="bill", what_bill=""))
        self.assertEqual(shop.transactions.count(), n)
