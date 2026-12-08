import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.accounts.models import OrgScopedModel
from apps.farmers.models import Farmer


class PayRun(OrgScopedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        APPROVED = "approved", "Approved"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        PARTIALLY_FAILED = "partially_failed", "Partially failed"
        CANCELLED = "cancelled", "Cancelled"

    period_start = models.DateField()
    period_end = models.DateField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    total = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    min_payout = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    executed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    executed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pay_runs"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["organization", "status"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(period_end__gte=models.F("period_start")), name="payrun_period_order"),
            models.CheckConstraint(
                condition=models.Q(approved_by__isnull=True) | ~models.Q(approved_by=models.F("created_by")),
                name="payrun_approver_differs_from_creator",
            ),
        ]

    def __str__(self):
        return f"Pay run {self.id} {self.period_start}..{self.period_end} ({self.status})"


class Payment(OrgScopedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending (draft run)"
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    OPEN = (Status.PENDING, Status.QUEUED, Status.SENT)

    pay_run = models.ForeignKey(PayRun, on_delete=models.PROTECT, related_name="payments")
    farmer = models.ForeignKey(Farmer, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    phone = models.CharField(max_length=12)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    idempotency_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    originator_conversation_id = models.CharField(max_length=100, null=True, blank=True, unique=True)
    conversation_id = models.CharField(max_length=100, blank=True, db_index=True)
    mpesa_receipt = models.CharField(max_length=30, blank=True)
    result_code = models.CharField(max_length=20, blank=True)
    result_desc = models.CharField(max_length=255, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    breakdown = models.JSONField(default=dict, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    # Transaction Status Query follow-up for payments whose callback never arrived.
    status_query_ocid = models.CharField(max_length=100, null=True, blank=True, unique=True)
    status_query_conversation_id = models.CharField(max_length=100, blank=True, db_index=True)
    status_checks = models.PositiveSmallIntegerField(default=0)
    last_status_check_at = models.DateTimeField(null=True, blank=True)
    needs_review = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "payments"
        ordering = ["farmer__farmer_code"]
        indexes = [models.Index(fields=["farmer", "status"]), models.Index(fields=["status"])]
        constraints = [
            models.UniqueConstraint(fields=["pay_run", "farmer"], name="uniq_payment_per_farmer_per_run"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="payment_amount_positive"),
        ]


class PaymentAttempt(models.Model):
    """Raw request/response trail for every call to Safaricom and every callback."""

    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="attempt_log")
    kind = models.CharField(max_length=20)  # request | result | timeout
    originator_conversation_id = models.CharField(max_length=100, blank=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "payment_attempts"
        ordering = ["created_at"]


class MpesaBalance(models.Model):
    """One Account Balance query to Safaricom and, once the callback arrives, its answer.
    B2C payments are paid out of the shortcode's Utility Account, so a pay run is only
    sent when a recent answer shows enough there. Keyed by shortcode, not organization,
    because the float belongs to the shortcode."""

    shortcode = models.CharField(max_length=20)
    query_ocid = models.CharField(max_length=100, unique=True)
    conversation_id = models.CharField(max_length=100, blank=True, db_index=True)
    utility_available = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    working_available = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    result_desc = models.CharField(max_length=255, blank=True)
    raw = models.JSONField(default=dict, blank=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    requested_at = models.DateTimeField(auto_now_add=True)
    checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "mpesa_balances"
        ordering = ["-requested_at"]
        indexes = [models.Index(fields=["shortcode", "checked_at"])]
