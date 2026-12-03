from django.db import models

from apps.accounts.models import OrgScopedModel
from apps.farmers.models import Farmer


class SmsLog(OrgScopedModel):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent to gateway"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped (no consent)"

    farmer = models.ForeignKey(Farmer, on_delete=models.PROTECT, null=True, blank=True, related_name="sms_logs")
    phone = models.CharField(max_length=12)
    message = models.TextField()
    purpose = models.CharField(max_length=40, blank=True)
    ref_type = models.CharField(max_length=40, blank=True)
    ref_id = models.CharField(max_length=40, blank=True)
    provider = models.CharField(max_length=30, blank=True)
    provider_message_id = models.CharField(max_length=100, blank=True, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    error = models.CharField(max_length=255, blank=True)
    cost = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "sms_logs"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["farmer", "created_at"]), models.Index(fields=["status"])]
