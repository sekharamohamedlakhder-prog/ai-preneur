from django.conf import settings
from django.db import models
from django.db.models import F


class Shop(models.Model):
    LANGS = [("ar", "العربية"), ("fr", "Français"), ("en", "English")]
    FORMATS = [("comma", "75,000"), ("space", "75 000"), ("dot", "75.000")]
    name = models.CharField(max_length=120)
    city = models.CharField(max_length=80, blank=True)
    cushion = models.FloatField(default=50000, help_text="Safety cushion: the minimum cash the owner wants to keep")
    currency = models.CharField(max_length=8, default="DA")
    number_format = models.CharField(max_length=8, choices=FORMATS, default="comma")
    language = models.CharField(max_length=2, choices=LANGS, default="en")
    is_example = models.BooleanField(default=False)
    truth_file = models.CharField(max_length=200, blank=True, help_text="Example shops only: file with what really happened")
    ignored_repeating = models.JSONField(default=list, blank=True)
    data_version = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def bump(self):
        Shop.objects.filter(pk=self.pk).update(data_version=F("data_version") + 1)
        self.refresh_from_db(fields=["data_version"])


class Membership(models.Model):
    ROLES = [("owner", "Owner"), ("manager", "Manager"), ("helper", "Helper"), ("adviser", "Bank adviser")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="members")
    role = models.CharField(max_length=10, choices=ROLES)

    class Meta:
        unique_together = [("user", "shop")]

    def __str__(self):
        return f"{self.user} - {self.shop} ({self.role})"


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
    TYPES = [("start", "Cash at the start"), ("daily", "Daily"), ("bill", "Bill"), ("customer", "Customer")]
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
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["shop", "date"])]
        ordering = ["date", "id"]

    @property
    def amount(self):
        return self.money_in - self.money_out


class ForecastRun(models.Model):
    """Every forecast the app showed: fast pages, and a history of what the app said."""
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
