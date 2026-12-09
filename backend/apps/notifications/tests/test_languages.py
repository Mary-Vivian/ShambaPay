import uuid
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.deliveries import services as dsvc
from apps.notifications.messages import TEMPLATES, render
from apps.notifications.models import SmsLog


def test_every_message_has_both_languages_with_the_same_placeholders():
    import string

    for key, by_lang in TEMPLATES.items():
        fields = {lang: {f for _, f, _, _ in string.Formatter().parse(t) if f} for lang, t in by_lang.items()}
        assert set(by_lang) == {"en", "sw"}, key
        assert fields["en"] == fields["sw"], key


def test_unknown_language_falls_back_to_english():
    assert render("delivery_void", language="fr", sig="X", no="D-1", reason="r").startswith("X: receipt D-1")


@pytest.mark.django_db
def test_swahili_farmer_gets_swahili_receipt(org, clerk, farmer, prices):
    farmer.language = "sw"
    farmer.save()
    dsvc.record_delivery(
        organization=org,
        user=clerk,
        data={
            "client_uuid": uuid.uuid4(),
            "farmer": farmer,
            "crop": "avocado",
            "variety": "hass",
            "grade": "grade_1_export",
            "gross_kg": Decimal("120.50"),
            "tare_kg": Decimal("2.50"),
            "dry_matter_pct": Decimal("24"),
            "maturity_pass": True,
            "delivered_at": timezone.now(),
        },
    )
    msg = SmsLog.objects.get(purpose="delivery_receipt").message
    assert "risiti" in msg and "kilo 118.00" in msg and "Italipwa baada ya kuidhinishwa" in msg
