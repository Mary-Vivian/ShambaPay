import re

from django.utils import timezone
from rest_framework import serializers

from apps.common.phone import normalize_phone

from .models import Farmer


class FarmerSerializer(serializers.ModelSerializer):
    collection_point_name = serializers.CharField(source="collection_point.name", read_only=True)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, required=False)

    class Meta:
        model = Farmer
        fields = [
            "id",
            "farmer_code",
            "full_name",
            "national_id",
            "mpesa_phone",
            "collection_point",
            "collection_point_name",
            "village",
            "ward",
            "county",
            "farm_size_acres",
            "crops",
            "group_name",
            "consent_data",
            "consent_sms",
            "consent_at",
            "language",
            "status",
            "balance",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "farmer_code", "consent_at", "created_at", "updated_at"]

    def _org(self):
        return self.context["organization"]

    def validate_mpesa_phone(self, value):
        phone = normalize_phone(value)
        qs = Farmer.objects.filter(organization=self._org(), mpesa_phone=phone)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Another farmer is already registered with this phone number.")
        return phone

    def validate_national_id(self, value):
        value = re.sub(r"\s", "", value)
        if not re.fullmatch(r"\d{6,10}", value):
            raise serializers.ValidationError("National ID should be 6 to 10 digits.")
        qs = Farmer.objects.filter(organization=self._org(), national_id=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Another farmer is already registered with this national ID.")
        return value

    def validate_collection_point(self, value):
        user = self.context["request"].user
        if value.organization_id != self._org().id:
            raise serializers.ValidationError("Unknown collection point.")
        if user.role == "clerk" and value.id != user.collection_point_id:
            raise serializers.ValidationError("Clerks can only register farmers at their own collection point.")
        return value

    def validate_crops(self, value):
        if not isinstance(value, list) or not all(isinstance(c, str) for c in value):
            raise serializers.ValidationError("Crops must be a list of crop names.")
        return sorted({c.strip().lower() for c in value if c.strip()})

    def validate(self, attrs):
        consent = attrs.get("consent_data", getattr(self.instance, "consent_data", False))
        if not consent:
            raise serializers.ValidationError(
                {"consent_data": ["The farmer must agree to data use before registration (Data Protection Act, 2019)."]}
            )
        if not self.instance or (attrs.get("consent_sms") is not None and attrs.get("consent_sms") != self.instance.consent_sms):
            attrs["consent_at"] = timezone.now()
        return attrs


class FarmerLookupSerializer(serializers.ModelSerializer):
    """Small payload for search boxes and the Android farmer cache."""

    class Meta:
        model = Farmer
        fields = ["id", "farmer_code", "full_name", "mpesa_phone", "collection_point", "status", "updated_at"]
