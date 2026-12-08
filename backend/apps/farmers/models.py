from django.conf import settings
from django.db import models

from apps.accounts.models import CollectionPoint, OrgScopedModel, Sequence


class Farmer(OrgScopedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    farmer_code = models.CharField(max_length=20, editable=False)
    full_name = models.CharField(max_length=150)
    national_id = models.CharField(max_length=20)
    mpesa_phone = models.CharField(max_length=12, help_text="2547XXXXXXXX or 2541XXXXXXXX")
    collection_point = models.ForeignKey(CollectionPoint, on_delete=models.PROTECT, related_name="farmers")
    village = models.CharField(max_length=100, blank=True)
    ward = models.CharField(max_length=100, blank=True)
    county = models.CharField(max_length=60)
    farm_size_acres = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    crops = models.JSONField(default=list, blank=True)
    group_name = models.CharField(max_length=150, blank=True)
    consent_data = models.BooleanField(default=False)
    consent_sms = models.BooleanField(default=False)
    consent_at = models.DateTimeField(null=True, blank=True)
    language = models.CharField(max_length=2, choices=[("en", "English"), ("sw", "Kiswahili")], default="en")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    # Set by the Android app when a clerk registers a farmer offline, so an upload that
    # is retried after a dropped connection never creates the farmer twice.
    client_uuid = models.UUIDField(null=True, blank=True, editable=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "farmers"
        ordering = ["farmer_code"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "farmer_code"], name="uniq_farmer_code"),
            models.UniqueConstraint(fields=["organization", "national_id"], name="uniq_farmer_national_id"),
            models.UniqueConstraint(fields=["organization", "mpesa_phone"], name="uniq_farmer_phone"),
            models.UniqueConstraint(fields=["organization", "client_uuid"], name="uniq_farmer_client_uuid"),
        ]
        indexes = [models.Index(fields=["organization", "full_name"]), models.Index(fields=["status"])]

    def __str__(self):
        return f"{self.farmer_code} {self.full_name}"

    def save(self, *args, **kwargs):
        if not self.farmer_code:
            number = Sequence.next_value(self.organization, "farmer")
            self.farmer_code = f"FM-{number:06d}"
        super().save(*args, **kwargs)
