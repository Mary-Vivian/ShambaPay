from decimal import Decimal

from django.db.models import Q
from rest_framework import serializers

from apps.accounts.models import CollectionPoint
from apps.farmers.models import Farmer

from .models import Delivery, DeliveryAdjustment


class FarmerRefField(serializers.Field):
    """Accepts a farmer id, a farmer code (FM-000123) or an M-Pesa phone."""

    def to_internal_value(self, value):
        org = self.context["organization"]
        qs = Farmer.objects.filter(organization=org)
        text = str(value).strip()
        if text.isdigit() and len(text) < 9:
            farmer = qs.filter(pk=int(text)).first()
        else:
            farmer = qs.filter(Q(farmer_code__iexact=text) | Q(mpesa_phone=text)).first()
        if farmer is None:
            raise serializers.ValidationError("No farmer with this code, phone or id.")
        return farmer

    def to_representation(self, value):
        return value.farmer_code


class DeliveryInputSerializer(serializers.Serializer):
    client_uuid = serializers.UUIDField()
    farmer = FarmerRefField()
    collection_point = serializers.PrimaryKeyRelatedField(queryset=CollectionPoint.objects.all(), required=False)
    crop = serializers.SlugField(max_length=40)
    variety = serializers.SlugField(max_length=40, required=False, allow_blank=True, default="")
    grade = serializers.SlugField(max_length=40)
    crate_count = serializers.IntegerField(min_value=0, required=False, default=0)
    gross_kg = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=Decimal("0.01"))
    tare_kg = serializers.DecimalField(
        max_digits=8, decimal_places=2, min_value=Decimal("0.00"), required=False, default=Decimal("0.00")
    )
    dry_matter_pct = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("100"), required=False, allow_null=True
    )
    maturity_pass = serializers.BooleanField(required=False, allow_null=True, default=None)
    delivered_at = serializers.DateTimeField(required=False)

    def validate_collection_point(self, value):
        if value and value.organization_id != self.context["organization"].id:
            raise serializers.ValidationError("Unknown collection point.")
        return value

    def validate(self, attrs):
        for f in ("crop", "variety", "grade"):
            if attrs.get(f):
                attrs[f] = attrs[f].lower()
        return attrs


class DeliveryAdjustmentSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.name", read_only=True)

    class Meta:
        model = DeliveryAdjustment
        fields = ["id", "kg_delta", "amount_delta", "reason", "created_by", "created_by_name", "created_at"]


class DeliverySerializer(serializers.ModelSerializer):
    farmer = serializers.CharField(source="farmer.farmer_code")
    farmer_id = serializers.IntegerField(source="farmer.id")
    farmer_name = serializers.CharField(source="farmer.full_name")
    collection_point_name = serializers.CharField(source="collection_point.name")
    clerk_name = serializers.CharField(source="clerk.name")
    lot_code = serializers.CharField(source="lot.lot_code", default=None)
    adjusted_net_kg = serializers.SerializerMethodField()
    adjusted_amount = serializers.SerializerMethodField()
    adjustments = DeliveryAdjustmentSerializer(many=True, read_only=True)

    class Meta:
        model = Delivery
        fields = [
            "id",
            "receipt_no",
            "client_uuid",
            "farmer",
            "farmer_id",
            "farmer_name",
            "collection_point",
            "collection_point_name",
            "clerk",
            "clerk_name",
            "crop",
            "variety",
            "grade",
            "crate_count",
            "gross_kg",
            "tare_kg",
            "net_kg",
            "price_per_kg",
            "amount",
            "adjusted_net_kg",
            "adjusted_amount",
            "dry_matter_pct",
            "maturity_pass",
            "lot",
            "lot_code",
            "delivered_at",
            "status",
            "source",
            "approved_by",
            "approved_at",
            "void_reason",
            "adjustments",
            "created_at",
        ]

    def _totals(self, obj):
        adjs = list(obj.adjustments.all())
        return sum((a.kg_delta for a in adjs), Decimal("0")), sum((a.amount_delta for a in adjs), Decimal("0"))

    def get_adjusted_net_kg(self, obj):
        return str(obj.net_kg + self._totals(obj)[0])

    def get_adjusted_amount(self, obj):
        return str(obj.amount + self._totals(obj)[1])


class AdjustInputSerializer(serializers.Serializer):
    kg_delta = serializers.DecimalField(max_digits=8, decimal_places=2, required=False)
    amount_delta = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    reason = serializers.CharField(max_length=255)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


class BulkApproveSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=500)


class SyncSerializer(serializers.Serializer):
    deliveries = serializers.ListField(child=serializers.DictField(), min_length=1, max_length=200)
