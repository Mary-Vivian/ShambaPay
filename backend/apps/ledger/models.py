from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Sum

from apps.accounts.models import AppendOnlyModel, OrgScopedModel
from apps.farmers.models import Farmer


class LedgerEntry(OrgScopedModel, AppendOnlyModel):
    """The append-only farmer ledger. A farmer's balance is always SUM(amount)."""

    class Type(models.TextChoices):
        DELIVERY_CREDIT = "delivery_credit", "Delivery credit"
        DEDUCTION = "deduction", "Deduction"
        ADVANCE = "advance", "Advance"
        PAYMENT = "payment", "Payment"
        ADJUSTMENT = "adjustment", "Adjustment"

    POSITIVE = {Type.DELIVERY_CREDIT}
    NEGATIVE = {Type.DEDUCTION, Type.ADVANCE, Type.PAYMENT}

    farmer = models.ForeignKey(Farmer, on_delete=models.PROTECT, related_name="ledger_entries")
    entry_type = models.CharField(max_length=20, choices=Type.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    entry_date = models.DateField(help_text="Business date the entry belongs to (delivery date for credits).")
    ref_type = models.CharField(max_length=40, blank=True)
    ref_id = models.CharField(max_length=40, blank=True)
    pay_run = models.ForeignKey("payments.PayRun", on_delete=models.PROTECT, null=True, blank=True, related_name="ledger_entries")
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ledger_entries"
        ordering = ["entry_date", "id"]
        indexes = [
            models.Index(fields=["farmer", "entry_date"]),
            models.Index(fields=["organization", "entry_type"]),
            models.Index(fields=["ref_type", "ref_id"]),
        ]
        constraints = [
            models.CheckConstraint(condition=~models.Q(amount=0), name="ledger_amount_not_zero"),
            models.UniqueConstraint(
                fields=["ref_type", "ref_id", "entry_type"],
                condition=models.Q(entry_type__in=["delivery_credit", "payment"]),
                name="uniq_ledger_credit_or_payment_per_ref",
            ),
        ]

    def clean(self):
        if self.amount == 0:
            raise ValidationError({"amount": "Amount cannot be zero."})
        if self.entry_type in self.POSITIVE and self.amount < 0:
            raise ValidationError({"amount": f"{self.entry_type} entries must be positive."})
        if self.entry_type in self.NEGATIVE and self.amount > 0:
            raise ValidationError({"amount": f"{self.entry_type} entries must be negative."})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


def balance(farmer, as_of=None):
    qs = LedgerEntry.objects.filter(farmer=farmer)
    if as_of is not None:
        qs = qs.filter(entry_date__lte=as_of)
    return qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
