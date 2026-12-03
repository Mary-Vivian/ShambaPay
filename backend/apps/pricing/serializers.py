from decimal import Decimal

from rest_framework import serializers

from .models import PriceListEntry


class PriceSerializer(serializers.ModelSerializer):
    set_by_name = serializers.CharField(source="set_by.name", read_only=True)

    class Meta:
        model = PriceListEntry
        fields = [
            "id",
            "crop",
            "variety",
            "grade",
            "price_per_kg",
            "effective_from",
            "note",
            "set_by",
            "set_by_name",
            "created_at",
        ]
        read_only_fields = ["id", "set_by", "set_by_name", "created_at"]
        extra_kwargs = {"price_per_kg": {"min_value": Decimal("0.01")}}

    def to_internal_value(self, data):
        """Owners type "Grade 1 export"; the API stores grade_1_export."""
        data = data.copy() if hasattr(data, "copy") else dict(data)
        for field in ("crop", "variety", "grade"):
            if isinstance(data.get(field), str):
                data[field] = "_".join(data[field].strip().lower().replace("-", " ").split())
        return super().to_internal_value(data)
