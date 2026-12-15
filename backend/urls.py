from django.contrib.auth import views as auth_views
from django.urls import path

from . import api, pages

S = "s/<int:sid>/"
A = "api/shops/<int:sid>/"

urlpatterns = [
    # ---------------- HTML pages
    path("", pages.home, name="home"),
    path("login/", auth_views.LoginView.as_view(template_name="account/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("signup/", pages.signup, name="signup"),
    path("shops/", pages.shops, name="shops"),
    path("shops/new/", pages.shop_new, name="shop_new"),
    path("shops/demo/", pages.try_demo, name="try_demo"),
    path("results/", pages.results, name="results"),
    path("jury/", pages.jury, name="jury"),
    # main
    path(S, pages.forecast, name="forecast"),
    path(S + "bills/", pages.bills, name="bills"),
    path(S + "bills/<int:line_id>/photo/", pages.bill_photo, name="bill_photo"),
    path(S + "sales/", pages.sales, name="sales"),
    path(S + "import/", pages.import_upload, name="import"),
    path(S + "import/columns/", pages.import_map, name="import_map"),
    path(S + "import/check/", pages.import_check, name="import_check"),
    path(S + "import/<int:bid>/remove/", pages.import_undo, name="import_undo"),
    path(S + "settings/", pages.shop_settings, name="settings"),
    path(S + "download.csv", pages.export, name="export"),
    # proof
    path(S + "test-lab/", pages.lab, name="lab"),
    # extras
    path(S + "extras/late-payment/", pages.extra_late, name="late"),
    path(S + "extras/who-to-chase/", pages.extra_chase, name="chase"),
    path(S + "extras/safe-to-spend/", pages.extra_spend, name="spend"),
    path(S + "extras/long-term/", pages.extra_long, name="long"),
    path(S + "assistant/", pages.assistant, name="assistant"),

    # ---------------- JSON API (docs/API.md)
    path("api/csrf", api.csrf),
    path("api/login", api.api_login),
    path("api/logout", api.api_logout),
    path("api/me", api.me),
    path("api/model-results", api.model_results),
    path("api/jury", api.jury),
    path("api/shops", api.shops),
    path("api/shops/<int:sid>", api.shop),
    path(A + "forecast", api.forecast),
    path(A + "lines", api.lines),
    path(A + "lines/<int:lid>/paid", api.line_paid),
    path(A + "lines/<int:lid>", api.line_delete),
    path(A + "sales", api.sales),
    path(A + "import", api.import_file),
    path(A + "test-lab", api.test_lab),
    path(A + "extras/late-payment", api.late_payment, name="api_late"),
    path(A + "extras/who-to-chase", api.who_to_chase),
    path(A + "extras/safe-to-spend", api.safe_to_spend),
    path(A + "extras/long-term", api.long_term),
]
