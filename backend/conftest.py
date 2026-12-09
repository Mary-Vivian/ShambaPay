import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import CollectionPoint, Organization, User
from apps.farmers.models import Farmer
from apps.pricing.models import PriceListEntry


@pytest.fixture(autouse=True)
def _settings(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.MPESA = {
        **settings.MPESA,
        "PROVIDER": "mock",
        "MOCK_CALLBACK_DELAY_SECONDS": 0,
        "CALLBACK_TOKEN": "cb-token",
        "BALANCE_MAX_AGE_MINUTES": 0,
    }
    settings.SMS = {**settings.SMS, "PROVIDER": "console", "CALLBACK_TOKEN": "sms-token"}
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {"portal_otp": "1000/hour", "login": "1000/minute", "signup": "1000/hour"},
    }
    from django.core.cache import cache

    cache.clear()


@pytest.fixture
def org(db):
    return Organization.objects.create(name="Test Aggregators", slug="test-agg", min_payout=Decimal("100.00"))


@pytest.fixture
def point(org):
    return CollectionPoint.objects.create(organization=org, name="Kangema", county="Murang'a")


@pytest.fixture
def other_point(org):
    return CollectionPoint.objects.create(organization=org, name="Kandara", county="Murang'a")


def make_user(org, role, email, point=None):
    return User.objects.create_user(
        email, "Passw0rd!x", name=email.split("@")[0], role=role, organization=org, collection_point=point
    )


@pytest.fixture
def owner(org):
    return make_user(org, "owner", "owner@test.ke")


@pytest.fixture
def accountant(org):
    return make_user(org, "accountant", "acc@test.ke")


@pytest.fixture
def accountant2(org):
    return make_user(org, "accountant", "acc2@test.ke")


@pytest.fixture
def clerk(org, point):
    return make_user(org, "clerk", "clerk@test.ke", point)


@pytest.fixture
def other_clerk(org, other_point):
    return make_user(org, "clerk", "clerk2@test.ke", other_point)


def client_for(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def api():
    return client_for


@pytest.fixture
def farmer(org, point, clerk):
    return Farmer.objects.create(
        organization=org,
        full_name="Wanjiru Kimani",
        national_id="12345678",
        mpesa_phone="254712345678",
        collection_point=point,
        county="Murang'a",
        consent_data=True,
        consent_sms=True,
        created_by=clerk,
    )


@pytest.fixture
def prices(org, owner):
    day = timezone.localdate() - timedelta(days=30)
    return [
        PriceListEntry.objects.create(
            organization=org,
            crop="avocado",
            variety="hass",
            grade="grade_1_export",
            price_per_kg=Decimal("70.00"),
            effective_from=day,
            set_by=owner,
        ),
        PriceListEntry.objects.create(
            organization=org,
            crop="mango",
            variety="apple",
            grade="grade_1",
            price_per_kg=Decimal("30.00"),
            effective_from=day,
            set_by=owner,
        ),
    ]


def delivery_payload(**over):
    data = {
        "client_uuid": str(uuid.uuid4()),
        "farmer": "FM-000001",
        "crop": "avocado",
        "variety": "hass",
        "grade": "grade_1_export",
        "gross_kg": "120.50",
        "tare_kg": "2.50",
        "crate_count": 2,
        "dry_matter_pct": "24.5",
        "maturity_pass": True,
        "delivered_at": (timezone.now() - timedelta(hours=1)).isoformat(),
    }
    data.update(over)
    return data


@pytest.fixture
def payload():
    return delivery_payload
