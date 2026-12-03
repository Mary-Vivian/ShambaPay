from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum

from apps.accounts.models import OrgScopedModel, Sequence


class Buyer(OrgScopedModel):
    class Type(models.TextChoices):
        EXPORTER = "exporter", "Exporter"
        OIL_PROCESSOR = "oil_processor", "Oil processor"
        LOCAL = "local", "Local buyer"

    name = models.CharField(max_length=150)
    type = models.CharField(max_length=20, choices=Type.choices)
    phone = models.CharField(max_length=12, blank=True)
    email = models.EmailField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "buyers"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Lot(OrgScopedModel):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed (bulked)"
        SOLD = "sold", "Sold"

    lot_code = models.CharField(max_length=30, editable=False)
    crop = models.SlugField(max_length=40)
    variety = models.SlugField(max_length=40, blank=True, default="")
    grade = models.SlugField(max_length=40, blank=True, default="")
    buyer = models.ForeignKey(Buyer, on_delete=models.PROTECT, null=True, blank=True, related_name="lots")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    notes = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "lots"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["organization", "lot_code"], name="uniq_lot_code")]

    def __str__(self):
        return self.lot_code

    def save(self, *args, **kwargs):
        if not self.lot_code:
            from django.utils import timezone

            year = timezone.localdate().year
            self.lot_code = f"LOT-{year}-{Sequence.next_value(self.organization, f'lot:{year}'):04d}"
        super().save(*args, **kwargs)

    def live_deliveries(self):
        return self.deliveries.exclude(status="void")

    def totals(self):
        from apps.deliveries.models import DeliveryAdjustment

        qs = self.live_deliveries()
        agg = qs.aggregate(kg=Sum("net_kg"), amount=Sum("amount"))
        adj = DeliveryAdjustment.objects.filter(delivery__in=qs).aggregate(kg=Sum("kg_delta"), amount=Sum("amount_delta"))
        kg = (agg["kg"] or Decimal("0")) + (adj["kg"] or Decimal("0"))
        cost = (agg["amount"] or Decimal("0")) + (adj["amount"] or Decimal("0"))
        return {"deliveries": qs.count(), "farmers": qs.values("farmer").distinct().count(), "net_kg": kg, "cost": cost}


class Sale(OrgScopedModel):
    """Phase 3: what a lot sold for, so margin per lot can be shown."""

    lot = models.OneToOneField(Lot, on_delete=models.PROTECT, related_name="sale")
    buyer = models.ForeignKey(Buyer, on_delete=models.PROTECT, related_name="sales")
    kg_sold = models.DecimalField(max_digits=10, decimal_places=2)
    price_per_kg = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=14, decimal_places=2, editable=False)
    sold_at = models.DateField()
    invoice_ref = models.CharField(max_length=60, blank=True)
    buyer_paid_at = models.DateField(null=True, blank=True)
    buyer_payment_ref = models.CharField(max_length=60, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sales"
        ordering = ["-sold_at"]
