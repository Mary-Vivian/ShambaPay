from django.utils import timezone
from rest_framework import serializers

from .models import Payment, PayRun


class PaymentSerializer(serializers.ModelSerializer):
    farmer_code = serializers.CharField(source="farmer.farmer_code", read_only=True)
    farmer_name = serializers.CharField(source="farmer.full_name", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "pay_run",
            "farmer",
            "farmer_code",
            "farmer_name",
            "amount",
            "phone",
            "status",
            "idempotency_key",
            "originator_conversation_id",
            "conversation_id",
            "mpesa_receipt",
            "result_code",
            "result_desc",
            "attempts",
            "breakdown",
            "sent_at",
            "status_checks",
            "last_status_check_at",
            "needs_review",
            "completed_at",
            "created_at",
        ]
        read_only_fields = fields


class PaymentResolveSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["success", "failed"])
    receipt = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    reason = serializers.CharField(max_length=200)


class PayRunSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.name", read_only=True)
    approved_by_name = serializers.CharField(source="approved_by.name", read_only=True, default=None)
    counts = serializers.SerializerMethodField()

    class Meta:
        model = PayRun
        fields = [
            "id",
            "period_start",
            "period_end",
            "status",
            "total",
            "min_payout",
            "note",
            "created_by",
            "created_by_name",
            "approved_by",
            "approved_by_name",
            "approved_at",
            "executed_by",
            "executed_at",
            "created_at",
            "counts",
        ]
        read_only_fields = [f for f in fields if f not in ("period_start", "period_end", "note")]

    def get_counts(self, obj):
        counts = {s: 0 for s in Payment.Status.values}
        for status in obj.payments.values_list("status", flat=True):
            counts[status] += 1
        return counts


class PayRunDetailSerializer(PayRunSerializer):
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta(PayRunSerializer.Meta):
        fields = PayRunSerializer.Meta.fields + ["payments"]


class PayRunCreateSerializer(serializers.Serializer):
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["period_end"] < attrs["period_start"]:
            raise serializers.ValidationError({"period_end": ["Must be on or after period_start."]})
        if attrs["period_end"] > timezone.localdate():
            raise serializers.ValidationError({"period_end": ["Cannot be in the future."]})
        return attrs
