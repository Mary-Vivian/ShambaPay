from decimal import Decimal

from rest_framework import serializers

from apps.common.money import q2
from apps.common.phone import normalize_phone

from .models import Buyer, Lot, Sale


class BuyerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Buyer
        fields = ["id", "name", "type", "phone", "email", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_phone(self, value):
        return normalize_phone(value) if value else ""


class SaleSerializer(serializers.ModelSerializer):
    buyer_name = serializers.CharField(source="buyer.name", read_only=True)

    class Meta:
        model = Sale
        fields = [
            "id",
            "lot",
            "buyer",
            "buyer_name",
            "kg_sold",
            "price_per_kg",
            "amount",
            "sold_at",
            "invoice_ref",
            "buyer_paid_at",
            "buyer_payment_ref",
            "created_at",
        ]
        read_only_fields = ["id", "lot", "amount", "created_at"]
        extra_kwargs = {"kg_sold": {"min_value": Decimal("0.01")}, "price_per_kg": {"min_value": Decimal("0.01")}}

    def validate_buyer(self, value):
        if value.organization_id != self.context["organization"].id:
            raise serializers.ValidationError("Unknown buyer.")
        return value

    def validate(self, attrs):
        kg = attrs.get("kg_sold", getattr(self.instance, "kg_sold", None))
        price = attrs.get("price_per_kg", getattr(self.instance, "price_per_kg", None))
        attrs["amount"] = q2(kg * price)
        return attrs


class LotSerializer(serializers.ModelSerializer):
    buyer_name = serializers.CharField(source="buyer.name", read_only=True, default=None)
    totals = serializers.SerializerMethodField()
    sale = SaleSerializer(read_only=True)
    margin = serializers.SerializerMethodField()

    class Meta:
        model = Lot
        fields = [
            "id",
            "lot_code",
            "crop",
            "variety",
            "grade",
            "buyer",
            "buyer_name",
            "status",
            "notes",
            "totals",
            "sale",
            "margin",
            "created_by",
            "created_at",
        ]
        read_only_fields = ["id", "lot_code", "status", "created_by", "created_at"]

    def validate_buyer(self, value):
        if value and value.organization_id != self.context["organization"].id:
            raise serializers.ValidationError("Unknown buyer.")
        return value

    def get_totals(self, obj):
        t = obj.totals()
        return {**t, "net_kg": str(t["net_kg"]), "cost": str(q2(t["cost"]))}

    def get_margin(self, obj):
        sale = getattr(obj, "sale", None)
        if sale is None:
            return None
        cost = q2(obj.totals()["cost"])
        margin = sale.amount - cost
        return {
            "revenue": str(sale.amount),
            "farmer_cost": str(cost),
            "margin": str(margin),
            "margin_pct": str(q2(margin / sale.amount * 100)) if sale.amount else None,
        }


class LotDeliveriesSerializer(serializers.Serializer):
    delivery_ids = serializers.ListField(child=serializers.IntegerField(), min_length=1, max_length=1000)
