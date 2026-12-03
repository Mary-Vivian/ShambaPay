from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.accounts.models import AuditLog
from apps.deliveries import services as dsvc
from apps.farmers.models import Farmer
from apps.ledger import services as lsvc
from apps.ledger.models import LedgerEntry, balance
from apps.notifications.models import SmsLog
from apps.payments import services
from apps.payments.models import Payment, PayRun

URL = "/api/v1/payruns/"


def deliver(org, clerk, accountant, farmer, gross="120.50", tare="2.50", days_ago=1):
    import uuid

    d = dsvc.record_delivery(
        organization=org,
        user=clerk,
        data={
            "client_uuid": uuid.uuid4(),
            "farmer": farmer,
            "crop": "avocado",
            "variety": "hass",
            "grade": "grade_1_export",
            "gross_kg": Decimal(gross),
            "tare_kg": Decimal(tare),
            "dry_matter_pct": Decimal("24"),
            "maturity_pass": True,
            "delivered_at": timezone.now() - timedelta(days=days_ago),
        },
    )
    dsvc.approve_delivery(delivery=d, user=accountant)
    return d


def period():
    today = timezone.localdate()
    return {"period_start": str(today - timedelta(days=7)), "period_end": str(today)}


@pytest.fixture
def worked_example(org, clerk, accountant, farmer, prices):
    deliver(org, clerk, accountant, farmer)
    lsvc.add_manual_entry(
        organization=org, user=accountant, farmer=farmer, entry_type="advance", amount=Decimal("1000"), reason="School fees"
    )
    return farmer


@pytest.mark.django_db
def test_full_pay_run_worked_example(api, org, accountant, owner, worked_example, django_capture_on_commit_callbacks):
    farmer = worked_example
    r = api(accountant).post(URL, period(), format="json")
    assert r.status_code == 201, r.data
    run_id = r.data["id"]
    assert r.data["status"] == "draft"
    assert r.data["total"] == "7260.00"
    assert r.data["payments"][0]["amount"] == "7260.00"

    # Creator cannot approve; accountants cannot approve at all.
    assert api(accountant).post(f"{URL}{run_id}/approve/").status_code == 403
    assert api(accountant).post(f"{URL}{run_id}/execute/").status_code == 400  # not approved yet
    r = api(owner).post(f"{URL}{run_id}/approve/")
    assert r.data["status"] == "approved"

    with django_capture_on_commit_callbacks(execute=True):
        r = api(accountant).post(f"{URL}{run_id}/execute/")
    assert r.status_code == 200
    run = PayRun.objects.get(pk=run_id)
    p = run.payments.get()
    assert p.status == Payment.Status.SUCCESS, p.result_desc
    assert p.mpesa_receipt
    assert run.status == PayRun.Status.COMPLETED
    assert balance(farmer) == Decimal("0.00")
    assert LedgerEntry.objects.filter(entry_type="payment", amount=Decimal("-7260.00")).count() == 1
    assert AuditLog.objects.filter(action="payment").exists()
    assert SmsLog.objects.filter(purpose="payment_statement").exists()

    # Executing again does not send again.
    with django_capture_on_commit_callbacks(execute=True):
        api(accountant).post(f"{URL}{run_id}/execute/")
    assert Payment.objects.get(pk=p.pk).attempts == 1


@pytest.mark.django_db
def test_owner_who_created_cannot_approve(api, owner, worked_example):
    run_id = api(owner).post(URL, period(), format="json").data["id"]
    assert api(owner).post(f"{URL}{run_id}/approve/").status_code == 403


@pytest.mark.django_db
def test_minimum_payout_carries_forward(api, org, clerk, accountant, farmer, prices):
    # 1 kg net = KES 70 < 100 minimum
    deliver(org, clerk, accountant, farmer, gross="3.00", tare="2.00")
    r = api(accountant).post(URL, period(), format="json")
    assert r.status_code == 400
    deliver(org, clerk, accountant, farmer, gross="3.00", tare="2.00")
    r = api(accountant).post(URL, period(), format="json")
    assert r.status_code == 201
    assert r.data["total"] == "140.00"


@pytest.mark.django_db
def test_cents_carry_forward_as_whole_shillings(api, org, clerk, accountant, farmer, prices):
    deliver(org, clerk, accountant, farmer, gross="10.55", tare="0.00")  # 738.50
    r = api(accountant).post(URL, period(), format="json")
    assert r.data["total"] == "738.00"


@pytest.mark.django_db
def test_two_drafts_never_claim_the_same_money(api, accountant, worked_example):
    assert api(accountant).post(URL, period(), format="json").status_code == 201
    assert api(accountant).post(URL, period(), format="json").status_code == 400


@pytest.mark.django_db
def test_cancelled_draft_releases_balance(api, accountant, owner, worked_example):
    run_id = api(accountant).post(URL, period(), format="json").data["id"]
    assert api(owner).post(f"{URL}{run_id}/cancel/", {"reason": "Wrong period"}, format="json").data["status"] == "cancelled"
    assert api(accountant).post(URL, period(), format="json").status_code == 201


@pytest.mark.django_db
def test_failed_payment_then_retry_after_phone_fix(
    api, org, clerk, accountant, owner, farmer, prices, django_capture_on_commit_callbacks
):
    Farmer.objects.filter(pk=farmer.pk).update(mpesa_phone="254711000000")
    farmer.refresh_from_db()
    deliver(org, clerk, accountant, farmer)
    run_id = api(accountant).post(URL, period(), format="json").data["id"]
    api(owner).post(f"{URL}{run_id}/approve/")
    with django_capture_on_commit_callbacks(execute=True):
        api(accountant).post(f"{URL}{run_id}/execute/")
    run = PayRun.objects.get(pk=run_id)
    assert run.status == PayRun.Status.PARTIALLY_FAILED
    assert run.payments.get().status == Payment.Status.FAILED
    assert balance(farmer) == Decimal("8260.00")  # nothing left the account

    Farmer.objects.filter(pk=farmer.pk).update(mpesa_phone="254712345678")
    with django_capture_on_commit_callbacks(execute=True):
        r = api(accountant).post(f"{URL}{run_id}/retry-failed/")
    assert r.status_code == 200
    run.refresh_from_db()
    p = run.payments.get()
    assert p.status == Payment.Status.SUCCESS and p.attempts == 2 and p.phone == "254712345678"
    assert run.status == PayRun.Status.COMPLETED
    assert balance(farmer) == Decimal("0.00")


@pytest.mark.django_db
def test_callbacks_require_token_and_are_idempotent(api, org, clerk, accountant, owner, farmer, prices, settings):
    settings.MPESA = {**settings.MPESA, "PROVIDER": "daraja"}
    deliver(org, clerk, accountant, farmer)
    run = services.create_pay_run(
        organization=org, user=accountant, period_start=timezone.localdate() - timedelta(days=7), period_end=timezone.localdate()
    )
    services.approve_pay_run(pay_run=run, user=owner)
    run.status = PayRun.Status.PROCESSING
    run.save()
    p = run.payments.get()
    p.status = Payment.Status.SENT
    p.originator_conversation_id = "SP-test-1"
    p.conversation_id = "AG_123"
    p.attempts = 1
    p.save()
    body = {
        "Result": {
            "ResultType": 0,
            "ResultCode": 0,
            "ResultDesc": "ok",
            "OriginatorConversationID": "SP-test-1",
            "ConversationID": "AG_123",
            "TransactionID": "SKL123ABC",
        }
    }
    from rest_framework.test import APIClient

    anon = APIClient()
    assert anon.post("/api/v1/mpesa/b2c/result/wrong/", body, format="json").status_code == 404
    assert anon.post("/api/v1/mpesa/b2c/result/cb-token/", body, format="json").status_code == 200
    assert anon.post("/api/v1/mpesa/b2c/result/cb-token/", body, format="json").status_code == 200
    assert LedgerEntry.objects.filter(entry_type="payment").count() == 1
    p.refresh_from_db()
    assert p.status == Payment.Status.SUCCESS and p.mpesa_receipt == "SKL123ABC"
    # A forged callback with a mismatched ConversationID is ignored.
    forged = {"Result": {**body["Result"], "ConversationID": "AG_other", "ResultCode": 1}}
    anon.post("/api/v1/mpesa/b2c/result/cb-token/", forged, format="json")
    p.refresh_from_db()
    assert p.status == Payment.Status.SUCCESS


@pytest.mark.django_db
def test_daraja_client_request_shape(settings):
    import responses

    from apps.payments.mpesa import DarajaClient

    cfg = {
        **settings.MPESA,
        "PROVIDER": "daraja",
        "ENVIRONMENT": "sandbox",
        "CONSUMER_KEY": "k",
        "CONSUMER_SECRET": "s",
        "SHORTCODE": "600999",
        "INITIATOR_NAME": "testapi",
        "SECURITY_CREDENTIAL": "cred",
        "CALLBACK_BASE_URL": "https://example.ngrok.app",
    }
    settings.MPESA = cfg
    with responses.RequestsMock() as rs:
        rs.get("https://sandbox.safaricom.co.ke/oauth/v1/generate", json={"access_token": "tok", "expires_in": "3599"})
        rs.post(
            "https://sandbox.safaricom.co.ke/mpesa/b2c/v3/paymentrequest",
            json={
                "ConversationID": "AG_1",
                "OriginatorConversationID": "SP-1",
                "ResponseCode": "0",
                "ResponseDescription": "Accept",
            },
        )
        res = DarajaClient(cfg).b2c(
            originator_conversation_id="SP-1", phone="254712345678", amount=Decimal("7260.00"), remarks="r"
        )
        import json

        sent = json.loads(rs.calls[1].request.body)
        auth = rs.calls[1].request.headers["Authorization"]
    assert res.accepted and res.conversation_id == "AG_1"
    assert sent["Amount"] == 7260 and sent["PartyA"] == "600999" and sent["PartyB"] == "254712345678"
    assert sent["ResultURL"] == "https://example.ngrok.app/api/v1/mpesa/b2c/result/cb-token/"
    assert auth == "Bearer tok"
