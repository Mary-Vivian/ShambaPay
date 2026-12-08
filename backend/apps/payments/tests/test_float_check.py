"""A pay run is only sent when a recent M-Pesa Account Balance shows enough float."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.payments import services
from apps.payments.models import MpesaBalance, PayRun
from apps.payments.mpesa import parse_account_balance

from .test_payruns import URL, deliver, period


@pytest.fixture
def approved_run(api, org, clerk, accountant, owner, farmer, prices, settings):
    settings.MPESA = {**settings.MPESA, "BALANCE_MAX_AGE_MINUTES": 30, "MOCK_BALANCE": "8000.00"}
    deliver(org, clerk, accountant, farmer)  # KES 8,260 owed
    run_id = api(accountant).post(URL, period(), format="json").data["id"]
    api(owner).post(f"{URL}{run_id}/approve/")
    return run_id


def test_parse_account_balance():
    value = "Working Account|KES|46713.00|46713.00|0.00|0.00&Utility Account|KES|228037.00|228037.00|0.00|0.00&Charges Paid Account|KES|-1540.00|-1540.00|0.00|0.00"
    parsed = parse_account_balance(value)
    assert parsed["Utility Account"] == Decimal("228037.00") and parsed["Working Account"] == Decimal("46713.00")
    assert parse_account_balance("") == {}


@pytest.mark.django_db
def test_execute_needs_a_fresh_float_check_with_enough_money(
    api, accountant, owner, approved_run, settings, django_capture_on_commit_callbacks
):
    url = f"{URL}{approved_run}/execute/"
    r = api(accountant).post(url)
    assert r.status_code == 400 and "Check the M-Pesa float first" in str(r.data)

    # Float is KES 8,000; the run needs 8,260.
    r = api(accountant).post("/api/v1/mpesa/balance/")
    assert r.status_code == 202 and r.data["latest"]["utility_available"] == "8000.00"
    r = api(accountant).post(url)
    assert r.status_code == 400 and "short of" in str(r.data)
    assert PayRun.objects.get(pk=approved_run).status == PayRun.Status.APPROVED

    settings.MPESA = {**settings.MPESA, "MOCK_BALANCE": "50000.00"}
    api(owner).post("/api/v1/mpesa/balance/")
    with django_capture_on_commit_callbacks(execute=True):
        r = api(accountant).post(url)
    assert r.status_code == 200, r.data
    assert PayRun.objects.get(pk=approved_run).status == PayRun.Status.COMPLETED


@pytest.mark.django_db
def test_stale_balance_is_not_trusted(api, accountant, approved_run, settings):
    settings.MPESA = {**settings.MPESA, "MOCK_BALANCE": "50000.00"}
    api(accountant).post("/api/v1/mpesa/balance/")
    MpesaBalance.objects.update(checked_at=timezone.now() - timedelta(minutes=31))
    r = api(accountant).post(f"{URL}{approved_run}/execute/")
    assert r.status_code == 400 and "Check the M-Pesa float first" in str(r.data)


@pytest.mark.django_db
def test_balance_endpoint_roles_and_callback(api, clerk, owner, settings, monkeypatch):
    assert api(clerk).get("/api/v1/mpesa/balance/").status_code == 403
    assert api(owner).get("/api/v1/mpesa/balance/").data["latest"] is None
    settings.MPESA = {**settings.MPESA, "PROVIDER": "daraja"}

    class Accepted:
        accepted, conversation_id, description = True, "AG_B1", ""

    from apps.payments import mpesa

    monkeypatch.setattr(mpesa.DarajaClient, "account_balance", lambda self, **kw: Accepted())
    row = services.request_balance_check(user=owner)
    assert row.checked_at is None and row.conversation_id == "AG_B1"
    from rest_framework.test import APIClient

    body = {
        "Result": {
            "ResultCode": 0,
            "OriginatorConversationID": "unknown-to-us",
            "ConversationID": "AG_B1",
            "ResultParameters": {
                "ResultParameter": [{"Key": "AccountBalance", "Value": "Utility Account|KES|1234.50|1234.50|0.00|0.00"}]
            },
        }
    }
    assert APIClient().post("/api/v1/mpesa/balance/result/cb-token/", body, format="json").status_code == 200
    assert services.latest_balance().utility_available == Decimal("1234.50")
