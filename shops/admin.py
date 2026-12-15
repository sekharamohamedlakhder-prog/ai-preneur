from django.contrib import admin

from .models import ForecastRun, ImportBatch, Membership, Shop, Transaction


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "cushion", "currency", "language", "is_example", "data_version")


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "shop", "role")
    list_filter = ("role",)


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("shop", "date", "what", "money_in", "money_out", "type", "due_date", "status", "category")
    list_filter = ("shop", "type", "status")
    search_fields = ("what",)


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ("shop", "file_name", "rows_read", "rows_refused", "created")


@admin.register(ForecastRun)
class ForecastRunAdmin(admin.ModelAdmin):
    list_display = ("shop", "created", "today", "cushion", "status")
    list_filter = ("status",)
