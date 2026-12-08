from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts import views as accounts
from apps.deliveries.views import DeliveryViewSet
from apps.farmers.views import FarmerViewSet
from apps.ledger.views import LedgerEntryViewSet
from apps.lots.views import BuyerViewSet, LotViewSet
from apps.notifications import views as notifications
from apps.payments import views as payments
from apps.portal import views as portal
from apps.pricing.views import PriceViewSet
from apps.reports import views as reports

router = DefaultRouter(trailing_slash=True)
router.register("collection-points", accounts.CollectionPointViewSet, basename="collection-point")
router.register("users", accounts.UserViewSet, basename="user")
router.register("audit-logs", accounts.AuditLogViewSet, basename="audit-log")
router.register("farmers", FarmerViewSet, basename="farmer")
router.register("prices", PriceViewSet, basename="price")
router.register("deliveries", DeliveryViewSet, basename="delivery")
router.register("ledger/entries", LedgerEntryViewSet, basename="ledger-entry")
router.register("payruns", payments.PayRunViewSet, basename="payrun")
router.register("payments", payments.PaymentViewSet, basename="payment")
router.register("lots", LotViewSet, basename="lot")
router.register("buyers", BuyerViewSet, basename="buyer")
router.register("sms", notifications.SmsLogViewSet, basename="sms")

organization = accounts.OrganizationView.as_view({"get": "retrieve", "patch": "partial_update"})


def health(request):
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


api = [
    path("auth/login/", accounts.LoginView.as_view(), name="login"),
    path("auth/signup/", accounts.SignupView.as_view(), name="signup"),
    path("auth/refresh/", accounts.RefreshView.as_view(), name="refresh"),
    path("auth/me/", accounts.me, name="me"),
    path("organization/", organization, name="organization"),
    path("mpesa/b2c/result/<str:token>/", payments.b2c_result, name="mpesa-result"),
    path("mpesa/b2c/timeout/<str:token>/", payments.b2c_timeout, name="mpesa-timeout"),
    path("mpesa/balance/", payments.mpesa_balance, name="mpesa-balance"),
    path("mpesa/balance/result/<str:token>/", payments.balance_result, name="mpesa-balance-result"),
    path("mpesa/balance/timeout/<str:token>/", payments.balance_timeout, name="mpesa-balance-timeout"),
    path("mpesa/status/result/<str:token>/", payments.status_result, name="mpesa-status-result"),
    path("mpesa/status/timeout/<str:token>/", payments.status_timeout, name="mpesa-status-timeout"),
    path("sms/delivery-report/<str:token>/", notifications.delivery_report, name="sms-delivery-report"),
    path("reports/daily-collection/", reports.daily_collection, name="report-daily-collection"),
    path("reports/payments.csv", reports.payments_csv, name="report-payments-csv"),
    path("reports/dashboard/", reports.dashboard, name="report-dashboard"),
    path("portal/request-code/", portal.request_code, name="portal-request-code"),
    path("portal/verify/", portal.verify_code, name="portal-verify"),
    path("portal/statement/", portal.my_statement, name="portal-statement"),
    path("lots/<int:pk>/traceability.pdf", LotViewSet.as_view({"get": "traceability_pdf"}), name="lot-traceability-pdf"),
    path("", include(router.urls)),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health),
    path("api/v1/", include(api)),
]
