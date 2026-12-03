import logging
from decimal import ROUND_DOWN, Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.accounts import audit
from apps.accounts.exceptions import BusinessRuleError
from apps.common.money import kes
from apps.farmers.models import Farmer
from apps.ledger.models import LedgerEntry
from apps.notifications.services import queue_sms

from .models import Payment, PaymentAttempt, PayRun

log = logging.getLogger(__name__)


def reserved_amount(farmer):
    """Money already promised in open payments that has not yet left the account."""
    return Payment.objects.filter(farmer=farmer, status__in=Payment.OPEN).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")


def payable_for(farmer, period_end):
    """Credits count up to period_end; anything that reduces the balance (deductions,
    advances, negative adjustments, payments) counts whatever its date, because that
    money has already left. Open payments are subtracted so no shilling is promised twice."""
    by_type = {}
    payable = Decimal("0.00")
    for e in LedgerEntry.objects.filter(farmer=farmer).values("entry_type", "amount", "entry_date"):
        if e["amount"] > 0 and e["entry_date"] > period_end:
            continue
        by_type[e["entry_type"]] = by_type.get(e["entry_type"], Decimal("0.00")) + e["amount"]
        payable += e["amount"]
    balance = payable
    return payable - reserved_amount(farmer), balance, by_type


def create_pay_run(*, organization, user, period_start, period_end, note="", request=None):
    """Draft run: every active farmer whose payable balance up to period_end reaches the
    minimum payout gets one payment. Amounts are whole shillings (M-Pesa B2C takes
    integers); cents and balances under the minimum carry forward."""
    if period_end < period_start:
        raise BusinessRuleError("period_end must be on or after period_start.", "period_end")
    if period_end > timezone.localdate():
        raise BusinessRuleError("A pay run cannot cover future dates.", "period_end")
    min_payout = max(organization.min_payout, Decimal(settings.MPESA["MIN_PER_TRANSACTION"]))
    max_payout = Decimal(settings.MPESA["MAX_PER_TRANSACTION"])

    with transaction.atomic():
        # Serialise pay-run creation per organisation so two drafts cannot both claim a balance.
        list(type(organization).objects.select_for_update().filter(pk=organization.pk))
        run = PayRun.objects.create(
            organization=organization,
            period_start=period_start,
            period_end=period_end,
            min_payout=min_payout,
            note=note,
            created_by=user,
        )
        total = Decimal("0.00")
        carried = 0
        farmers = Farmer.objects.filter(organization=organization, status=Farmer.Status.ACTIVE)
        for farmer in farmers.iterator():
            payable, balance, by_type = payable_for(farmer, period_end)
            amount = min(payable, max_payout).quantize(Decimal("1"), rounding=ROUND_DOWN)
            if amount < min_payout:
                if payable > 0:
                    carried += 1
                continue
            Payment.objects.create(
                organization=organization,
                pay_run=run,
                farmer=farmer,
                amount=amount,
                phone=farmer.mpesa_phone,
                breakdown={
                    "balance": str(balance),
                    "carried_forward": str(payable - amount),
                    **{k: str(v) for k, v in by_type.items()},
                },
            )
            total += amount
        if total == 0:
            transaction.set_rollback(True)
            raise BusinessRuleError("No farmer has a balance at or above the minimum payout for this period.")
        run.total = total
        run.save(update_fields=["total"])
        audit.record("create", run, user=user, request=request, after={**audit.snapshot(run), "carried_forward_farmers": carried})
    return run


def approve_pay_run(*, pay_run, user, request=None):
    with transaction.atomic():
        run = PayRun.objects.select_for_update().get(pk=pay_run.pk)
        if run.status != PayRun.Status.DRAFT:
            raise BusinessRuleError(f"Only draft pay runs can be approved; this one is {run.status}.")
        if run.created_by_id == user.id:
            raise PermissionError("A pay run must be approved by someone other than the person who created it.")
        run.status = PayRun.Status.APPROVED
        run.approved_by = user
        run.approved_at = timezone.now()
        run.save(update_fields=["status", "approved_by", "approved_at"])
        audit.record("approve", run, user=user, request=request)
    return run


def cancel_pay_run(*, pay_run, user, reason, request=None):
    with transaction.atomic():
        run = PayRun.objects.select_for_update().get(pk=pay_run.pk)
        if run.status not in (PayRun.Status.DRAFT, PayRun.Status.APPROVED):
            raise BusinessRuleError("Only draft or approved pay runs that have not started can be cancelled.")
        before = audit.snapshot(run)
        run.status = PayRun.Status.CANCELLED
        run.note = f"{run.note} | cancelled: {reason}".strip(" |")[:255]
        run.save(update_fields=["status", "note"])
        run.payments.filter(status=Payment.Status.PENDING).update(status=Payment.Status.CANCELLED)
        audit.record("cancel", run, user=user, request=request, before=before, after=audit.snapshot(run))
    return run


def _enqueue(payment_ids):
    from .tasks import send_payment

    for pid in payment_ids:
        send_payment.delay(pid)


def execute_pay_run(*, pay_run, user, request=None):
    """Approved -> processing. Idempotent: calling it again on a run that is already
    processing does nothing and returns the run."""
    with transaction.atomic():
        run = PayRun.objects.select_for_update().get(pk=pay_run.pk)
        if run.status in (PayRun.Status.PROCESSING, PayRun.Status.COMPLETED, PayRun.Status.PARTIALLY_FAILED):
            return run
        if run.status != PayRun.Status.APPROVED:
            raise BusinessRuleError("The pay run must be approved before it is executed.")
        run.status = PayRun.Status.PROCESSING
        run.executed_by = user
        run.executed_at = timezone.now()
        run.save(update_fields=["status", "executed_by", "executed_at"])
        ids = list(run.payments.filter(status=Payment.Status.PENDING).values_list("id", flat=True))
        run.payments.filter(id__in=ids).update(status=Payment.Status.QUEUED)
        audit.record("execute", run, user=user, request=request)
        transaction.on_commit(lambda: _enqueue(ids))
    return run


def retry_failed(*, pay_run, user, request=None):
    with transaction.atomic():
        run = PayRun.objects.select_for_update().get(pk=pay_run.pk)
        if run.status not in (PayRun.Status.PARTIALLY_FAILED, PayRun.Status.PROCESSING):
            raise BusinessRuleError("Only a processing or partially failed pay run has failed payments to retry.")
        failed = list(run.payments.select_related("farmer").filter(status=Payment.Status.FAILED))
        if not failed:
            raise BusinessRuleError("There are no failed payments in this run.")
        ids = []
        for p in failed:
            # The farmer's phone may have been corrected since the first attempt.
            p.phone = p.farmer.mpesa_phone
            p.status = Payment.Status.QUEUED
            p.save(update_fields=["phone", "status", "updated_at"])
            ids.append(p.id)
        run.status = PayRun.Status.PROCESSING
        run.save(update_fields=["status"])
        audit.record("retry", run, user=user, request=request, after={"payment_ids": ids})
        transaction.on_commit(lambda: _enqueue(ids))
    return run


def submit_payment(payment_id):
    """Worker step. Locks the row and only proceeds from `queued`, so a duplicated
    Celery message or a double click can never send the same money twice."""
    from .mpesa import get_client

    with transaction.atomic():
        p = Payment.objects.select_for_update().select_related("pay_run", "farmer").filter(pk=payment_id).first()
        if p is None or p.status != Payment.Status.QUEUED:
            return None
        p.attempts += 1
        p.originator_conversation_id = f"SP-{p.idempotency_key.hex[:20]}-{p.attempts}"
        p.status = Payment.Status.SENT
        p.sent_at = timezone.now()
        p.conversation_id = ""
        p.result_code = ""
        p.result_desc = ""
        p.save()

    client = get_client()
    result = client.b2c(
        originator_conversation_id=p.originator_conversation_id,
        phone=p.phone,
        amount=p.amount,
        remarks=f"Produce payment {p.pay_run.period_start:%d %b}-{p.pay_run.period_end:%d %b}",
        occasion=p.farmer.farmer_code,
    )
    PaymentAttempt.objects.create(
        payment=p,
        kind="request",
        originator_conversation_id=p.originator_conversation_id,
        payload={"accepted": result.accepted, "code": result.response_code, "desc": result.description, "raw": result.raw},
    )
    with transaction.atomic():
        p = Payment.objects.select_for_update().get(pk=p.pk)
        if p.status != Payment.Status.SENT:
            return p  # a fast callback already settled it
        if result.accepted:
            p.conversation_id = result.conversation_id
            p.result_desc = result.description[:255]
        elif result.definitive:
            p.status = Payment.Status.FAILED
            p.result_code = result.response_code
            p.result_desc = result.description[:255] or "Rejected by M-Pesa"
            p.completed_at = timezone.now()
        else:
            p.result_desc = f"Awaiting callback ({result.description})"[:255]
        p.save()
        _refresh_run_status(p.pay_run_id)
    return p


def _param(result, key):
    for item in (result.get("ResultParameters") or {}).get("ResultParameter", []) or []:
        if item.get("Key") == key:
            return item.get("Value")
    return None


def handle_result(payload, *, kind="result"):
    """Apply a Daraja ResultURL or QueueTimeOutURL body. Safe to call twice."""
    result = payload.get("Result") or {}
    ocid = result.get("OriginatorConversationID", "")
    conversation_id = result.get("ConversationID", "")
    with transaction.atomic():
        p = (
            Payment.objects.select_for_update()
            .select_related("farmer", "pay_run", "organization")
            .filter(originator_conversation_id=ocid)
            .first()
        )
        if p is None:
            log.warning("M-Pesa %s for unknown OriginatorConversationID %s", kind, ocid)
            return None
        PaymentAttempt.objects.create(payment=p, kind=kind, originator_conversation_id=ocid, payload=payload)
        if p.conversation_id and conversation_id and p.conversation_id != conversation_id:
            log.warning("ConversationID mismatch on payment %s", p.id)
            return None
        if p.status != Payment.Status.SENT:
            return p  # already final; duplicate callback
        p.conversation_id = p.conversation_id or conversation_id
        p.completed_at = timezone.now()
        code = str(result.get("ResultCode", ""))
        p.result_code = code
        p.result_desc = (result.get("ResultDesc") or "")[:255]
        if kind == "result" and code == "0":
            p.status = Payment.Status.SUCCESS
            p.mpesa_receipt = result.get("TransactionID") or _param(result, "TransactionReceipt") or ""
            p.save()
            LedgerEntry.objects.create(
                organization=p.organization,
                farmer=p.farmer,
                entry_type=LedgerEntry.Type.PAYMENT,
                amount=-p.amount,
                entry_date=timezone.localdate(),
                ref_type="payment",
                ref_id=str(p.id),
                pay_run=p.pay_run,
                note=f"M-Pesa {p.mpesa_receipt}",
            )
            audit.record("payment", p, after={"status": p.status, "receipt": p.mpesa_receipt, "amount": str(p.amount)})
            _send_payment_sms(p)
        else:
            p.status = Payment.Status.FAILED
            if kind == "timeout":
                p.result_desc = "Request timed out in the M-Pesa queue and was not processed."
            p.save()
            audit.record("payment", p, after={"status": p.status, "code": code, "desc": p.result_desc})
        _refresh_run_status(p.pay_run_id)
    return p


def _send_payment_sms(p):
    from apps.ledger.models import balance

    run = p.pay_run
    b = p.breakdown or {}
    credits = Decimal(b.get("delivery_credit", "0")) + Decimal(b.get("adjustment", "0"))
    deductions = Decimal(b.get("deduction", "0")) + Decimal(b.get("advance", "0"))
    msg = (
        f"{p.organization.sms_signature}: {kes(p.amount)} paid to M-Pesa {p.phone}, ref {p.mpesa_receipt}. "
        f"To {run.period_end:%d/%m}: produce {kes(credits)}, deductions {kes(abs(deductions))}. "
        f"Balance now {kes(balance(p.farmer))}."
    )
    queue_sms(
        organization=p.organization,
        farmer=p.farmer,
        phone=p.phone,
        message=msg,
        purpose="payment_statement",
        ref=("payment", p.id),
    )


def _refresh_run_status(pay_run_id):
    run = PayRun.objects.select_for_update().get(pk=pay_run_id)
    if run.status != PayRun.Status.PROCESSING and run.status != PayRun.Status.PARTIALLY_FAILED:
        return
    statuses = set(run.payments.exclude(status=Payment.Status.CANCELLED).values_list("status", flat=True))
    if statuses & {Payment.Status.QUEUED, Payment.Status.SENT}:
        new = PayRun.Status.PROCESSING
    elif statuses == {Payment.Status.SUCCESS}:
        new = PayRun.Status.COMPLETED
    else:
        new = PayRun.Status.PARTIALLY_FAILED
    if new != run.status:
        run.status = new
        run.save(update_fields=["status"])
