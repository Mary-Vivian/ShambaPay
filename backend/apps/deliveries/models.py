from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum

from apps.accounts.models import AppendOnlyModel, CollectionPoint, OrgScopedModel
from apps.farmers.models import Farmer


class Delivery(OrgScopedModel):
    class Status(models.TextChoices):
        RECORDED = "recorded", "Recorded"
        APPROVED = "approved", "Approved"
        VOID = "void", "Void"

    class Source(models.TextChoices):
        WEB = "web", "Web"
        ANDROID = "android", "Android"

    receipt_no = models.CharField(max_length=30)
    farmer = models.ForeignKey(Farmer, on_delete=models.PROTECT, related_name="deliveries")
    collection_point = models.ForeignKey(CollectionPoint, on_delete=models.PROTECT, related_name="deliveries")
    clerk = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recorded_deliveries")
    crop = models.SlugField(max_length=40)
    variety = models.SlugField(max_length=40, blank=True, default="")
    grade = models.SlugField(max_length=40)
    crate_count = models.PositiveIntegerField(default=0)
    gross_kg = models.DecimalField(max_digits=8, decimal_places=2)
    tare_kg = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    net_kg = models.DecimalField(max_digits=8, decimal_places=2)
    price_entry = models.ForeignKey("pricing.PriceListEntry", on_delete=models.PROTECT, related_name="+")
    price_per_kg = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    dry_matter_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    maturity_pass = models.BooleanField(null=True, blank=True)
    lot = models.ForeignKey("lots.Lot", on_delete=models.PROTECT, null=True, blank=True, related_name="deliveries")
    delivered_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RECORDED)
    client_uuid = models.UUIDField(unique=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.WEB)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "deliveries"
        ordering = ["-delivered_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "receipt_no"], name="uniq_receipt_no"),
            models.CheckConstraint(condition=models.Q(net_kg__gt=0), name="delivery_net_positive"),
            models.CheckConstraint(condition=models.Q(tare_kg__gte=0), name="delivery_tare_non_negative"),
        ]
        indexes = [
            models.Index(fields=["farmer", "delivered_at"]),
            models.Index(fields=["organization", "delivered_at"]),
            models.Index(fields=["status"]),
            models.Index(fields=["collection_point", "delivered_at"]),
        ]

    def __str__(self):
        return self.receipt_no

    @property
    def is_locked(self):
        return self.status != self.Status.RECORDED

    def adjustment_totals(self):
        agg = self.adjustments.aggregate(kg=Sum("kg_delta"), amount=Sum("amount_delta"))
        return agg["kg"] or Decimal("0.00"), agg["amount"] or Decimal("0.00")


class DeliveryAdjustment(OrgScopedModel, AppendOnlyModel):
    """A signed correction to an approved delivery (e.g. -3 kg). The original row never changes."""

    delivery = models.ForeignKey(Delivery, on_delete=models.PROTECT, related_name="adjustments")
    kg_delta = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    amount_delta = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=255)
    ledger_entry = models.OneToOneField("ledger.LedgerEntry", on_delete=models.PROTECT, related_name="+")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "delivery_adjustments"
        ordering = ["created_at"]
