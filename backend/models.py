"""Database tables.

Shop         one shop, owned by one user (the shop owner). Nobody else sees it.
Transaction  one money line. Same 7 columns as the model's input table:
             date, what, money_in, money_out, type, due_date, status
               type   start    = first balance (cash the day the shop starts using the app)
                      daily    = sales of a day
                      bill     = something to pay (rent, supplier, electricity...)
                      customer = money a customer owes the shop
               status done     = already happened
                      planned  = still to come (a bill to pay, money expected)
ImportBatch  one imported file (so an import can be removed in one click).
ForecastRun  cache of the last forecast per shop (pages open instantly).
"""
from django.conf import settings
from django.db import models
from django.db.models import F


class Shop(models.Model):
    LANGS = [("ar", "العربية"), ("fr", "Français"), ("en", "English")]
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="shops")
    name = models.CharField(max_length=120)
    cushion = models.FloatField(default=50000, help_text="Safety cushion: the minimum cash the owner wants to keep")
    currency = models.CharField(max_length=8, default="DA")
    language = models.CharField(max_length=2, choices=LANGS, default="en")
    is_example = models.BooleanField(default=False)
    data_version = models.PositiveIntegerField(default=0, help_text="+1 on every change: the cached forecast is then redone")
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def bump(self):
        Shop.objects.filter(pk=self.pk).update(data_version=F("data_version") + 1)
        self.refresh_from_db(fields=["data_version"])


class ImportBatch(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="imports")
    file_name = models.CharField(max_length=200)
    mapping = models.JSONField(default=dict)
    rows_read = models.PositiveIntegerField(default=0)
    rows_refused = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.file_name} ({self.rows_read} rows)"


class Transaction(models.Model):
    TYPES = [("start", "First balance"), ("daily", "Sales of the day"), ("bill", "Bill to pay"),
             ("customer", "Money expected")]
    STATUS = [("done", "Done"), ("planned", "Planned")]
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="transactions")
    date = models.DateField()
    what = models.CharField(max_length=200)
    money_in = models.FloatField(default=0)
    money_out = models.FloatField(default=0)
    type = models.CharField(max_length=10, choices=TYPES)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=8, choices=STATUS, default="done")
    category = models.CharField(max_length=20, blank=True)
    import_batch = models.ForeignKey(ImportBatch, null=True, blank=True, on_delete=models.CASCADE)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["shop", "date"])]
        ordering = ["date", "id"]

    @property
    def amount(self):
        return self.money_in - self.money_out


class ForecastRun(models.Model):
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="runs")
    created = models.DateTimeField(auto_now_add=True)
    today = models.DateField()
    cushion = models.FloatField()
    data_version = models.PositiveIntegerField()
    settings = models.JSONField(default=dict)
    result = models.JSONField()
    status = models.CharField(max_length=10)

    class Meta:
        ordering = ["-created"]
