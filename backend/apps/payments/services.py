import logging
import uuid
from datetime import timedelta
from decimal import ROUND_DOWN, Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.accounts import audit
from apps.accounts.exceptions import BusinessRuleError
from apps.common.money import kes
from apps.farmers.models import Farmer
from apps.ledger.models import LedgerEntry
from apps.notifications.messages import render
from apps.notifications.services import queue_sms

from .models import MpesaBalance, Payment, PaymentAttempt, PayRun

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


def next_pay_run_forecast(organization, period_end=None):
    """What a pay run up to `period_end` (default today) would send now, computed with
    grouped queries instead of one query per farmer. Same rules as create_pay_run."""
    period_end = period_end or timezone.localdate()
    min_payout = max(organization.min_payout, Decimal(settings.MPESA["MIN_PER_TRANSACTION"]))
    max_payout = Decimal(settings.MPESA["MAX_PER_TRANSACTION"])
    active = Farmer.objects.filter(organization=organization, status=Farmer.Status.ACTIVE).values("id")
    ledger = (
        LedgerEntry.objects.filter(organization=organization, farmer_id__in=active)
        .values("farmer_id")
        .annotate(
            credits=Sum("amount", filter=Q(amount__gt=0, entry_date__lte=period_end)),
            debits=Sum("amount", filter=Q(amount__lt=0)),
        )
    )
    reserved = dict(
        Payment.objects.filter(organization=organization, status__in=Payment.OPEN)
        .values("farmer_id")
        .annotate(t=Sum("amount"))
        .values_list("farmer_id", "t")
    )
    zero = Decimal("0.00")
    total, farmers, carried = zero, 0, zero
    for row in ledger:
        payable = (row["credits"] or zero) + (row["debits"] or zero) - reserved.get(row["farmer_id"], zero)
        amount = min(payable, max_payout).quantize(Decimal("1"), rounding=ROUND_DOWN)
        if amount >= min_payout:
            total += amount
            farmers += 1
            carried += payable - amount
        elif payable > 0:
            carried += payable
    return {"amount": total, "farmers": farmers, "carried_forward": carried, "period_end": period_end, "min_payout": min_payout}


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


# --- M-Pesa float (Utility Account) ---------------------------------------------------


def latest_balance():
    return (
        MpesaBalance.objects.filter(
            shortcode=settings.MPESA["SHORTCODE"], checked_at__isnull=False, utility_available__isnull=False
        )
        .order_by("-checked_at")
        .first()
    )


def request_balance_check(*, user=None, request=None):
    """Ask Safaricom for the shortcode's balances. The answer arrives by callback."""
    from .mpesa import get_client

    row = MpesaBalance.objects.create(
        shortcode=settings.MPESA["SHORTCODE"], query_ocid=f"SPB-{uuid.uuid4().hex[:24]}", requested_by=user
    )
    result = get_client().account_balance(query_ocid=row.query_ocid)
    row.refresh_from_db()
    if row.checked_at is None:
        row.conversation_id = result.conversation_id or ""
        if not result.accepted:
            row.result_desc = (result.description or "M-Pesa did not accept the balance query.")[:255]
        row.save(update_fields=["conversation_id", "result_desc"])
    if user is not None:
        audit.record("balance_check", row, user=user, request=request, organization=user.organization)
    return row


def handle_balance_result(payload, *, kind="result"):
    result = payload.get("Result") or {}
    ocid = result.get("OriginatorConversationID", "")
    conversation_id = result.get("ConversationID", "")
    match = Q(pk__in=[])
    if ocid:
        match |= Q(query_ocid=ocid)
    if conversation_id:
        match |= Q(conversation_id=conversation_id)
    from .mpesa import parse_account_balance

    with transaction.atomic():
        row = MpesaBalance.objects.select_for_update().filter(match).first()
        if row is None:
            log.warning("M-Pesa balance %s matched no query (%s / %s)", kind, ocid, conversation_id)
            return None
        row.raw = payload
        row.conversation_id = row.conversation_id or conversation_id
        if kind == "result" and str(result.get("ResultCode", "")) == "0":
            accounts = parse_account_balance(_param(result, "AccountBalance"))
            row.utility_available = accounts.get("Utility Account")
            row.working_available = accounts.get("Working Account")
            row.result_desc = "" if row.utility_available is not None else "No Utility Account in the answer."
        else:
            row.result_desc = ("Timed out in the M-Pesa queue." if kind == "timeout" else result.get("ResultDesc") or "Failed")[
                :255
            ]
        row.checked_at = timezone.now()
        row.save()
    return row


def float_check(amount_needed):
    """None if the latest Utility Account balance covers `amount_needed` plus payments
    queued or sent since that balance was read; otherwise the reason for the person."""
    max_age = settings.MPESA["BALANCE_MAX_AGE_MINUTES"]
    if not max_age:
        return None
    b = latest_balance()
    if b is None or b.checked_at < timezone.now() - timedelta(minutes=max_age):
        return f"Check the M-Pesa float first (the last check must be under {max_age} minutes old)."
    since = Payment.objects.filter(status__in=(Payment.Status.QUEUED, Payment.Status.SENT)).filter(
        Q(sent_at__isnull=True) | Q(sent_at__gt=b.checked_at)
    )
    committed = since.aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
    available = b.utility_available - committed
    if available < amount_needed:
        return f"The M-Pesa float is {kes(available)} after payments in progress, short of {kes(amount_needed)}. Top up the B2C Utility Account, then check again."
    return None


def _enqueue(payment_ids):
    from .tasks import send_payment

    for pid in payment_ids:
        send_payment.delay(pid)


PAYOUTS_LOCKED = (
    "Real M-Pesa payouts are not switched on for this business yet. "
    "ShambaPay switches them on after checking new businesses; contact support to finish that step."
)


def _check_payouts_allowed(run):
    if run.organization.payouts_locked:
        raise BusinessRuleError(PAYOUTS_LOCKED, "payouts")


def execute_pay_run(*, pay_run, user, request=None):
    """Approved -> processing. Idempotent: calling it again on a run that is already
    processing does nothing and returns the run."""
    with transaction.atomic():
        run = PayRun.objects.select_for_update().get(pk=pay_run.pk)
        if run.status in (PayRun.Status.PROCESSING, PayRun.Status.COMPLETED, PayRun.Status.PARTIALLY_FAILED):
            return run
        if run.status != PayRun.Status.APPROVED:
            raise BusinessRuleError("The pay run must be approved before it is executed.")
        _check_payouts_allowed(run)
        needed = run.payments.filter(status=Payment.Status.PENDING).aggregate(t=Sum("amount"))["t"] or Decimal("0.00")
        problem = float_check(needed)
        if problem:
            raise BusinessRuleError(problem, "float")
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
        _check_payouts_allowed(run)
        problem = float_check(sum((p.amount for p in failed), Decimal("0.00")))
        if problem:
            raise BusinessRuleError(problem, "float")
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
        p.status_checks = 0
        p.status_query_ocid = None
        p.status_query_conversation_id = ""
        p.last_status_check_at = None
        p.needs_review = False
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
        code = str(result.get("ResultCode", ""))
        if kind == "result" and code == "0":
            receipt = result.get("TransactionID") or _param(result, "TransactionReceipt") or ""
            _settle(p, success=True, code=code, desc=result.get("ResultDesc") or "", receipt=receipt)
        else:
            desc = result.get("ResultDesc") or ""
            if kind == "timeout":
                desc = "Request timed out in the M-Pesa queue and was not processed."
            _settle(p, success=False, code=code, desc=desc)
    return p


def _settle(p, *, success, code, desc, receipt="", user=None, request=None, source="callback"):
    """Final outcome for a payment that is `sent`. Caller holds the row lock. Success
    writes the negative ledger entry and queues the SMS; failure leaves the balance for a retry."""
    p.completed_at = timezone.now()
    p.result_code = str(code)[:20]
    p.result_desc = (desc or "")[:255]
    p.needs_review = False
    if success:
        p.status = Payment.Status.SUCCESS
        p.mpesa_receipt = receipt[:30]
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
            **({"created_by": user} if user else {}),
        )
        audit.record(
            "payment",
            p,
            user=user,
            request=request,
            after={"status": p.status, "receipt": p.mpesa_receipt, "amount": str(p.amount), "source": source},
        )
        _send_payment_sms(p)
    else:
        p.status = Payment.Status.FAILED
        p.save()
        audit.record(
            "payment",
            p,
            user=user,
            request=request,
            after={"status": p.status, "code": p.result_code, "desc": p.result_desc, "source": source},
        )
    _refresh_run_status(p.pay_run_id)


# --- Follow-up for payments whose callback never arrived -------------------------------

FINAL_FAILED = {"cancelled", "declined", "expired", "failed"}


def check_stuck_payments(now=None):
    """Find payments still `sent` well after submission and ask Safaricom about each.
    Returns the number of status queries sent."""
    cfg = settings.MPESA
    now = now or timezone.now()
    due = Payment.objects.filter(
        status=Payment.Status.SENT,
        needs_review=False,
        sent_at__lte=now - timedelta(minutes=cfg["STATUS_CHECK_AFTER_MINUTES"]),
    ).filter(
        Q(last_status_check_at__isnull=True)
        | Q(last_status_check_at__lte=now - timedelta(minutes=cfg["STATUS_CHECK_INTERVAL_MINUTES"]))
    )
    sent = 0
    for pid in due.values_list("id", flat=True):
        if query_payment_status(pid, now=now):
            sent += 1
    return sent


def query_payment_status(payment_id, *, now=None, user=None, request=None, manual=False):
    """Send one Transaction Status Query. After STATUS_CHECK_MAX automatic checks with no
    final answer, flag the payment for a person instead. Returns True if a query was sent."""
    from .mpesa import get_client

    cfg = settings.MPESA
    now = now or timezone.now()
    with transaction.atomic():
        p = Payment.objects.select_for_update().filter(pk=payment_id).first()
        if p is None or p.status != Payment.Status.SENT or not p.originator_conversation_id:
            return False
        if not manual and p.status_checks >= cfg["STATUS_CHECK_MAX"]:
            if not p.needs_review:
                p.needs_review = True
                p.result_desc = f"No answer from M-Pesa after {p.status_checks} status checks. Check the M-Pesa statement and resolve by hand."[
                    :255
                ]
                p.save(update_fields=["needs_review", "result_desc", "updated_at"])
                audit.record("needs_review", p, after={"status_checks": p.status_checks})
            return False
        p.status_checks += 1
        p.status_query_ocid = f"SPQ-{p.idempotency_key.hex[:20]}-{p.attempts}-{p.status_checks}"
        p.status_query_conversation_id = ""
        p.last_status_check_at = now
        p.save(
            update_fields=[
                "status_checks",
                "status_query_ocid",
                "status_query_conversation_id",
                "last_status_check_at",
                "updated_at",
            ]
        )
        if manual:
            audit.record("status_check", p, user=user, request=request, after={"status_checks": p.status_checks})

    result = get_client().transaction_status(
        query_ocid=p.status_query_ocid,
        original_ocid=p.originator_conversation_id,
        phone=p.phone,
        amount=p.amount,
        receipt=p.mpesa_receipt,
    )
    PaymentAttempt.objects.create(
        payment=p,
        kind="status_query",
        originator_conversation_id=p.status_query_ocid,
        payload={"accepted": result.accepted, "code": result.response_code, "desc": result.description, "raw": result.raw},
    )
    if result.accepted and result.conversation_id:
        Payment.objects.filter(pk=p.pk, status_query_ocid=p.status_query_ocid).update(
            status_query_conversation_id=result.conversation_id
        )
    return result.accepted


def handle_status_result(payload, *, kind="result"):
    """Apply a Transaction Status Query result. Settles the payment only on a final
    answer (Completed, or Cancelled/Declined/Expired/Failed); anything else waits for the
    next check. Safe to call twice."""
    result = payload.get("Result") or {}
    qocid = result.get("OriginatorConversationID", "")
    conversation_id = result.get("ConversationID", "")
    original_ocid = _param(result, "OriginatorConversationID") or ""
    match = Q(pk__in=[])
    if qocid:
        match |= Q(status_query_ocid=qocid)
    if conversation_id:
        match |= Q(status_query_conversation_id=conversation_id)
    if original_ocid:
        match |= Q(originator_conversation_id=original_ocid)
    with transaction.atomic():
        p = Payment.objects.select_for_update().select_related("farmer", "pay_run", "organization").filter(match).first()
        if p is None:
            log.warning("M-Pesa status %s matched no payment (%s / %s)", kind, qocid, conversation_id)
            return None
        PaymentAttempt.objects.create(payment=p, kind=f"status_{kind}", originator_conversation_id=qocid, payload=payload)
        if p.status != Payment.Status.SENT or kind != "result":
            return p
        code = str(result.get("ResultCode", ""))
        tx_status = str(_param(result, "TransactionStatus") or "").strip().lower()
        if code != "0" or not tx_status:
            p.result_desc = f"Status check {p.status_checks}: {result.get('ResultDesc') or 'no final answer'}"[:255]
            p.save(update_fields=["result_desc", "updated_at"])
            return p
        amount = _param(result, "Amount")
        if amount is not None and Decimal(str(amount)).quantize(Decimal("0.01")) != p.amount:
            p.needs_review = True
            p.result_desc = f"M-Pesa reports amount {amount}, expected {p.amount}. Check by hand."[:255]
            p.save(update_fields=["needs_review", "result_desc", "updated_at"])
            audit.record("needs_review", p, after={"reported_amount": str(amount)})
            return p
        if tx_status == "completed":
            receipt = _param(result, "ReceiptNo") or result.get("TransactionID") or ""
            _settle(
                p, success=True, code="0", desc="Confirmed by M-Pesa status check.", receipt=str(receipt), source="status_check"
            )
        elif tx_status in FINAL_FAILED:
            _settle(p, success=False, code=code, desc=f"M-Pesa status check: {tx_status}.", source="status_check")
        else:
            p.result_desc = f"Status check {p.status_checks}: M-Pesa says {tx_status}."[:255]
            p.save(update_fields=["result_desc", "updated_at"])
    return p


def resolve_payment(*, payment, user, outcome, reason, receipt="", request=None):
    """A person settles a payment M-Pesa never answered for, after checking the M-Pesa
    statement. `success` needs the receipt number from the statement."""
    with transaction.atomic():
        p = Payment.objects.select_for_update().select_related("farmer", "pay_run", "organization").get(pk=payment.pk)
        if p.status != Payment.Status.SENT:
            raise BusinessRuleError(f"Only a payment waiting for M-Pesa can be resolved; this one is {p.status}.")
        if outcome == "success":
            if not receipt.strip():
                raise BusinessRuleError("Enter the M-Pesa receipt number from the statement.", "receipt")
            _settle(
                p,
                success=True,
                code="manual",
                desc=f"Resolved by hand: {reason}",
                receipt=receipt.strip().upper(),
                user=user,
                request=request,
                source="manual",
            )
        else:
            _settle(
                p, success=False, code="manual", desc=f"Resolved by hand: {reason}", user=user, request=request, source="manual"
            )
    return p


def _send_payment_sms(p):
    from apps.ledger.models import balance

    run = p.pay_run
    b = p.breakdown or {}
    credits = Decimal(b.get("delivery_credit", "0")) + Decimal(b.get("adjustment", "0"))
    deductions = Decimal(b.get("deduction", "0")) + Decimal(b.get("advance", "0"))
    msg = render(
        "payment_statement",
        p.farmer,
        sig=p.organization.sms_signature,
        amount=kes(p.amount),
        phone=p.phone,
        ref=p.mpesa_receipt,
        date=f"{run.period_end:%d/%m}",
        credits=kes(credits),
        deductions=kes(abs(deductions)),
        balance=kes(balance(p.farmer)),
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
