"""Payments whose M-Pesa callback never arrives: automatic Transaction Status Queries,
the needs-review flag and manual resolution."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.farmers.models import Farmer
from apps.ledger.models import LedgerEntry, balance
from apps.payments import services
from apps.payments.models import Payment, PaymentAttempt, PayRun

from .test_payruns import URL, deliver, period


def run_with_lost_callback(api, org, clerk, accountant, owner, farmer, capture, phone="254711000999"):
    """Mock M-Pesa pays a phone ending 999 but never sends the result callback."""
    Farmer.objects.filter(pk=farmer.pk).update(mpesa_phone=phone)
    farmer.refresh_from_db()
    deliver(org, clerk, accountant, farmer)
    run_id = api(accountant).post(URL, period(), format="json").data["id"]
    api(owner).post(f"{URL}{run_id}/approve/")
    with capture(execute=True):
        api(accountant).post(f"{URL}{run_id}/execute/")
    run = PayRun.objects.get(pk=run_id)
    p = run.payments.get()
    assert p.status == Payment.Status.SENT and run.status == PayRun.Status.PROCESSING
    return run, p


def later(minutes):
    return timezone.now() + timedelta(minutes=minutes)


@pytest.mark.django_db
def test_lost_callback_is_settled_by_status_check(
    api, org, clerk, accountant, owner, farmer, prices, django_capture_on_commit_callbacks
):
    run, p = run_with_lost_callback(api, org, clerk, accountant, owner, farmer, django_capture_on_commit_callbacks)

    assert services.check_stuck_payments(now=later(5)) == 0  # too early
    assert services.check_stuck_payments(now=later(16)) == 1
    p.refresh_from_db()
    run.refresh_from_db()
    assert p.status == Payment.Status.SUCCESS and p.mpesa_receipt and p.status_checks == 1
    assert run.status == PayRun.Status.COMPLETED
    assert balance(farmer) == Decimal("0.00")
    assert LedgerEntry.objects.filter(entry_type="payment").count() == 1
    assert PaymentAttempt.objects.filter(payment=p, kind="status_query").count() == 1
    assert services.check_stuck_payments(now=later(60)) == 0  # nothing left to check


@pytest.mark.django_db
def test_declined_status_marks_failed_for_retry(
    api, org, clerk, accountant, owner, farmer, prices, django_capture_on_commit_callbacks, settings
):
    run, p = run_with_lost_callback(api, org, clerk, accountant, owner, farmer, django_capture_on_commit_callbacks)
    # The mock status answer is "Declined" for phones ending 000.
    Payment.objects.filter(pk=p.pk).update(phone="254711000000")
    services.check_stuck_payments(now=later(16))
    p.refresh_from_db()
    run.refresh_from_db()
    assert p.status == Payment.Status.FAILED and "declined" in p.result_desc
    assert run.status == PayRun.Status.PARTIALLY_FAILED
    assert balance(farmer) == Decimal("8260.00")


def status_body(qocid, original_ocid, code=0, tx_status=None, amount=None, receipt=""):
    params = [{"Key": "OriginatorConversationID", "Value": original_ocid}]
    if tx_status:
        params.append({"Key": "TransactionStatus", "Value": tx_status})
    if amount is not None:
        params.append({"Key": "Amount", "Value": amount})
    if receipt:
        params.append({"Key": "ReceiptNo", "Value": receipt})
    return {
        "Result": {
            "ResultType": 0,
            "ResultCode": code,
            "ResultDesc": "ok" if code == 0 else "The transaction could not be found.",
            "OriginatorConversationID": qocid,
            "ConversationID": "AG_Q",
            "TransactionID": receipt,
            "ResultParameters": {"ResultParameter": params},
        }
    }


@pytest.fixture
def daraja_sent_payment(org, clerk, accountant, owner, farmer, prices, settings):
    settings.MPESA = {**settings.MPESA, "PROVIDER": "daraja", "STATUS_CHECK_MAX": 2}
    deliver(org, clerk, accountant, farmer)
    run = services.create_pay_run(
        organization=org, user=accountant, period_start=timezone.localdate() - timedelta(days=7), period_end=timezone.localdate()
    )
    services.approve_pay_run(pay_run=run, user=owner)
    PayRun.objects.filter(pk=run.pk).update(status=PayRun.Status.PROCESSING)
    p = run.payments.get()
    Payment.objects.filter(pk=p.pk).update(
        status=Payment.Status.SENT, originator_conversation_id="SP-x-1", attempts=1, sent_at=timezone.now()
    )
    p.refresh_from_db()
    return p


def fake_query(monkeypatch, calls):
    from apps.payments import mpesa

    def tx_status(self, **kw):
        calls.append(kw)
        return mpesa.SubmitResult(accepted=True, conversation_id="AG_Q", response_code="0")

    monkeypatch.setattr(mpesa.DarajaClient, "transaction_status", tx_status)


@pytest.mark.django_db
def test_unanswered_checks_flag_for_review_then_owner_resolves(api, owner, accountant, farmer, daraja_sent_payment, monkeypatch):
    p = daraja_sent_payment
    calls = []
    fake_query(monkeypatch, calls)
    anon = APIClient()

    assert services.check_stuck_payments(now=later(16)) == 1
    assert calls[0]["original_ocid"] == "SP-x-1"
    p.refresh_from_db()
    # "Not found" keeps waiting; it never marks the payment failed on its own.
    r = anon.post("/api/v1/mpesa/status/result/cb-token/", status_body(p.status_query_ocid, "SP-x-1", code=1), format="json")
    assert r.status_code == 200
    p.refresh_from_db()
    assert p.status == Payment.Status.SENT and "could not be found" in p.result_desc

    assert services.check_stuck_payments(now=later(32)) == 1
    assert services.check_stuck_payments(now=later(48)) == 0  # max reached: flagged instead
    p.refresh_from_db()
    assert p.needs_review and p.status == Payment.Status.SENT
    assert services.check_stuck_payments(now=later(90)) == 0

    url = f"/api/v1/payments/{p.id}/resolve/"
    assert (
        api(accountant).post(url, {"outcome": "success", "receipt": "SKX1", "reason": "On statement"}, format="json").status_code
        == 403
    )
    r = api(owner).post(url, {"outcome": "success", "reason": "On statement"}, format="json")
    assert r.status_code == 400
    r = api(owner).post(url, {"outcome": "success", "receipt": "skx123", "reason": "On M-Pesa statement"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["status"] == "success" and r.data["mpesa_receipt"] == "SKX123" and not r.data["needs_review"]
    assert balance(farmer) == Decimal("0.00")
    assert api(owner).post(url, {"outcome": "failed", "reason": "again"}, format="json").status_code == 400


@pytest.mark.django_db
def test_status_result_with_wrong_amount_needs_review(farmer, daraja_sent_payment, monkeypatch):
    p = daraja_sent_payment
    fake_query(monkeypatch, [])
    services.check_stuck_payments(now=later(16))
    p.refresh_from_db()
    services.handle_status_result(status_body(p.status_query_ocid, "SP-x-1", tx_status="Completed", amount=10, receipt="SK9"))
    p.refresh_from_db()
    assert p.status == Payment.Status.SENT and p.needs_review
    assert balance(farmer) == Decimal("8260.00")


@pytest.mark.django_db
def test_manual_check_status_and_late_real_callback(api, accountant, farmer, daraja_sent_payment, monkeypatch):
    p = daraja_sent_payment
    calls = []
    fake_query(monkeypatch, calls)
    r = api(accountant).post(f"/api/v1/payments/{p.id}/check-status/")
    assert r.status_code == 200 and r.data["status_checks"] == 1 and len(calls) == 1
    # Status says pending; the real B2C callback then arrives and settles it once.
    p.refresh_from_db()
    services.handle_status_result(status_body(p.status_query_ocid, "SP-x-1", tx_status="Authorized"))
    p.refresh_from_db()
    assert p.status == Payment.Status.SENT
    anon = APIClient()
    body = {"Result": {"ResultCode": 0, "ResultDesc": "ok", "OriginatorConversationID": "SP-x-1", "TransactionID": "SKL9"}}
    anon.post("/api/v1/mpesa/b2c/result/cb-token/", body, format="json")
    anon.post(
        "/api/v1/mpesa/status/result/cb-token/",
        status_body(p.status_query_ocid, "SP-x-1", tx_status="Completed", amount=8260, receipt="SKL9"),
        format="json",
    )
    p.refresh_from_db()
    assert p.status == Payment.Status.SUCCESS
    assert LedgerEntry.objects.filter(entry_type="payment").count() == 1
    assert api(accountant).post(f"/api/v1/payments/{p.id}/check-status/").status_code == 400


@pytest.mark.django_db
def test_daraja_status_query_request_shape(settings):
    import json

    import responses

    from apps.payments.mpesa import DarajaClient

    cfg = {
        **settings.MPESA,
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
            "https://sandbox.safaricom.co.ke/mpesa/transactionstatus/v1/query",
            json={"ConversationID": "AG_Q", "ResponseCode": "0"},
        )
        res = DarajaClient(cfg).transaction_status(
            query_ocid="SPQ-1", original_ocid="SP-1", phone="254712345678", amount=Decimal("5")
        )
        sent = json.loads(rs.calls[1].request.body)
    assert res.accepted and res.conversation_id == "AG_Q"
    assert sent["CommandID"] == "TransactionStatusQuery" and sent["OriginalConversationID"] == "SP-1"
    assert sent["PartyA"] == "600999" and sent["IdentifierType"] == "4"
    assert sent["ResultURL"] == "https://example.ngrok.app/api/v1/mpesa/status/result/cb-token/"
