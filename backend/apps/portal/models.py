from django.db import models

from apps.farmers.models import Farmer


class FarmerOTP(models.Model):
    """One-time sign-in code for the farmer portal. Only a hash of the code is stored."""

    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="otps")
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "farmer_otps"
        ordering = ["-created_at"]
