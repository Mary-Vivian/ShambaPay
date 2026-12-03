from rest_framework import serializers

from .models import SmsLog


class SmsLogSerializer(serializers.ModelSerializer):
    farmer_code = serializers.CharField(source="farmer.farmer_code", read_only=True, default=None)

    class Meta:
        model = SmsLog
        fields = [
            "id",
            "farmer",
            "farmer_code",
            "phone",
            "message",
            "purpose",
            "ref_type",
            "ref_id",
            "provider",
            "provider_message_id",
            "status",
            "error",
            "cost",
            "created_at",
            "updated_at",
        ]
