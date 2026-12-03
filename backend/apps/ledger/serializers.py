from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.farmers.models import Farmer

from .models import LedgerEntry


class LedgerEntrySerializer(serializers.ModelSerializer):
    farmer_code = serializers.CharField(source="farmer.farmer_code", read_only=True)
    farmer_name = serializers.CharField(source="farmer.full_name", read_only=True)
    created_by_name = serializers.CharField(source="created_by.name", read_only=True, default=None)

    class Meta:
        model = LedgerEntry
        fields = [
            "id",
            "farmer",
            "farmer_code",
            "farmer_name",
            "entry_type",
            "amount",
            "entry_date",
            "ref_type",
            "ref_id",
            "pay_run",
            "note",
            "created_by",
            "created_by_name",
            "created_at",
        ]
        read_only_fields = fields


class ManualEntrySerializer(serializers.Serializer):
    """Accountant input for a deduction or advance. The amount is entered as a positive
    number and stored as a negative ledger entry."""

    farmer = serializers.PrimaryKeyRelatedField(queryset=Farmer.objects.all())
    entry_type = serializers.ChoiceField(choices=[LedgerEntry.Type.DEDUCTION, LedgerEntry.Type.ADVANCE])
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    reason = serializers.CharField(max_length=255)
    category = serializers.ChoiceField(choices=["transport", "inputs", "advance", "loan_repayment", "other"], default="other")
    entry_date = serializers.DateField(required=False)

    def validate_farmer(self, farmer):
        if farmer.organization_id != self.context["organization"].id:
            raise serializers.ValidationError("Unknown farmer.")
        return farmer

    def validate_entry_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Entry date cannot be in the future.")
        return value
