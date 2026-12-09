"""A new business can sign itself up; its real M-Pesa payouts stay locked until an operator checks it."""

import pytest

from apps.accounts.models import AuditLog, CollectionPoint, Organization, User
from apps.payments.models import PayRun
from apps.payments.tests.test_payruns import URL, deliver, period

SIGNUP = "/api/v1/auth/signup/"


def body(**over):
    data = {
        "business_name": "Kiambu Avocado Growers",
        "collection_point": "Gatundu Buying Centre",
        "county": "Kiambu",
        "name": "Grace Wambui",
        "email": "Grace@Example.co.ke",
        "phone": "0712345678",
        "password": "Avocado-season-24",
    }
    data.update(over)
    return data


@pytest.mark.django_db
def test_signup_creates_business_point_and_owner_and_signs_in():
    from rest_framework.test import APIClient

    c = APIClient()
    r = c.post(SIGNUP, body(), format="json")
    assert r.status_code == 201, r.data
    assert r.data["access"] and r.data["refresh"]
    assert r.data["user"]["role"] == "owner" and r.data["user"]["email"] == "grace@example.co.ke"
    org = Organization.objects.get(slug="kiambu-avocado-growers")
    assert org.payouts_enabled is False
    assert CollectionPoint.objects.filter(organization=org, name="Gatundu Buying Centre").exists()
    user = User.objects.get(email="grace@example.co.ke")
    assert user.organization == org and user.phone == "254712345678" and user.check_password("Avocado-season-24")
    assert AuditLog.objects.filter(action="signup", organization=org).exists()

    # The new access token works for the new owner.
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    me = c.get("/api/v1/auth/me/")
    assert me.status_code == 200 and me.data["organization"]["name"] == "Kiambu Avocado Growers"


@pytest.mark.django_db
def test_same_business_name_gets_its_own_slug_and_email_must_be_new():
    from rest_framework.test import APIClient

    c = APIClient()
    assert c.post(SIGNUP, body(), format="json").status_code == 201
    r = c.post(SIGNUP, body(email="other@example.co.ke"), format="json")
    assert r.status_code == 201
    assert Organization.objects.filter(slug="kiambu-avocado-growers-2").exists()
    r = c.post(SIGNUP, body(email="GRACE@example.co.ke"), format="json")
    assert r.status_code == 400 and "already exists" in str(r.data["email"])


@pytest.mark.django_db
def test_signup_rejects_weak_password_and_missing_fields():
    from rest_framework.test import APIClient

    c = APIClient()
    r = c.post(SIGNUP, body(password="12345678"), format="json")
    assert r.status_code == 400 and "password" in r.data
    r = c.post(SIGNUP, {"email": "x@example.co.ke"}, format="json")
    assert r.status_code == 400 and {"business_name", "collection_point", "county", "name", "password"} <= set(r.data)
    assert not Organization.objects.exists()


@pytest.mark.django_db
def test_signup_can_be_closed(settings):
    from rest_framework.test import APIClient

    settings.ALLOW_SIGNUP = False
    r = APIClient().post(SIGNUP, body(), format="json")
    assert r.status_code == 403 and not User.objects.exists()


@pytest.mark.django_db
def test_real_payouts_wait_for_the_operator(api, org, clerk, accountant, owner, farmer, prices, settings):
    deliver(org, clerk, accountant, farmer)
    run_id = api(accountant).post(URL, period(), format="json").data["id"]
    api(owner).post(f"{URL}{run_id}/approve/")
    assert api(owner).get("/api/v1/organization/").data["payouts_locked"] is False  # mock moves no money

    settings.MPESA = {**settings.MPESA, "PROVIDER": "daraja"}
    assert api(owner).get("/api/v1/organization/").data["payouts_locked"] is True
    r = api(accountant).post(f"{URL}{run_id}/execute/")
    assert r.status_code == 400 and "not switched on" in str(r.data["payouts"])
    assert PayRun.objects.get(pk=run_id).status == PayRun.Status.APPROVED

    org.payouts_enabled = True
    org.save()
    assert api(owner).get("/api/v1/organization/").data["payouts_locked"] is False
