from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("signup/", views.signup, name="signup"),
    path("shops/", views.shops, name="shops"),
    path("shops/new/", views.shop_new, name="shop_new"),
    path("shops/demo/", views.try_demo, name="try_demo"),
    path("bank/", views.bank, name="bank"),
    path("reliable/", views.reliable_global, name="reliable_global"),
    path("s/<int:sid>/", views.owner, name="owner"),
    path("s/<int:sid>/details/", views.details, name="details"),
    path("s/<int:sid>/bills/", views.bills, name="bills"),
    path("s/<int:sid>/bills/<int:tid>/", views.bill_edit, name="bill_edit"),
    path("s/<int:sid>/late/", views.late, name="late"),
    path("s/<int:sid>/chase/", views.chase, name="chase"),
    path("s/<int:sid>/spend/", views.spend, name="spend"),
    path("s/<int:sid>/today/", views.today, name="today"),
    path("s/<int:sid>/enter/", views.enter, name="enter"),
    path("s/<int:sid>/scan/", views.scan, name="scan"),
    path("s/<int:sid>/long/", views.long_term, name="long"),
    path("s/<int:sid>/reliable/", views.reliable, name="reliable"),
    path("s/<int:sid>/lab/", views.lab, name="lab"),
    path("s/<int:sid>/import/", views.import_upload, name="import"),
    path("s/<int:sid>/import/map/", views.import_map, name="import_map"),
    path("s/<int:sid>/import/check/", views.import_check, name="import_check"),
    path("s/<int:sid>/import/<int:bid>/undo/", views.import_undo, name="import_undo"),
    path("s/<int:sid>/export.csv", views.export, name="export"),
    path("s/<int:sid>/settings/", views.shop_settings, name="settings"),
]
