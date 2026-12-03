import pytest

from apps.accounts.models import CollectionPoint, Organization, User
from apps.farmers.models import Farmer


@pytest.fixture
def rival(db):
    org = Organization.objects.create(name="Rival", slug="rival")
    point = CollectionPoint.objects.create(organization=org, name="Rival point", county="Kilifi")
    owner = User.objects.create_user("rival@test.ke", "Passw0rd!x", name="Rival", role="owner", organization=org)
    f = Farmer.objects.create(
        organization=org,
        full_name="Other Farmer",
        national_id="99999999",
        mpesa_phone="254799999999",
        collection_point=point,
        county="Kilifi",
        consent_data=True,
        created_by=owner,
    )
    return owner, f


@pytest.mark.django_db
def test_two_businesses_cannot_see_each_other(api, owner, farmer, rival, prices, payload):
    rival_owner, rival_farmer = rival
    assert api(owner).get("/api/v1/farmers/").data["count"] == 1
    assert api(rival_owner).get("/api/v1/farmers/").data["count"] == 1
    assert api(owner).get(f"/api/v1/farmers/{rival_farmer.id}/").status_code == 404
    assert api(rival_owner).get(f"/api/v1/farmers/{farmer.id}/statement/").status_code == 404
    assert api(rival_owner).get("/api/v1/prices/current/").data["results"] == []
    # Rival cannot record a delivery against our farmer code.
    r = api(rival_owner).post("/api/v1/deliveries/", payload(farmer=farmer.mpesa_phone), format="json")
    assert r.status_code == 400 and "farmer" in r.data


@pytest.mark.django_db
def test_login_returns_tokens_and_profile(client, owner):
    r = client.post("/api/v1/auth/login/", {"email": "owner@test.ke", "password": "Passw0rd!x"}, content_type="application/json")
    assert r.status_code == 200
    data = r.json()
    assert data["access"] and data["refresh"] and data["user"]["role"] == "owner"
    me = client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {data['access']}")
    assert me.json()["organization"]["slug"] == "test-agg"


@pytest.mark.django_db
def test_only_owner_manages_users_and_prices(api, owner, clerk, accountant, point):
    new_user = {"name": "New Clerk", "email": "new@test.ke", "role": "clerk", "password": "Sh4mbaPay!!"}
    r = api(owner).post("/api/v1/users/", new_user, format="json")
    assert r.status_code == 400 and "collection_point" in r.data
    r = api(owner).post("/api/v1/users/", {**new_user, "collection_point": point.id}, format="json")
    assert r.status_code == 201 and "password" not in r.data
    assert api(accountant).get("/api/v1/users/").status_code == 403
    price = {
        "crop": "Avocado",
        "variety": "hass",
        "grade": "Grade 1 export",
        "price_per_kg": "75.00",
        "effective_from": "2026-12-01",
    }
    assert api(clerk).post("/api/v1/prices/", price, format="json").status_code == 403
    assert api(accountant).post("/api/v1/prices/", price, format="json").status_code == 403
    r = api(owner).post("/api/v1/prices/", price, format="json")
    assert r.status_code == 201 and r.data["grade"] == "grade_1_export"
    assert api(owner).patch(f"/api/v1/prices/{r.data['id']}/", {"price_per_kg": "1"}, format="json").status_code in (403, 405)


@pytest.mark.django_db
def test_unauthenticated_gets_401(client):
    assert client.get("/api/v1/farmers/").status_code == 401
